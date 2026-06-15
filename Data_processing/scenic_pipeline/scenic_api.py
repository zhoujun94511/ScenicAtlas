from __future__ import annotations

import json
import threading
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
    UnprocessableEntityError,
)

try:
    from .scenic_prompts import BATCH_SYSTEM_PROMPT, SYSTEM_PROMPT, build_batch_user_prompt, build_user_prompt
    from .scenic_schema import JsonDict, TokenStats, merge_base_and_enriched, sanitize_enriched_payload, safe_str
except ImportError:  # pragma: no cover
    from scenic_prompts import BATCH_SYSTEM_PROMPT, SYSTEM_PROMPT, build_batch_user_prompt, build_user_prompt
    from scenic_schema import JsonDict, TokenStats, merge_base_and_enriched, sanitize_enriched_payload, safe_str


NONRETRYABLE_DEEPSEEK_ERRORS = (
    BadRequestError,
    AuthenticationError,
    PermissionDeniedError,
    NotFoundError,
    UnprocessableEntityError,
)

RETRYABLE_DEEPSEEK_ERRORS = (
    APIConnectionError,
    APITimeoutError,
    APIError,
    APIStatusError,
    RateLimitError,
    HTTPError,
    URLError,
    TimeoutError,
    json.JSONDecodeError,
    ValueError,
    TypeError,
    KeyError,
    IndexError,
    AttributeError,
)


def _format_error(context: str, exc: BaseException) -> str:
    message = f"{context}: {type(exc).__name__}: {exc}"
    return message if len(message) <= 300 else message[:297] + "..."


class ApiRateLimiter:
    def __init__(self, min_interval_seconds: float = 0.0):
        if min_interval_seconds < 0:
            raise ValueError("min-request-interval 不能为负数")
        self.min_interval_seconds = min_interval_seconds
        self.lock: threading.Lock = threading.Lock()
        self.next_allowed: float = 0.0

    def acquire(self) -> None:
        if self.min_interval_seconds <= 0:
            return

        while True:
            with self.lock:
                now = time.monotonic()
                if now >= self.next_allowed:
                    self.next_allowed = now + self.min_interval_seconds
                    return
                sleep_for = self.next_allowed - now

            time.sleep(sleep_for)


def create_client(api_key: str, base_url: str) -> OpenAI:
    return OpenAI(api_key=api_key, base_url=base_url)


def _baidu_geocode_once(address: str, ak: str, city: str | None = None, timeout: float = 10.0) -> JsonDict:
    params = [
        ("address", address),
        ("output", "json"),
        ("ak", ak),
    ]
    if city:
        params.append(("city", city))

    query = "&".join(f"{key}={quote(str(value))}" for key, value in params)
    url = f"https://api.map.baidu.com/geocoding/v3/?{query}"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})

    with urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if not isinstance(payload, dict):
        raise ValueError("Baidu geocoding 返回不是 JSON object")

    return payload


def _geo_cache_key(record: JsonDict) -> str:
    province = safe_str(record.get("province"), "河南省") or "河南省"
    city = safe_str(record.get("city"))
    name = safe_str(record.get("name"))
    address = safe_str(record.get("address"))
    parts = [part for part in (province, city, name, address) if part]
    return "|".join(parts)


def geocode_with_baidu(
    record: JsonDict,
    ak: str,
    cache: dict[str, JsonDict] | None = None,
    cache_lock: threading.Lock | None = None,
    rate_limiter: ApiRateLimiter | None = None,
    timeout: float = 10.0,
) -> tuple[float | int | None, float | int | None, str]:
    if not ak:
        return None, None, "low"

    name = safe_str(record.get("name"))
    city = safe_str(record.get("city"))
    province = safe_str(record.get("province"), "河南省") or "河南省"
    address = safe_str(record.get("address"))
    cache_key = _geo_cache_key(record)

    if not name:
        return None, None, "low"

    if cache is not None:
        if cache_lock is not None:
            with cache_lock:
                cached = cache.get(cache_key)
        else:
            cached = cache.get(cache_key)

        if isinstance(cached, dict):
            return cached.get("lng"), cached.get("lat"), safe_str(cached.get("confidence"), "low") or "low"

    candidates: list[tuple[str, str | None]] = []
    joined_candidates = [
        f"{province}{city}{name}",
        f"{province}{name}",
        f"{city}{name}",
        name,
    ]
    for candidate in joined_candidates:
        candidate = candidate.strip()
        if candidate and candidate not in [item[0] for item in candidates]:
            candidates.append((candidate, city or None))

    if address:
        address_candidates = [
            (address, city or None),
            (f"{province}{city}{address}" if city else f"{province}{address}", city or None),
        ]
        for candidate, candidate_city in address_candidates:
            candidate = candidate.strip()
            if candidate and candidate not in [item[0] for item in candidates]:
                candidates.append((candidate, candidate_city))

    for candidate, candidate_city in candidates:
        try:
            if rate_limiter is not None:
                rate_limiter.acquire()
            payload = _baidu_geocode_once(candidate, ak, candidate_city, timeout=timeout)
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError):
            continue

        if not isinstance(payload, dict) or payload.get("status") != 0:
            continue

        result = payload.get("result")
        location = result.get("location") if isinstance(result, dict) else None
        if not isinstance(location, dict):
            continue

        lng = location.get("lng")
        lat = location.get("lat")
        confidence = "low"
        if isinstance(result, dict):
            precise = result.get("precise")
            confidence_score = result.get("confidence")
            if precise == 1 or (isinstance(confidence_score, (int, float)) and confidence_score >= 80):
                confidence = "high"
            elif isinstance(confidence_score, (int, float)) and confidence_score >= 40:
                confidence = "medium"

        if cache is not None:
            cache_entry = {
                "lng": lng,
                "lat": lat,
                "confidence": confidence,
            }
            if cache_lock is not None:
                with cache_lock:
                    cache[cache_key] = cache_entry
            else:
                cache[cache_key] = cache_entry

        return lng, lat, confidence

    return None, None, "low"


def record_token_usage(stats: TokenStats | None, response: Any) -> None:
    if stats is None:
        return

    usage = getattr(response, "usage", None)
    if usage is None:
        return

    prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
    completion_tokens = getattr(usage, "completion_tokens", 0) or 0
    total_tokens = getattr(usage, "total_tokens", 0) or 0
    stats.add(prompt_tokens, completion_tokens, total_tokens)


def fallback_batch_result(rows: list[JsonDict], error: str) -> list[JsonDict]:
    return [merge_base_and_enriched(row, {}, error) for row in rows]


def call_deepseek(
    client: Any,
    model: str,
    row_data: JsonDict,
    max_retries: int = 3,
    rate_limiter: ApiRateLimiter | None = None,
    token_stats: TokenStats | None = None,
) -> JsonDict:
    for attempt in range(max_retries):
        try:
            if rate_limiter is not None:
                rate_limiter.acquire()

            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_prompt(row_data)},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
                max_tokens=1200,
            )

            content = resp.choices[0].message.content
            if not content:
                raise ValueError("DeepSeek 返回空 content")

            record_token_usage(token_stats, resp)

            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise ValueError("单条模式返回结果不是 JSON object")

            return sanitize_enriched_payload(parsed)

        except NONRETRYABLE_DEEPSEEK_ERRORS as exc:
            return {"_error": _format_error("DeepSeek non-retryable error", exc)}
        except RETRYABLE_DEEPSEEK_ERRORS as exc:
            if attempt == max_retries - 1:
                return {"_error": _format_error("DeepSeek retryable error", exc)}
            time.sleep(2 ** attempt)
        except Exception as exc:  # pragma: no cover
            return {"_error": _format_error("DeepSeek unexpected error", exc)}

    return {"_error": "DeepSeek 调用失败：超过最大重试次数"}


def call_deepseek_batch(
    client: Any,
    model: str,
    batch_rows: list[JsonDict],
    max_retries: int = 3,
    rate_limiter: ApiRateLimiter | None = None,
    token_stats: TokenStats | None = None,
) -> list[JsonDict]:
    for attempt in range(max_retries):
        try:
            if rate_limiter is not None:
                rate_limiter.acquire()

            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": BATCH_SYSTEM_PROMPT},
                    {"role": "user", "content": build_batch_user_prompt(batch_rows)},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
                max_tokens=4000,
            )

            content = resp.choices[0].message.content
            if not content:
                raise ValueError("DeepSeek 返回空 content")

            record_token_usage(token_stats, resp)

            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise ValueError("批量模式返回结果不是 JSON object")

            items = parsed.get("items")
            if not isinstance(items, list):
                raise ValueError("批量模式返回结果缺少 items 数组")

            by_id: dict[Any, JsonDict] = {}
            for row in items:
                if isinstance(row, dict) and "id" in row:
                    by_id[row["id"]] = row

            merged: list[JsonDict] = []
            for base in batch_rows:
                enriched = by_id.get(base["id"])
                if not enriched:
                    merged.append(merge_base_and_enriched(base, {}, f"批量模式缺少 id={base['id']} 的结果"))
                    continue
                merged.append(merge_base_and_enriched(base, enriched))

            return merged

        except NONRETRYABLE_DEEPSEEK_ERRORS as exc:
            return fallback_batch_result(batch_rows, _format_error("DeepSeek batch non-retryable error", exc))
        except RETRYABLE_DEEPSEEK_ERRORS as exc:
            if attempt == max_retries - 1:
                return fallback_batch_result(batch_rows, _format_error("DeepSeek batch retryable error", exc))
            time.sleep(2 ** attempt)
        except Exception as exc:  # pragma: no cover
            return fallback_batch_result(batch_rows, _format_error("DeepSeek batch unexpected error", exc))

    return fallback_batch_result(batch_rows, "DeepSeek 批量调用失败：超过最大重试次数")


def process_batch_task(
    batch_index: int,
    batch_rows: list[JsonDict],
    api_key: str,
    base_url: str,
    model: str,
    rate_limiter: ApiRateLimiter | None,
    token_stats: TokenStats | None,
) -> tuple[int, list[JsonDict]]:
    client = create_client(api_key, base_url)
    enriched_batch = call_deepseek_batch(
        client,
        model,
        batch_rows,
        rate_limiter=rate_limiter,
        token_stats=token_stats,
    )
    return batch_index, enriched_batch
