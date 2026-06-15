from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESOURCES_ROOT = PROJECT_ROOT / "resources"
SCENIC_JSON = RESOURCES_ROOT / "scenic" / "scenic.json"
MAP_WEB = RESOURCES_ROOT / "mapresource" / "mappic" / "410000_z10_web.webp"
MAP_GEOJSON = RESOURCES_ROOT / "mapresource" / "mapdata" / "Ali_Data_VGeoAtlas.geojson"
SCENIC_IMG_DIR = RESOURCES_ROOT / "mapresource" / "5Apic"


@lru_cache(maxsize=1)
def scenic_image_index() -> dict[str, str]:
    """Map scenic id -> public image URL for the normalised 5A photos."""
    if not SCENIC_IMG_DIR.exists():
        return {}
    index: dict[str, str] = {}
    for path in SCENIC_IMG_DIR.glob("*.webp"):
        index[path.stem] = f"/resources/mapresource/5Apic/{path.name}"
    return index


@lru_cache(maxsize=1)
def load_map_geo_bounds() -> dict[str, float]:
    if not MAP_GEOJSON.exists():
        raise FileNotFoundError(f"Missing map geojson: {MAP_GEOJSON}")

    with MAP_GEOJSON.open("r", encoding="utf-8") as f:
        geojson = json.load(f)

    lngs: list[float] = []
    lats: list[float] = []

    def walk(value: object) -> None:
        if isinstance(value, (list, tuple)) and len(value) >= 2 and isinstance(value[0], (int, float)) and isinstance(value[1], (int, float)):
            lngs.append(float(value[0]))
            lats.append(float(value[1]))
            return
        if isinstance(value, list):
            for item in value:
                walk(item)

    for feature in geojson.get("features", []):
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if isinstance(geometry, dict):
            walk(geometry.get("coordinates"))

    if not lngs or not lats:
        raise ValueError(f"No coordinates found in map geojson: {MAP_GEOJSON}")

    return {
        "minLng": min(lngs),
        "maxLng": max(lngs),
        "minLat": min(lats),
        "maxLat": max(lats),
    }


MAP_GEO_BOUNDS = load_map_geo_bounds()


def load_raw_scenic_rows() -> list[dict[str, object]]:
    if not SCENIC_JSON.exists():
        raise FileNotFoundError(f"Missing scenic data: {SCENIC_JSON}")
    with SCENIC_JSON.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return [item for item in data if item.get("name")]


def scenic_assets() -> dict[str, str]:
    return {
        # Web-optimised satellite base (downscaled from the 97MB source PNG to a
        # ~0.8MB WebP). The huge original made every map zoom janky.
        "mapLarge": "/resources/mapresource/mappic/410000_z10_web.webp",
        "mapSmall": "/resources/mapresource/mappic/410000_z10_web.webp",
        "geojson": "/resources/mapresource/mapdata/Ali_Data_VGeoAtlas.geojson",
        "mapName": "henan",
        "adcode": "410000",
    }
