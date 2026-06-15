from __future__ import annotations

from flask import Blueprint, jsonify, request, send_from_directory

from backend.services.scenic_service import (
    get_bootstrap_payload,
    get_city_detail,
    get_record_detail,
    get_summary,
    search_catalog,
    query_city_summaries,
    query_scenic_records,
)
from backend.storage.scenic_repository import RESOURCES_ROOT


api = Blueprint("api", __name__)


@api.get("/health")
def health():
    return jsonify({"ok": True})


@api.get("/bootstrap")
def bootstrap():
    return jsonify(get_bootstrap_payload())


@api.get("/summary")
def summary():
    return jsonify(get_summary())


@api.get("/cities")
def cities():
    level = request.args.get("level")
    query = request.args.get("q")
    return jsonify(query_city_summaries(level=level, query=query))


@api.get("/cities/<path:city_ref>")
def city_detail(city_ref: str):
    detail = get_city_detail(city_ref)
    if detail is None:
        return jsonify({"error": "city_not_found", "city": city_ref}), 404
    return jsonify(detail)


@api.get("/scenic")
def scenic():
    city = request.args.get("city")
    level = request.args.get("level")
    query = request.args.get("q")
    min_score = request.args.get("minScore", type=int)
    limit = request.args.get("limit", type=int)
    offset = request.args.get("offset", default=0, type=int)
    return jsonify(
        query_scenic_records(
            city=city,
            level=level,
            query=query,
            min_score=min_score,
            limit=limit,
            offset=offset,
        )
    )


@api.get("/scenic/<path:record_id>")
def scenic_detail(record_id: str):
    detail = get_record_detail(record_id)
    if detail is None:
        return jsonify({"error": "record_not_found", "id": record_id}), 404
    return jsonify(detail)


@api.get("/top")
def top():
    limit = request.args.get("limit", default=12, type=int)
    payload = get_bootstrap_payload()
    return jsonify(
        {
            "cities": payload["topCities"][: max(limit, 0)],
            "scenic": payload["topScenic"][: max(limit, 0)],
        }
    )


@api.get("/search")
def search():
    city = request.args.get("city")
    level = request.args.get("level")
    query = request.args.get("q")
    min_score = request.args.get("minScore", type=int)
    # No limit param => return every match (no arbitrary cap). Pass ?limit=N to cap.
    limit = request.args.get("limit", type=int)
    return jsonify(
        search_catalog(
            city=city,
            level=level,
            query=query,
            min_score=min_score,
            limit=limit,
        )
    )


@api.get("/resources/<path:filename>")
def resources(filename: str):
    return send_from_directory(RESOURCES_ROOT, filename)
