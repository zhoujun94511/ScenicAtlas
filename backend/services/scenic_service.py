from __future__ import annotations

import hashlib
import math
import statistics
from collections import Counter, defaultdict
from functools import lru_cache
from typing import cast

from backend.schemas.scenic import BootstrapPayload, CityDetail, CitySummary, ScenicConfidence, ScenicRecord, ScenicSource
from backend.storage.scenic_repository import MAP_GEO_BOUNDS, load_raw_scenic_rows, scenic_assets, scenic_image_index


LEVEL_ORDER = {"5A": 4, "4A": 3, "3A": 2, "2A": 1}
GEO_CONFIDENCE_ORDER = {"low": 0, "medium": 1, "high": 2}
CITY_ANCHORS: dict[str, tuple[float, float]] = {
    "郑州市": (113.6254, 34.7466),
    "开封市": (114.3076, 34.7973),
    "洛阳市": (112.4540, 34.6197),
    "平顶山市": (113.1927, 33.7662),
    "安阳市": (114.3925, 36.0986),
    "鹤壁市": (114.2973, 35.7482),
    "新乡市": (113.9268, 35.3030),
    "焦作市": (113.2418, 35.2159),
    "濮阳市": (115.0413, 35.7682),
    "许昌市": (113.8525, 34.0355),
    "漯河市": (114.0165, 33.5815),
    "三门峡市": (111.2001, 34.7725),
    "南阳市": (112.5283, 32.9908),
    "商丘市": (115.6564, 34.4142),
    "信阳市": (114.0913, 32.1489),
    "周口市": (114.6969, 33.6261),
    "驻马店市": (114.0223, 33.0115),
    "济源示范区": (112.6023, 35.0690),
}


def safe_str(value: object, fallback: str = "") -> str:
    if value is None:
        return fallback
    if isinstance(value, str):
        text = value.strip()
        return text or fallback
    if isinstance(value, (list, tuple)):
        items = [safe_str(item) for item in value]
        return ", ".join(item for item in items if item)
    return str(value).strip() or fallback


def as_float(value: object) -> float | None:
    try:
        if value is None:
            return None
        num = float(str(value))
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def as_int(value: object, fallback: int = 0) -> int:
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return fallback


def geo_confidence_rank(record: ScenicRecord) -> int:
    confidence = record.get("dataConfidence")
    if not isinstance(confidence, dict):
        return 0
    return GEO_CONFIDENCE_ORDER.get(safe_str(confidence.get("lngLat"), "low"), 0)


def city_key(name: str) -> str:
    text = safe_str(name)
    return text.replace("市", "").replace("县", "").replace("区", "").replace("自治州", "").replace("地区", "")


def city_id(name: str) -> str:
    text = safe_str(name)
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    return f"city-{digest}"


def resolve_city_name(city_ref: str, payload: BootstrapPayload | None = None) -> str | None:
    ref = safe_str(city_ref)
    if not ref:
        return None

    payload = payload or get_bootstrap_payload()
    for city in payload["cities"]:
        if ref == safe_str(city.get("id")) or ref == safe_str(city["name"]):
            return safe_str(city["name"])
        if city_key(ref) == city_key(city["name"]) or city_key(ref) == city_key(safe_str(city.get("label"))):
            return safe_str(city["name"])
    return None


def deterministic_jitter(seed: str, scale: float = 0.018) -> tuple[float, float]:
    digest = hashlib.sha1(seed.encode("utf-8")).digest()
    a = int.from_bytes(digest[:8], "big") / 2**64
    b = int.from_bytes(digest[8:16], "big") / 2**64
    return (a - 0.5) * 2 * scale, (b - 0.5) * 2 * scale


def robust_center(points: list[tuple[float, float]]) -> tuple[float, float] | None:
    if not points:
        return None

    if len(points) < 5:
        lngs = [lng for lng, _ in points]
        lats = [lat for _, lat in points]
        return float(statistics.median(lngs)), float(statistics.median(lats))

    lngs = [lng for lng, _ in points]
    lats = [lat for _, lat in points]
    q1_lng, q2_lng, q3_lng = statistics.quantiles(lngs, n=4, method="inclusive")
    q1_lat, q2_lat, q3_lat = statistics.quantiles(lats, n=4, method="inclusive")
    iqr_lng = max(q3_lng - q1_lng, 1e-6)
    iqr_lat = max(q3_lat - q1_lat, 1e-6)
    lng_lo = q1_lng - 1.5 * iqr_lng
    lng_hi = q3_lng + 1.5 * iqr_lng
    lat_lo = q1_lat - 1.5 * iqr_lat
    lat_hi = q3_lat + 1.5 * iqr_lat
    filtered = [(lng, lat) for lng, lat in points if lng_lo <= lng <= lng_hi and lat_lo <= lat <= lat_hi]
    if len(filtered) < max(3, len(points) // 3):
        filtered = points
    lngs = [lng for lng, _ in filtered]
    lats = [lat for _, lat in filtered]
    return float(statistics.median(lngs)), float(statistics.median(lats))


def project(lng: float, lat: float, bounds: dict[str, float]) -> tuple[float, float]:
    lng_span = max(bounds["maxLng"] - bounds["minLng"], 1e-6)
    x = (lng - bounds["minLng"]) / lng_span
    top = mercator_y(bounds["maxLat"])
    bottom = mercator_y(bounds["minLat"])
    y_span = max(top - bottom, 1e-6)
    y = (top - mercator_y(lat)) / y_span
    return max(0.02, min(0.98, x)), max(0.02, min(0.98, y))


def mercator_y(lat: float) -> float:
    clamped = max(-85.05112878, min(85.05112878, lat))
    radians = math.radians(clamped)
    return math.log(math.tan(math.pi / 4 + radians / 2))


def in_map_bounds(lng: float, lat: float, bounds: dict[str, float]) -> bool:
    return bounds["minLng"] <= lng <= bounds["maxLng"] and bounds["minLat"] <= lat <= bounds["maxLat"]


def level_rank(level: str) -> int:
    return LEVEL_ORDER.get(level, 0)


def summarize_record(item: dict[str, object]) -> ScenicRecord:
    tags = item.get("tags")
    if not isinstance(tags, list):
        tags = []

    best_season = item.get("bestSeason")
    suitable_for = item.get("suitableFor")
    data_confidence = item.get("dataConfidence")
    data_source = item.get("dataSource")

    confidence: ScenicConfidence = cast(ScenicConfidence, data_confidence) if isinstance(data_confidence, dict) else {}
    source_info: ScenicSource = cast(ScenicSource, data_source) if isinstance(data_source, dict) else {}

    return {
        "id": safe_str(item.get("id")),
        "name": safe_str(item.get("name")),
        "city": safe_str(item.get("city")),
        "level": safe_str(item.get("level")),
        "image": scenic_image_index().get(safe_str(item.get("id")), ""),
        "category": safe_str(item.get("category")),
        "recommendScore": as_int(item.get("recommendScore"), 0),
        "score": as_int(item.get("recommendScore"), 0),
        "lng": as_float(item.get("lng")),
        "lat": as_float(item.get("lat")),
        "tags": [safe_str(tag) for tag in tags if safe_str(tag)],
        "summary": safe_str(item.get("summary")),
        "playTime": safe_str(item.get("playTime")),
        "bestSeason": best_season if isinstance(best_season, list) else [],
        "suitableFor": suitable_for if isinstance(suitable_for, list) else [],
        "reason": safe_str(item.get("reason")),
        "address": safe_str(item.get("address")),
        "ticketPrice": safe_str(item.get("ticketPrice")),
        "openingHours": safe_str(item.get("openingHours")),
        "dataConfidence": confidence,
        "dataSource": source_info,
    }


def build_bootstrap_payload() -> BootstrapPayload:
    records = [summarize_record(item) for item in load_raw_scenic_rows()]

    city_groups: dict[str, list[ScenicRecord]] = defaultdict(list)
    for record in records:
        city_groups[record["city"]].append(record)

    city_medians: dict[str, tuple[float, float]] = {}
    for city, items in city_groups.items():
        anchor = CITY_ANCHORS.get(city)
        if anchor is not None:
            city_medians[city] = anchor
            continue
        confident_points = [
            (float(item["lng"]), float(item["lat"]))
            for item in items
            if isinstance(item.get("lng"), (int, float))
            and isinstance(item.get("lat"), (int, float))
            and geo_confidence_rank(item) >= 1
        ]
        fallback_points = [
            (float(item["lng"]), float(item["lat"]))
            for item in items
            if isinstance(item.get("lng"), (int, float))
            and isinstance(item.get("lat"), (int, float))
        ]
        center = robust_center(confident_points) or robust_center(fallback_points)
        if center is not None:
            city_medians[city] = center

    bounds: dict[str, float] = {
        "minLng": float(MAP_GEO_BOUNDS["minLng"]),
        "maxLng": float(MAP_GEO_BOUNDS["maxLng"]),
        "minLat": float(MAP_GEO_BOUNDS["minLat"]),
        "maxLat": float(MAP_GEO_BOUNDS["maxLat"]),
    }

    level_counts = Counter(record["level"] for record in records)
    avg_score = round(sum(record["recommendScore"] for record in records) / len(records), 1) if records else 0.0

    city_payload: list[CitySummary] = []
    top_city_name = ""
    top_city_count = 0
    for city, items in sorted(city_groups.items(), key=lambda kv: (-len(kv[1]), city_key(kv[0]))):
        center_lng, center_lat = city_medians.get(city, (None, None))
        if center_lng is None or center_lat is None:
            continue
        # The city "hero" / topItems represent the city, so order by what users
        # expect: recommend score first, then level, with geo-coordinate
        # confidence demoted to a tiebreaker (it used to lead, which made a
        # well-geocoded 78pt spot outrank the 95pt flagship).
        sorted_items = sorted(
            items,
            key=lambda item: (
                item["recommendScore"],
                level_rank(item["level"]),
                geo_confidence_rank(item),
                item["name"],
            ),
            reverse=True,
        )
        top_item = sorted_items[0]
        counts = Counter(item["level"] for item in items)
        city_payload.append(
            {
                "id": city_id(city),
                "name": city,
                "label": city_key(city),
                "count": len(items),
                "avgScore": round(sum(item["recommendScore"] for item in items) / len(items), 1),
                "lng": round(center_lng, 6),
                "lat": round(center_lat, 6),
                "levels": dict(counts),
                "hero": {
                    "id": top_item["id"],
                    "name": top_item["name"],
                    "level": top_item["level"],
                    "score": top_item["recommendScore"],
                    "category": top_item["category"],
                    "summary": top_item["summary"],
                    "playTime": top_item["playTime"],
                    "ticketPrice": top_item["ticketPrice"],
                    "openingHours": top_item["openingHours"],
                    "tags": top_item["tags"],
                },
                "topItems": [
                    {
                        "id": item["id"],
                        "name": item["name"],
                        "level": item["level"],
                        "score": item["recommendScore"],
                        "category": item["category"],
                        "summary": item["summary"],
                        "image": item.get("image", ""),
                    }
                    for item in sorted_items[:6]
                ],
            }
        )
        if len(items) > top_city_count:
            top_city_count = len(items)
            top_city_name = city

    featured = sorted(records, key=lambda item: (item["recommendScore"], level_rank(item["level"]), item["name"]), reverse=True)[:48]

    city_lookup = {entry["name"]: entry for entry in city_payload}
    featured_payload: list[ScenicRecord] = []
    for item in featured:
        lng = item["lng"]
        lat = item["lat"]
        # Fall back to the city centre when a record has no usable coordinate so
        # ECharts can still place it on the map.
        if not isinstance(lng, (int, float)) or not isinstance(lat, (int, float)):
            city_entry = city_lookup.get(item["city"])
            if city_entry is not None:
                lng = city_entry["lng"]
                lat = city_entry["lat"]

        featured_record: ScenicRecord = {
            "id": item["id"],
            "name": item["name"],
            "city": item["city"],
            "level": item["level"],
            "score": item["recommendScore"],
            "category": item["category"],
            "summary": item["summary"],
            "playTime": item["playTime"],
            "ticketPrice": item["ticketPrice"],
            "openingHours": item["openingHours"],
            "bestSeason": item["bestSeason"],
            "suitableFor": item["suitableFor"],
            "reason": item["reason"],
            "address": item["address"],
            "tags": item["tags"],
            "image": item.get("image", ""),
            "lng": round(float(lng), 6) if isinstance(lng, (int, float)) else None,
            "lat": round(float(lat), 6) if isinstance(lat, (int, float)) else None,
        }
        featured_payload.append(featured_record)

    return {
        "stats": {
            "total": len(records),
            "avgScore": avg_score,
            "levelCounts": {
                "5A": level_counts.get("5A", 0),
                "4A": level_counts.get("4A", 0),
                "3A": level_counts.get("3A", 0),
                "2A": level_counts.get("2A", 0),
            },
            "cityCount": len(city_payload),
            "topCity": top_city_name,
            "topCityId": city_id(top_city_name) if top_city_name else "",
            "topCityCount": top_city_count,
        },
        "assets": scenic_assets(),
        "bounds": bounds,
        "records": records,
        "cities": city_payload,
        "featured": featured_payload,
        "topScenic": featured_payload[:12],
        "topCities": city_payload[:12],
    }


@lru_cache(maxsize=1)
def get_bootstrap_payload() -> BootstrapPayload:
    return build_bootstrap_payload()


def _matches_filters(
    record: ScenicRecord,
    *,
    city: str | None = None,
    level: str | None = None,
    query: str | None = None,
    min_score: int | None = None,
) -> bool:
    if city:
        resolved_city = resolve_city_name(city, get_bootstrap_payload())
        if resolved_city:
            if record["city"] != resolved_city:
                return False
        elif record["city"] != city:
            return False
    if level and level != "ALL" and record["level"] != level:
        return False
    if min_score is not None and record["score"] < min_score:
        return False
    if query:
        q = query.strip().lower()
        if q:
            haystack = " ".join(
                [
                    record["name"],
                    record["city"],
                    record["category"],
                    record["summary"],
                    " ".join(record["tags"]),
                ]
            ).lower()
            if q not in haystack:
                return False
    return True


def query_scenic_records(
    *,
    city: str | None = None,
    level: str | None = None,
    query: str | None = None,
    min_score: int | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[ScenicRecord]:
    records = get_bootstrap_payload()["records"]
    filtered = [record for record in records if _matches_filters(record, city=city, level=level, query=query, min_score=min_score)]
    filtered.sort(key=lambda item: (-item["score"], -level_rank(item["level"]), item["name"]))
    if offset > 0:
        filtered = filtered[offset:]
    if limit is not None:
        filtered = filtered[: max(limit, 0)]
    return filtered


def query_city_summaries(
    *,
    level: str | None = None,
    query: str | None = None,
) -> list[CitySummary]:
    payload = get_bootstrap_payload()
    matched_records = [record for record in payload["records"] if _matches_filters(record, level=level, query=query)]
    visible_counts: dict[str, int] = {}
    for record in matched_records:
        visible_counts[record["city"]] = visible_counts.get(record["city"], 0) + 1

    city_lookup = {city["name"]: city for city in payload["cities"]}
    summaries: list[CitySummary] = []
    for city_name, city in city_lookup.items():
        visible_count = visible_counts.get(city_name, 0)
        # Hide zero-match cities whenever ANY filter is active (text query OR a
        # level filter). Previously this only checked `query`, so a "5A" filter
        # still listed cities that have zero 5A spots (visibleCount 0) as noise.
        if visible_count == 0 and (query or (level and level != "ALL")):
            continue
        city_copy = cast(CitySummary, dict(city))
        city_copy["visibleCount"] = visible_count
        summaries.append(city_copy)

    summaries.sort(key=lambda item: (-int(item.get("visibleCount", 0)), -int(item["count"]), -float(item["avgScore"]), item["label"]))
    return summaries


def get_city_detail(city_ref: str) -> CityDetail | None:
    payload = get_bootstrap_payload()
    resolved_name = resolve_city_name(city_ref, payload)
    if resolved_name is None:
        return None

    city_lookup = {city["name"]: city for city in payload["cities"]}
    city = city_lookup.get(resolved_name)
    if city is None:
        return None

    records = [record for record in payload["records"] if record["city"] == resolved_name]
    records.sort(key=lambda item: (-item["score"], -level_rank(item["level"]), item["name"]))
    return cast(
        CityDetail,
        {
            "city": city,
            "records": records,
            "featured": records[:12],
        },
    )


def get_record_detail(record_id: str) -> dict[str, object] | None:
    payload = get_bootstrap_payload()
    record = next((item for item in payload["records"] if item["id"] == record_id), None)
    if record is None:
        return None

    related = [item for item in payload["records"] if item["city"] == record["city"] and item["id"] != record_id]
    related.sort(key=lambda item: (-item["score"], -level_rank(item["level"]), item["name"]))
    return {
        "record": record,
        "city": next((city for city in payload["cities"] if city["name"] == record["city"]), None),
        "related": related[:8],
    }


def search_catalog(
    *,
    city: str | None = None,
    level: str | None = None,
    query: str | None = None,
    min_score: int | None = None,
    limit: int | None = None,
) -> dict[str, object]:
    scenic = query_scenic_records(city=city, level=level, query=query, min_score=min_score, limit=limit)
    cities = query_city_summaries(level=level, query=query)
    if city:
        resolved = resolve_city_name(city, get_bootstrap_payload())
        cities = [item for item in cities if item["name"] == resolved or item["id"] == city or item["label"] == city]
    return {
        "query": query or "",
        "city": city,
        "level": level or "ALL",
        "scenic": scenic,
        "cities": cities[:limit],
    }


def get_summary() -> dict[str, object]:
    payload = get_bootstrap_payload()
    return {
        "stats": payload["stats"],
        "topCities": payload["topCities"],
        "topScenic": payload["topScenic"],
    }
