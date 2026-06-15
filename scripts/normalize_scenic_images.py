"""把景区原图批量统一为 5A 详情用的 WebP。

规格（与 README「图片处理标准」一致）：
- 格式：WebP（RGB；带透明通道的源图会被展平）
- 尺寸：等比缩放，最长边 <= MAX_EDGE（仅缩小、不放大）
- 质量：quality=80、method=6
- 命名：按文件名中的 4 位景区 id 输出为 <id>.webp，覆盖同名文件

用法：
    python scripts/normalize_scenic_images.py <源目录> [--out <输出目录>] [--max-edge 1000] [--quality 80]

示例：
    python scripts/normalize_scenic_images.py resources/mapresource/cc
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = PROJECT_ROOT / "resources" / "mapresource" / "5Apic"
MAX_EDGE = 1000  # 最长边像素上限
QUALITY = 80
ID_PATTERN = re.compile(r"(\d{3,4})")


def normalize_scenic_image(
    src_path: Path,
    scenic_id: str,
    out_dir: Path,
    *,
    max_edge: int = MAX_EDGE,
    quality: int = QUALITY,
) -> Path:
    """统一为 5A 详情用的 WebP，返回输出文件路径。"""
    img = Image.open(src_path).convert("RGB")
    width, height = img.size
    if max(width, height) > max_edge:
        ratio = max_edge / max(width, height)
        size = (round(width * ratio), round(height * ratio))
        img = img.resize(size, Image.Resampling.LANCZOS)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{scenic_id}.webp"
    img.save(out_path, "WEBP", quality=quality, method=6)
    return out_path


def scenic_id_from_name(name: str) -> str | None:
    """从文件名提取 4 位景区 id（不足 4 位左补零）。"""
    match = ID_PATTERN.search(name)
    return match.group(1).zfill(4) if match else None


def kb(path: Path) -> int:
    return round(path.stat().st_size / 1024) if path.exists() else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="批量把景区原图统一为 5A 详情用的 WebP。")
    parser.add_argument("src", help="源图目录（图片文件名需含 4 位景区 id）")
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR), help=f"输出目录（默认 {DEFAULT_OUT_DIR}）")
    parser.add_argument("--max-edge", type=int, default=MAX_EDGE, help="最长边像素上限（默认 1000）")
    parser.add_argument("--quality", type=int, default=QUALITY, help="WebP 质量（默认 80）")
    args = parser.parse_args(argv)

    src_dir = Path(args.src)
    out_dir = Path(args.out)
    if not src_dir.is_dir():
        print(f"源目录不存在：{src_dir}", file=sys.stderr)
        return 1

    done = 0
    skipped: list[str] = []
    for entry in sorted(src_dir.iterdir()):
        if not entry.is_file():
            continue
        scenic_id = scenic_id_from_name(entry.name)
        if scenic_id is None:
            skipped.append(f"{entry.name}（文件名无 4 位 id）")
            continue
        out_path = out_dir / f"{scenic_id}.webp"
        old_kb = kb(out_path)
        try:
            normalize_scenic_image(entry, scenic_id, out_dir, max_edge=args.max_edge, quality=args.quality)
        except Exception as exc:  # noqa: BLE001 — 单张失败不应中断整批
            skipped.append(f"{entry.name}（处理失败：{exc}）")
            continue
        print(f"{entry.name:<24} -> {scenic_id}.webp   {old_kb}KB -> {kb(out_path)}KB")
        done += 1

    print(f"\n完成：{done} 张；输出目录 {out_dir}")
    if skipped:
        print("跳过：")
        for item in skipped:
            print(f"  - {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
