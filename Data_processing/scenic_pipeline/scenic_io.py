from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any
import re

import pandas as pd

try:
    from .scenic_schema import JsonDict, ALLOWED_CONFIDENCE, normalize_number_or_none, safe_str
except ImportError:  # pragma: no cover
    from scenic_schema import JsonDict, ALLOWED_CONFIDENCE, normalize_number_or_none, safe_str


def load_env_file(env_path: Path = Path(".env")) -> None:
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith("export "):
            line = line[len("export "):].strip()

        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        if not key:
            continue

        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]

        os.environ.setdefault(key, value)


def chunked(items: list[JsonDict], size: int) -> list[list[JsonDict]]:
    if size <= 0:
        raise ValueError("batch-size 必须大于 0")
    return [items[i:i + size] for i in range(0, len(items), size)]


def make_batches(base_rows: list[JsonDict], submit_mode: str, batch_size: int) -> list[list[JsonDict]]:
    if submit_mode == "all":
        return [base_rows]
    return chunked(base_rows, batch_size)


def read_excel_rows(input_path: Path, sheet_name: Any, limit: int | None, column_map: dict[str, str]) -> list[JsonDict]:
    raw_df = pd.read_excel(input_path, sheet_name=sheet_name, header=None, dtype=object)

    header_row_index: int = -1
    header_positions: dict[str, int] = {}
    target_values = {
        "name": safe_str(column_map["name"]),
        "city": safe_str(column_map["city"]),
        "level": safe_str(column_map["level"]),
    }

    scan_rows = min(25, len(raw_df))
    for row_index in range(scan_rows):
        row = raw_df.iloc[row_index]
        values = [safe_str(cell) for cell in row.tolist()]
        positions: dict[str, int] = {}
        for key, target in target_values.items():
            try:
                positions[key] = values.index(target)
            except ValueError:
                break
        else:
            header_row_index = row_index
            header_positions = positions
            break

    rows: list[JsonDict] = []

    if header_row_index >= 0:
        data_df = raw_df.iloc[header_row_index + 1 :]
        for seq, (_, row) in enumerate(data_df.iterrows(), start=1):
            if limit is not None and len(rows) >= limit:
                break

            values = row.tolist()
            name = safe_str(values[header_positions["name"]]) if header_positions["name"] < len(values) else ""
            city = safe_str(values[header_positions["city"]]) if header_positions["city"] < len(values) else ""
            level = safe_str(values[header_positions["level"]]) if header_positions["level"] < len(values) else ""

            base: JsonDict = {
                "id": f"{seq:04d}",
                "name": name,
                "city": city,
                "level": level,
                "province": "河南省",
            }

            if base["name"]:
                rows.append(base)

        return rows

    fallback_df = pd.read_excel(input_path, sheet_name=sheet_name, dtype=object)
    if limit is not None:
        fallback_df = fallback_df.head(limit)

    for seq, (_, row) in enumerate(fallback_df.iterrows(), start=1):
        base: JsonDict = {
            "id": f"{seq:04d}",
            "name": safe_str(row.get(column_map["name"], "")),
            "city": safe_str(row.get(column_map["city"], "")),
            "level": safe_str(row.get(column_map["level"], "")),
            "province": "河南省",
        }

        if base["name"]:
            rows.append(base)

    return rows


def load_existing_results(output_path: Path, schema_normalizer) -> list[JsonDict]:
    if not output_path.exists():
        return []

    try:
        payload = json.loads(output_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []

    if not isinstance(payload, list):
        return []

    normalized: list[JsonDict] = []
    for item in payload:
        if not isinstance(item, dict):
            continue

        item_id = safe_str(item.get("id"))
        if not re.fullmatch(r"\d{4}", item_id):
            continue

        normalized.append(schema_normalizer(item))

    return normalized


def load_geo_cache(cache_path: Path) -> dict[str, JsonDict]:
    if not cache_path.exists():
        return {}

    try:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}

    if not isinstance(payload, dict):
        return {}

    cache: dict[str, JsonDict] = {}
    for key, value in payload.items():
        if not isinstance(key, str) or not isinstance(value, dict):
            continue

        confidence = safe_str(value.get("confidence"), "low")
        if confidence not in ALLOWED_CONFIDENCE:
            confidence = "low"

        cache[key] = {
            "lng": normalize_number_or_none(value.get("lng")),
            "lat": normalize_number_or_none(value.get("lat")),
            "confidence": confidence,
        }

    return cache


def save_geo_cache(cache_path: Path, cache: dict[str, JsonDict], cache_lock: Any | None = None) -> None:
    if cache_lock is not None:
        with cache_lock:
            cache_snapshot = dict(cache)
    else:
        cache_snapshot = dict(cache)

    serialized: dict[str, JsonDict] = {}
    for key, value in cache_snapshot.items():
        if not isinstance(key, str) or not isinstance(value, dict):
            continue

        serialized[key] = {
            "lng": normalize_number_or_none(value.get("lng")),
            "lat": normalize_number_or_none(value.get("lat")),
            "confidence": safe_str(value.get("confidence"), "low") if safe_str(value.get("confidence"), "low") in ALLOWED_CONFIDENCE else "low",
        }

    write_json_atomic(cache_path, serialized)


def write_json_atomic(output_path: Path, payload: Any) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_name(output_path.name + ".tmp")
    tmp_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp_path.replace(output_path)


def normalize_results_for_write(results: list[JsonDict]) -> list[JsonDict]:
    sortable: list[JsonDict] = []
    unsortable: list[JsonDict] = []

    def sort_key(record: JsonDict) -> tuple[int, str]:
        sort_id = safe_str(record.get("id"))
        try:
            return int(sort_id), sort_id
        except ValueError:
            return 10**12, sort_id

    for row in results:
        row_id = safe_str(row.get("id"))
        if row_id:
            sortable.append(row)
        else:
            unsortable.append(row)

    sortable.sort(key=sort_key)
    return sortable + unsortable


def estimate_runtime_seconds(
    call_count: int,
    workers: int,
    min_request_interval: float,
    assumed_api_seconds: float = 4.0,
) -> float:
    effective_workers = max(1, workers)
    concurrent_rounds = (call_count + effective_workers - 1) // effective_workers
    return concurrent_rounds * assumed_api_seconds + max(0, call_count - 1) * min_request_interval


def print_dry_run_summary(
    base_rows: list[JsonDict],
    submit_mode: str,
    batch_size: int,
    workers: int,
    min_request_interval: float,
) -> None:
    batches = make_batches(base_rows, submit_mode, batch_size)
    call_count = len(base_rows) if submit_mode == "single" else len(batches)
    estimated_seconds = estimate_runtime_seconds(call_count, workers, min_request_interval)
    print("dry-run 预检通过")
    print(f"可处理景区数：{len(base_rows)}")
    print(f"提交模式：{submit_mode}")
    print(f"批次数：{len(batches)}")
    print(f"预计接口调用次数：{call_count}")
    print(f"batch-size：{batch_size}")
    print(f"workers：{workers}")
    print(f"min-request-interval：{min_request_interval}")
    print(f"预计耗时：约 {estimated_seconds:.1f} 秒")
    if base_rows:
        print(f"前 10 条景区名称：{[row['name'] for row in base_rows[:10]]}")
    if batches:
        print(f"批次大小：{[len(batch) for batch in batches]}")
        batch_heads = [batch[0]["name"] for batch in batches if batch]
        if batch_heads:
            print(f"每个批次的首条记录：{batch_heads}")


class OutputFileLock:
    def __init__(self, lock_path: Path, timeout_seconds: int = 300, stale_after_seconds: int = 24 * 60 * 60):
        self.lock_path = lock_path
        self.timeout_seconds = timeout_seconds
        self.stale_after_seconds = stale_after_seconds
        self._fd: int | None = None

    def __enter__(self):
        start = time.time()

        while True:
            try:
                self.lock_path.parent.mkdir(parents=True, exist_ok=True)
                self._fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_RDWR)
                os.write(self._fd, f"pid={os.getpid()} ts={time.time()}".encode("utf-8"))
                return self
            except FileExistsError:
                if self.lock_path.exists():
                    age = time.time() - self.lock_path.stat().st_mtime
                    if age > self.stale_after_seconds:
                        try:
                            self.lock_path.unlink()
                            continue
                        except OSError:
                            pass

                if time.time() - start >= self.timeout_seconds:
                    raise RuntimeError(f"输出文件正在被其他进程使用：{self.lock_path}")

                time.sleep(1)

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None

        try:
            if self.lock_path.exists():
                self.lock_path.unlink()
        except OSError:
            pass
