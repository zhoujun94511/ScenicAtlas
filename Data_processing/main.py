"""
Excel -> DeepSeek -> JSON
python main.py --submit-mode batch --batch-size 10 --workers 4
"""

from __future__ import annotations

import argparse
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from scenic_pipeline.scenic_api import (
    ApiRateLimiter,
    call_deepseek,
    call_deepseek_batch,
    create_client,
    geocode_with_baidu,
    process_batch_task,
)
from scenic_pipeline.scenic_io import (
    OutputFileLock,
    load_env_file,
    load_existing_results,
    load_geo_cache,
    make_batches,
    normalize_results_for_write,
    print_dry_run_summary,
    save_geo_cache,
    write_json_atomic,
    read_excel_rows,
)
from scenic_pipeline.scenic_schema import (
    JsonDict,
    calc_recommend_score,
    TokenStats,
    merge_base_and_enriched,
    safe_str,
    sanitize_enriched_payload,
    set_geocoded_coordinates,
)


# Default input Excel: the `SCENIC_INPUT` env var if set, else the file at the
# repo root (one level up from Data_processing/). Pass --input to override.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = Path(os.environ.get("SCENIC_INPUT") or PROJECT_ROOT / "4e3502fa3f1a4eb789125de752035fea.xlsx")

COLUMN_MAP = {
    "name": "景区名称",
    "city": "所在地市",
    "level": "等级",
}


def normalize_existing_record(item: JsonDict) -> JsonDict:
    normalized: JsonDict = {
        "id": safe_str(item.get("id")),
        "name": safe_str(item.get("name")),
        "city": safe_str(item.get("city")),
        "level": safe_str(item.get("level")),
        "province": safe_str(item.get("province"), "河南省") or "河南省",
        **sanitize_enriched_payload(item),
    }
    level = safe_str(normalized.get("level"))
    category = safe_str(normalized.get("category"))
    tags = normalized.get("tags")
    if not isinstance(tags, list):
        tags = []
    normalized["recommendScore"] = calc_recommend_score(
        level,
        category,
        tags,
    )
    error = safe_str(item.get("_error"))
    if error:
        normalized["_error"] = error
    return normalized


def print_token_summary(token_stats: TokenStats) -> None:
    snapshot = token_stats.snapshot()
    print("Token 统计")
    print(f"prompt_tokens：{snapshot['prompt_tokens']}")
    print(f"completion_tokens：{snapshot['completion_tokens']}")
    print(f"total_tokens：{snapshot['total_tokens']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(DEFAULT_INPUT), help="输入 Excel 文件路径")
    parser.add_argument("--output", default=r"outputs\scenic.json", help="输出 JSON 文件路径")
    parser.add_argument("--sheet", default=0, help="Sheet 名称或序号")
    parser.add_argument("--limit", type=int, default=None, help="测试时限制处理数量")
    parser.add_argument(
        "--submit-mode",
        choices=("single", "batch", "all"),
        default="batch",
        help="single 单条提交，batch 按批次提交，all 一次提交全部可处理数据",
    )
    parser.add_argument("--batch-size", type=int, default=10, help="批量提交时每批处理的数量")
    parser.add_argument(
        "--resume",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="是否从已有输出文件中恢复并跳过已处理记录",
    )
    parser.add_argument(
        "--flush-every-batch",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="是否每批次完成后立刻原子写盘",
    )
    parser.add_argument("--lock-timeout", type=int, default=300, help="等待输出文件锁的最长秒数")
    parser.add_argument("--workers", type=int, default=1, help="批处理并发数，1 表示串行")
    parser.add_argument("--min-request-interval", type=float, default=0.0, help="两次 API 请求之间的最小秒数")
    parser.add_argument("--dry-run", action="store_true", help="只扫描 Excel 并预览批次，不请求接口")
    args = parser.parse_args()

    load_env_file()

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        raise FileNotFoundError(f"输入文件不存在：{input_path}")

    base_rows = read_excel_rows(input_path, args.sheet, args.limit, COLUMN_MAP)

    if args.dry_run:
        print_dry_run_summary(
            base_rows,
            args.submit_mode,
            args.batch_size,
            max(1, args.workers),
            args.min_request_interval,
        )
        return

    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("请先在 .env 或环境变量中设置 DEEPSEEK_API_KEY")

    model = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    baidu_ak = os.getenv("BAIDU_AK", "")
    try:
        baidu_qps = float(os.getenv("BAIDU_QPS", "3"))
    except ValueError:
        baidu_qps = 3.0

    lock_path = output_path.with_name(output_path.name + ".lock")
    token_stats = TokenStats()
    geo_cache_path = Path(r"cache\geo_cache.json")
    geocode_cache: dict[str, JsonDict] = load_geo_cache(geo_cache_path)
    geocode_cache_lock = threading.Lock()
    geocode_rate_limiter = ApiRateLimiter(1.0 / baidu_qps) if baidu_qps > 0 else None

    with OutputFileLock(lock_path, timeout_seconds=args.lock_timeout):
        results: list[JsonDict] = []

        if not base_rows:
            write_json_atomic(output_path, [])
            print(f"完成：{output_path.resolve()}（没有可处理的景区记录）")
            return

        if args.resume:
            existing_results = load_existing_results(output_path, normalize_existing_record)
            processed_ids = {
                safe_str(item.get("id"))
                for item in existing_results
                if safe_str(item.get("id"))
            }
            if processed_ids:
                base_rows = [row for row in base_rows if safe_str(row.get("id")) not in processed_ids]
                results.extend(normalize_results_for_write(existing_results))
                print(f"恢复模式：已跳过 {len(processed_ids)} 条已处理记录")

        if not base_rows:
            write_json_atomic(output_path, results)
            print(f"完成：{output_path.resolve()}（所有记录已处理）")
            return

        rate_limiter = ApiRateLimiter(args.min_request_interval)

        if args.submit_mode == "single":
            client = create_client(api_key, base_url)
            for seq, base in enumerate(base_rows, start=1):
                print(f"[{seq}/{len(base_rows)}] 正在处理：{base['name']}")
                enriched = call_deepseek(
                    client,
                    model,
                    base,
                    rate_limiter=rate_limiter,
                    token_stats=token_stats,
                )
                record = merge_base_and_enriched(base, enriched)
                cache_size_before = len(geocode_cache)
                lng, lat, confidence = geocode_with_baidu(
                    record,
                    baidu_ak,
                    cache=geocode_cache,
                    cache_lock=geocode_cache_lock,
                    rate_limiter=geocode_rate_limiter,
                )
                record = set_geocoded_coordinates(record, lng, lat, confidence)
                results.append(record)
                if len(geocode_cache) != cache_size_before:
                    save_geo_cache(geo_cache_path, geocode_cache, geocode_cache_lock)
                if args.flush_every_batch:
                    write_json_atomic(output_path, normalize_results_for_write(results))
        else:
            batches = make_batches(base_rows, args.submit_mode, args.batch_size)
            workers = max(1, args.workers)

            if workers == 1 or len(batches) <= 1:
                client = create_client(api_key, base_url)
                for batch_index, batch in enumerate(batches, start=1):
                    start_name = batch[0]["name"] if batch else ""
                    print(f"[批次 {batch_index}/{len(batches)}] 正在处理：{start_name}（{len(batch)} 条）")
                    enriched_batch = call_deepseek_batch(
                        client,
                        model,
                        batch,
                        rate_limiter=rate_limiter,
                        token_stats=token_stats,
                    )
                    geocoded_batch: list[JsonDict] = []
                    cache_size_before = len(geocode_cache)
                    for record in enriched_batch:
                        lng, lat, confidence = geocode_with_baidu(
                            record,
                            baidu_ak,
                            cache=geocode_cache,
                            cache_lock=geocode_cache_lock,
                            rate_limiter=geocode_rate_limiter,
                        )
                        geocoded_batch.append(set_geocoded_coordinates(record, lng, lat, confidence))

                    results.extend(geocoded_batch)
                    if len(geocode_cache) != cache_size_before:
                        save_geo_cache(geo_cache_path, geocode_cache, geocode_cache_lock)
                    if args.flush_every_batch:
                        write_json_atomic(output_path, normalize_results_for_write(results))
            else:
                completed_batches: dict[int, list[JsonDict]] = {}
                total_batches = len(batches)
                with ThreadPoolExecutor(max_workers=workers) as executor:
                    future_map = {
                        executor.submit(
                            process_batch_task,
                            batch_index,
                            batch,
                            api_key,
                            base_url,
                            model,
                            rate_limiter,
                            token_stats,
                        ): batch_index
                        for batch_index, batch in enumerate(batches, start=1)
                    }

                    for future in as_completed(future_map):
                        batch_result_index, enriched_batch = future.result()
                        cache_size_before = len(geocode_cache)
                        completed_batches[batch_result_index] = [
                            set_geocoded_coordinates(
                                record,
                                *geocode_with_baidu(
                                    record,
                                    baidu_ak,
                                    cache=geocode_cache,
                                    cache_lock=geocode_cache_lock,
                                    rate_limiter=geocode_rate_limiter,
                                ),
                            )
                            for record in enriched_batch
                        ]
                        if len(geocode_cache) != cache_size_before:
                            save_geo_cache(geo_cache_path, geocode_cache, geocode_cache_lock)
                        batch = batches[batch_result_index - 1]
                        start_name = batch[0]["name"] if batch else ""
                        print(f"[批次 {batch_result_index}/{total_batches}] 已完成：{start_name}（{len(batch)} 条）")

                        if args.flush_every_batch:
                            aggregated = list(results)
                            for idx in sorted(completed_batches):
                                aggregated.extend(completed_batches[idx])
                            write_json_atomic(output_path, normalize_results_for_write(aggregated))

                for batch_index in sorted(completed_batches):
                    results.extend(completed_batches[batch_index])

        write_json_atomic(output_path, normalize_results_for_write(results))

        print(f"完成：{output_path.resolve()}")
        print_token_summary(token_stats)


if __name__ == "__main__":
    main()
