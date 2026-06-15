from __future__ import annotations

from typing import Any, TypedDict


class ScenicConfidence(TypedDict, total=False):
    tags: str
    summary: str
    lngLat: str
    ticketPrice: str
    openingHours: str


class ScenicSource(TypedDict, total=False):
    base: str
    enriched: str
    geo: str


class ScenicRecord(TypedDict, total=False):
    id: str
    name: str
    city: str
    level: str
    category: str
    recommendScore: int
    score: int
    lng: float | None
    lat: float | None
    x: float
    y: float
    image: str
    tags: list[str]
    summary: str
    playTime: str
    bestSeason: list[str]
    suitableFor: list[str]
    reason: str
    address: str
    ticketPrice: str
    openingHours: str
    dataConfidence: ScenicConfidence
    dataSource: ScenicSource


class CityHero(TypedDict, total=False):
    id: str
    name: str
    level: str
    score: int
    category: str
    summary: str
    playTime: str
    ticketPrice: str
    openingHours: str
    tags: list[str]


class CitySummary(TypedDict, total=False):
    id: str
    name: str
    label: str
    count: int
    visibleCount: int
    avgScore: float
    x: float
    y: float
    lng: float
    lat: float
    levels: dict[str, int]
    hero: CityHero
    topItems: list[dict[str, Any]]


class BootstrapPayload(TypedDict, total=False):
    stats: dict[str, Any]
    assets: dict[str, str]
    bounds: dict[str, float]
    records: list[ScenicRecord]
    cities: list[CitySummary]
    featured: list[ScenicRecord]
    topScenic: list[ScenicRecord]
    topCities: list[CitySummary]


class CityDetail(TypedDict, total=False):
    city: CitySummary
    records: list[ScenicRecord]
    featured: list[ScenicRecord]
