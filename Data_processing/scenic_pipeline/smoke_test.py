from __future__ import annotations

import argparse
import os
from pathlib import Path

from main import COLUMN_MAP, DEFAULT_INPUT
from scenic_pipeline.scenic_io import (
    load_env_file,
    print_dry_run_summary,
    read_excel_rows,
)
from scenic_pipeline.scenic_schema import merge_base_and_enriched, sanitize_enriched_payload


def mask_secret(value: str, visible: int = 4) -> str:
    if not value:
        return ""
    if len(value) <= visible:
        return "*" * len(value)
    return value[:visible] + "..." + "*" * 4


def run() -> int:
    parser = argparse.ArgumentParser(description="ScenicAtlas pipeline smoke test")
    parser.add_argument("--input", default=str(DEFAULT_INPUT), help="Excel 输入文件路径")
    parser.add_argument("--sheet", default=0, help="Sheet 名称或序号")
    parser.add_argument("--limit", type=int, default=20, help="读取前多少条做自测")
    parser.add_argument("--batch-size", type=int, default=10, help="批次大小")
    parser.add_argument("--submit-mode", choices=("single", "batch", "all"), default="batch")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--min-request-interval", type=float, default=0.8)
    args = parser.parse_args()

    load_env_file()

    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

    print("[1/4] .env 检查")
    print(f"DEEPSEEK_API_KEY: {'present ' + mask_secret(api_key) if api_key else 'missing'}")
    print(f"DEEPSEEK_MODEL: {model}")
    print(f"DEEPSEEK_BASE_URL: {base_url}")
    if not api_key:
        print("FAIL: 缺少 DEEPSEEK_API_KEY")
        return 1

    print("\n[2/4] Excel 扫描检查")
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"FAIL: 输入文件不存在: {input_path}")
        return 1

    rows = read_excel_rows(input_path, args.sheet, args.limit, COLUMN_MAP)
    print(f"读取记录数: {len(rows)}")
    if rows:
        print(f"首条记录: {rows[0]}")

    print("\n[3/4] dry-run 预览检查")
    print_dry_run_summary(rows, args.submit_mode, args.batch_size, args.workers, args.min_request_interval)

    print("\n[4/4] schema 清洗检查")
    dirty_payload = {
        "tags": ["A", 123, "B", "C", "D", "E", "F"],
        "summary": "测试摘要",
        "playTime": "3天",
        "bestSeason": ["春", "夏", "X"],
        "suitableFor": ["亲子", "情侣", None, "朋友"],
        "reason": "测试原因",
        "address": "测试地址",
        "lng": "112.5",
        "lat": "34.5",
        "ticketPrice": None,
        "openingHours": "",
        "dataConfidence": {
            "tags": "high",
            "summary": "medium",
            "lngLat": "bad",
            "ticketPrice": "low",
            "openingHours": "low",
        },
        "dataSource": {
            "base": "Excel",
            "enriched": "DeepSeek",
        },
        "extraField": "should_be_removed",
    }
    cleaned = sanitize_enriched_payload(dirty_payload)
    merged = merge_base_and_enriched(
        {"id": "0001", "name": "测试景区", "city": "测试市", "level": "A", "province": "河南省"},
        dirty_payload,
    )

    assert "extraField" not in cleaned
    assert cleaned["playTime"] == ""
    assert cleaned["ticketPrice"] == "以景区公告为准"
    assert cleaned["lng"] == 112.5
    assert cleaned["dataConfidence"]["lngLat"] == "low"
    assert merged["id"] == "0001"
    assert merged["tags"]
    print("schema 清洗检查通过")

    print("\nSMOKE TEST PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
