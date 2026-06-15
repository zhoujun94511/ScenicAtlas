from __future__ import annotations

from typing import Any
import threading

import pandas as pd

JsonDict = dict[str, Any]

ENRICHED_FIELD_DEFAULTS: JsonDict = {
    "category": "",
    "tags": [],
    "summary": "",
    "playTime": "",
    "bestSeason": [],
    "suitableFor": [],
    "reason": "",
    "address": "",
    "lng": None,
    "lat": None,
    "ticketPrice": "待核实",
    "openingHours": "以景区公告为准",
    "dataConfidence": {
        "tags": "low",
        "summary": "low",
        "lngLat": "low",
        "ticketPrice": "low",
        "openingHours": "low",
    },
    "dataSource": {
        "base": "Excel",
        "enriched": "DeepSeek",
        "geo": "Baidu Geocoding API",
    },
    "recommendScore": 0,
}

ALLOWED_CATEGORIES = {
    "自然风光",
    "历史文化",
    "宗教文化",
    "红色旅游",
    "古镇古村",
    "博物馆展馆",
    "主题乐园",
    "城市公园",
    "休闲度假",
    "综合景区",
}
ALLOWED_PLAY_TIMES = {"半天", "1天", "2天"}
ALLOWED_SEASONS = {"春", "夏", "秋", "冬"}
ALLOWED_CONFIDENCE = {"high", "medium", "low"}
MAX_TAGS = 5
MAX_BEST_SEASON = 2
MAX_SUITABLE_FOR = 3
TAG_BONUS_MAP = {
    "历史文化": 2,
    "自然风光": 2,
    "山岳": 2,
    "古建筑": 2,
    "宗教文化": 2,
    "瀑布": 2,
    "世界遗产": 2,
    "湖泊": 1,
    "峡谷": 1,
    "森林": 1,
    "湿地": 1,
    "石窟": 1,
    "古镇": 1,
    "寺庙": 1,
    "道观": 1,
    "红色旅游": 1,
    "博物馆": 1,
    "亲子": 1,
    "情侣": 1,
    "摄影": 1,
    "研学": 1,
    "自驾": 1,
    "露营": 1,
    "赏花": 1,
    "避暑": 1,
    "休闲度假": 1,
    "城市公园": 1,
    "温泉": 1,
    "民俗": 1,
    "乡村": 1,
    "草原": 1,
    "沙漠": 1,
    "溶洞": 1,
    "峰林": 1,
    "花海": 1,
    "漂流": 1,
    "滑雪": 1,
    "演艺": 1,
    "夜游": 1,
}
ALLOWED_TAGS = set(TAG_BONUS_MAP)


class TokenStats:
    def __init__(self) -> None:
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self._lock = threading.Lock()

    def add(self, prompt_tokens: int = 0, completion_tokens: int = 0, total_tokens: int = 0) -> None:
        with self._lock:
            self.prompt_tokens += max(0, prompt_tokens)
            self.completion_tokens += max(0, completion_tokens)
            self.total_tokens += max(0, total_tokens)

    def snapshot(self) -> JsonDict:
        with self._lock:
            return {
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens,
                "total_tokens": self.total_tokens,
            }


def safe_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def normalize_number_or_none(value: Any) -> float | int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (value != value):
            return None
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
            return int(number) if number.is_integer() else number
        except ValueError:
            return None
    return None


def normalize_list_of_str(value: Any, allowed: set[str] | None = None, max_items: int | None = None) -> list[str]:
    if not isinstance(value, list):
        return []

    items: list[str] = []
    for item in value:
        if not isinstance(item, str):
            continue

        text = item.strip()
        if not text:
            continue

        if allowed is not None and text not in allowed:
            continue

        if text not in items:
            items.append(text)

        if max_items is not None and len(items) >= max_items:
            break

    return items


def normalize_scalar_str(value: Any, allowed: set[str] | None = None, default: str = "") -> str:
    text = safe_str(value, default=default)
    if not text:
        return default
    if allowed is not None and text not in allowed:
        return default
    return text


def normalize_data_confidence(value: Any) -> JsonDict:
    source = value if isinstance(value, dict) else {}
    return {
        "tags": normalize_scalar_str(source.get("tags"), ALLOWED_CONFIDENCE, "low"),
        "summary": normalize_scalar_str(source.get("summary"), ALLOWED_CONFIDENCE, "low"),
        "lngLat": normalize_scalar_str(source.get("lngLat"), ALLOWED_CONFIDENCE, "low"),
        "ticketPrice": normalize_scalar_str(source.get("ticketPrice"), ALLOWED_CONFIDENCE, "low"),
        "openingHours": normalize_scalar_str(source.get("openingHours"), ALLOWED_CONFIDENCE, "low"),
    }


def normalize_data_source(value: Any) -> JsonDict:
    source = value if isinstance(value, dict) else {}
    return {
        "base": safe_str(source.get("base"), "Excel") or "Excel",
        "enriched": safe_str(source.get("enriched"), "DeepSeek") or "DeepSeek",
        "geo": safe_str(source.get("geo"), "Baidu Geocoding API") or "Baidu Geocoding API",
    }


def calc_recommend_score(level: str, category: str, tags: list[str]) -> int:
    score_map = {
        "5A": 85,
        "4A": 75,
        "3A": 65,
    }
    score = score_map.get(safe_str(level), 55)

    category_bonus_map = {
        "自然风光": 5,
        "历史文化": 5,
        "宗教文化": 5,
        "红色旅游": 3,
        "博物馆展馆": 3,
    }
    score += category_bonus_map.get(safe_str(category), 0)

    tag_bonus = 0
    tag_set: set[str] = set()
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, str):
                text = tag.strip()
                if text:
                    tag_set.add(text)

    for tag in tag_set:
        tag_bonus += TAG_BONUS_MAP.get(tag, 0)
        if tag_bonus >= 10:
            tag_bonus = 10
            break

    score += tag_bonus

    if {"山岳", "瀑布"}.issubset(tag_set):
        score += 1
    if {"亲子", "研学"}.issubset(tag_set):
        score += 1
    if {"古镇", "古建筑"}.issubset(tag_set):
        score += 1
    if {"宗教文化", "寺庙"}.issubset(tag_set) or {"宗教文化", "道观"}.issubset(tag_set):
        score += 1
    if "自然风光" in tag_set and tag_set.intersection({"湖泊", "峡谷", "森林", "湿地", "瀑布"}):
        score += 1

    if len(tag_set) >= 4:
        score += 1
    if len(tag_set) >= 5:
        score += 1

    score = min(score, 100)
    score = max(score, 0)
    return int(score)


def sanitize_enriched_payload(value: Any) -> JsonDict:
    source = value if isinstance(value, dict) else {}
    return {
        "category": normalize_scalar_str(source.get("category"), ALLOWED_CATEGORIES),
        "tags": normalize_list_of_str(source.get("tags"), ALLOWED_TAGS, MAX_TAGS),
        "summary": safe_str(source.get("summary")),
        "playTime": normalize_scalar_str(source.get("playTime"), ALLOWED_PLAY_TIMES),
        "bestSeason": normalize_list_of_str(source.get("bestSeason"), ALLOWED_SEASONS, MAX_BEST_SEASON),
        "suitableFor": normalize_list_of_str(source.get("suitableFor"), max_items=MAX_SUITABLE_FOR),
        "reason": safe_str(source.get("reason")),
        "address": safe_str(source.get("address")),
        "lng": normalize_number_or_none(source.get("lng")),
        "lat": normalize_number_or_none(source.get("lat")),
        "ticketPrice": safe_str(source.get("ticketPrice"), "待核实") or "待核实",
        "openingHours": safe_str(source.get("openingHours"), "以景区公告为准") or "以景区公告为准",
        "dataConfidence": normalize_data_confidence(source.get("dataConfidence")),
        "dataSource": normalize_data_source(source.get("dataSource")),
    }


def merge_base_and_enriched(base: JsonDict, enriched: Any, error: str | None = None) -> JsonDict:
    merged = {**base, **ENRICHED_FIELD_DEFAULTS, **sanitize_enriched_payload(enriched)}
    merged["recommendScore"] = calc_recommend_score(
        safe_str(merged.get("level")),
        safe_str(merged.get("category")),
        merged.get("tags", []),
    )
    enriched_error = enriched.get("_error") if isinstance(enriched, dict) else None
    if error:
        merged["_error"] = error
    elif enriched_error:
        merged["_error"] = safe_str(enriched_error)
    return merged


def set_geocoded_coordinates(record: JsonDict, lng: float | int | None, lat: float | int | None, confidence: str = "medium") -> JsonDict:
    updated = dict(record)
    updated["lng"] = lng
    updated["lat"] = lat

    data_confidence = dict(updated.get("dataConfidence", {}))
    if confidence in ALLOWED_CONFIDENCE:
        data_confidence["lngLat"] = confidence
    else:
        data_confidence["lngLat"] = "low"
    updated["dataConfidence"] = normalize_data_confidence(data_confidence)

    updated["dataSource"] = normalize_data_source(updated.get("dataSource", {}))

    return updated
