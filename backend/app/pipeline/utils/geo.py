"""Geospatial utilities — haversine distance, region lookups."""

import json
import math
from pathlib import Path

# DfT region_id → UK region name mapping
DFT_REGION_MAP = {
    1: "South West",
    2: "East Midlands",
    3: "Scotland",
    4: "Wales",
    5: "North West",
    6: "London",
    7: "East of England",
    8: "Yorkshire and the Humber",
    9: "South East",
    10: "West Midlands",
    11: "North East",
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in km between two lat/lng points."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


_towns_cache: list[dict] | None = None


def _load_towns() -> list[dict]:
    global _towns_cache
    if _towns_cache is None:
        path = Path(__file__).resolve().parent.parent.parent / "data" / "uk_towns.json"
        if path.exists():
            with open(path) as f:
                _towns_cache = json.load(f)
        else:
            _towns_cache = []
    return _towns_cache


def find_nearest_town(lat: float, lng: float) -> dict | None:
    """Find the nearest town from uk_towns.json. Returns {name, population, distance_km}."""
    towns = _load_towns()
    if not towns:
        return None

    best = None
    best_dist = float("inf")
    for t in towns:
        d = haversine_km(lat, lng, t["latitude"], t["longitude"])
        if d < best_dist:
            best_dist = d
            best = t
    if best:
        return {"name": best["name"], "population": best["population"], "distance_km": round(best_dist, 1)}
    return None


def dft_region_to_uk_region(region_id: int) -> str:
    """Map DfT region_id to UK region name."""
    return DFT_REGION_MAP.get(region_id, "East Midlands")
