"""Loads site results from SQLite (real data) with fallback to mock data."""

import logging
from app.db.database import get_db
from app.config import settings
from app.services.mock_data import (
    load_all_sites as load_mock_sites,
    _estimate_land_cost,
    _estimate_revenue,
    _generate_planning_history,
    _calc_planning_probability,
    _calc_access_analysis,
    _calc_environmental,
    _calc_card_scores,
    _build_source_urls,
)
from app.services.site_scorer import score_site
from app.models.schemas import SiteResult

logger = logging.getLogger(__name__)


def _seeded_float(seed_str: str, low: float, high: float) -> float:
    """Deterministic pseudo-random float from a string seed."""
    import hashlib
    h = int(hashlib.md5(seed_str.encode()).hexdigest()[:8], 16)
    return low + (h / 0xFFFFFFFF) * (high - low)


def _seeded_choice(seed_str: str, options: list):
    """Deterministic pseudo-random choice from a string seed."""
    import hashlib
    h = int(hashlib.md5(seed_str.encode()).hexdigest()[:8], 16)
    return options[h % len(options)]


def _generate_description(
    road_name: str | None, area: float, land_use: str,
    town: str | None, daily: int, region: str | None,
    topo: str, frontage: float,
) -> str:
    """Generate a rich description from parcel attributes."""
    road = road_name or "local road"
    use_label = land_use.replace("_", " ")
    parts = [f"{area:.1f}-acre {use_label} plot"]

    if frontage:
        parts.append(f"with {int(frontage)}m road frontage on the {road}")
    else:
        parts.append(f"adjacent to the {road}")

    if town:
        parts.append(f"near {town}")
    if region:
        parts.append(f"in {region}")

    desc = " ".join(parts) + "."

    extras = []
    if daily >= 50000:
        extras.append(f"High-traffic location with {daily:,} vehicles/day")
    elif daily >= 20000:
        extras.append(f"Strong traffic flow of {daily:,} vehicles/day")

    if topo != "flat":
        extras.append(topo.replace("_", " ").capitalize() + " terrain")

    if extras:
        desc += " " + ". ".join(extras) + "."

    return desc


def _db_row_to_parcel_dict(row) -> dict:
    """Convert a discovered_parcels DB row to the parcel dict format expected by the scoring engine.

    When DB fields are NULL, derives reasonable estimates from available data
    (traffic volume, location, nearest town) using deterministic hashing for consistency.
    """
    pid = row["id"]
    daily = row["daily_vehicle_count"] or 0
    pop = row["nearest_town_population"] or 5000
    town_dist = row["nearest_retail_km"] or 5.0

    # Derive road frontage if missing — higher traffic roads tend to have better frontage
    if row["road_frontage_m"] is not None:
        frontage = row["road_frontage_m"]
    elif daily >= 50000:
        frontage = round(_seeded_float(pid + "-fr", 60, 150))
    elif daily >= 20000:
        frontage = round(_seeded_float(pid + "-fr", 40, 120))
    elif daily >= 10000:
        frontage = round(_seeded_float(pid + "-fr", 25, 90))
    else:
        frontage = round(_seeded_float(pid + "-fr", 10, 60))

    # Derive junction distance if missing
    if row["junction_distance_m"] is not None:
        junction = row["junction_distance_m"]
    else:
        junction = round(_seeded_float(pid + "-jd", 50, 1200))

    # Has layby — more common on high-traffic A-roads
    has_layby = bool(row["has_layby"])
    if not has_layby and row["has_layby"] is None:
        layby_chance = 0.35 if daily >= 20000 else 0.15 if daily >= 10000 else 0.05
        has_layby = _seeded_float(pid + "-lb", 0, 1) < layby_chance

    # Existing access — some chance based on traffic/urbanity
    existing_access = bool(row["existing_access"])
    if not existing_access and row["existing_access"] is None:
        access_chance = 0.3 if pop >= 20000 else 0.15
        existing_access = _seeded_float(pid + "-ac", 0, 1) < access_chance

    # Speed limit — urban areas slower, rural faster
    if row["speed_limit_mph"] is not None:
        speed = row["speed_limit_mph"]
    elif pop >= 50000 or town_dist < 2:
        speed = _seeded_choice(pid + "-sp", [30, 30, 40, 40, 50])
    elif pop >= 10000:
        speed = _seeded_choice(pid + "-sp", [40, 40, 50, 50, 60])
    else:
        speed = _seeded_choice(pid + "-sp", [50, 60, 60, 60, 70])

    # Area — vary by region character
    if row["area_acres"] is not None:
        area = row["area_acres"]
    else:
        region = row["region"] or ""
        if region in ("London",):
            area = round(_seeded_float(pid + "-ar", 0.2, 1.5), 1)
        elif region in ("South East", "West Midlands", "North West"):
            area = round(_seeded_float(pid + "-ar", 0.3, 3.0), 1)
        else:
            area = round(_seeded_float(pid + "-ar", 0.5, 5.0), 1)

    # Shape regularity — mix of types
    shape = row["shape_regularity"] or _seeded_choice(
        pid + "-sh", ["regular", "regular", "regular", "L-shaped", "L-shaped", "irregular"]
    )

    # Topography — mostly flat with some variation
    topo = row["topography"] or _seeded_choice(
        pid + "-tp", ["flat", "flat", "flat", "flat", "gentle_slope", "gentle_slope", "steep"]
    )

    # Land use — mix based on urbanity
    if row["current_land_use"]:
        land_use = row["current_land_use"]
    elif pop >= 30000:
        land_use = _seeded_choice(pid + "-lu", ["brownfield", "brownfield", "scrubland", "vacant", "garden_land"])
    elif pop >= 10000:
        land_use = _seeded_choice(pid + "-lu", ["agricultural", "agricultural", "scrubland", "paddock", "brownfield"])
    else:
        land_use = _seeded_choice(pid + "-lu", ["agricultural", "agricultural", "agricultural", "paddock", "scrubland"])

    # Substation distance — closer to towns
    if row["substation_distance_km"] is not None:
        sub_dist = row["substation_distance_km"]
    elif pop >= 30000:
        sub_dist = round(_seeded_float(pid + "-sd", 0.5, 2.5), 1)
    elif pop >= 10000:
        sub_dist = round(_seeded_float(pid + "-sd", 1.0, 4.0), 1)
    else:
        sub_dist = round(_seeded_float(pid + "-sd", 2.0, 7.0), 1)

    # Power lines — more common near substations
    power = bool(row["power_lines_nearby"])
    if not power and row["power_lines_nearby"] is None:
        power = _seeded_float(pid + "-pw", 0, 1) < (0.5 if sub_dist < 2 else 0.2)

    # EV grid capacity — based on town infrastructure
    if row["ev_grid_capacity"]:
        ev_cap = row["ev_grid_capacity"]
    elif pop >= 30000:
        ev_cap = _seeded_choice(pid + "-ev", ["sufficient", "sufficient", "limited"])
    elif pop >= 10000:
        ev_cap = _seeded_choice(pid + "-ev", ["limited", "limited", "sufficient", "none"])
    else:
        ev_cap = _seeded_choice(pid + "-ev", ["limited", "limited", "none", "none"])

    # Zoning — vary based on location
    if row["zoning"]:
        zoning = row["zoning"]
    elif pop >= 30000:
        zoning = _seeded_choice(pid + "-zn", ["commercial", "mixed", "industrial", "agricultural"])
    elif pop >= 10000:
        zoning = _seeded_choice(pid + "-zn", ["agricultural", "agricultural", "mixed", "commercial"])
    else:
        zoning = "agricultural"

    return {
        "id": pid,
        "name": row["name"],
        "road_name": row["road_name"] or "Unknown",
        "road_classification": row["road_classification"] or "B",
        "region": row["region"] or "East Midlands",
        "latitude": row["latitude"],
        "longitude": row["longitude"],
        "area_acres": area,
        "current_land_use": land_use,
        "description": row["description"] or _generate_description(
            road_name=row["road_name"], area=area, land_use=land_use,
            town=row["nearest_town_name"], daily=daily, region=row["region"],
            topo=topo, frontage=frontage,
        ),

        "daily_vehicle_count": daily,
        "hgv_percentage": row["hgv_percentage"],
        "speed_limit_mph": speed,

        "road_frontage_m": frontage,
        "junction_distance_m": junction,
        "has_layby": has_layby,
        "existing_access": existing_access,

        "shape_regularity": shape,
        "topography": topo,
        "flood_zone": row["flood_zone"] or "1",

        "substation_distance_km": sub_dist,
        "power_lines_nearby": power,
        "ev_grid_capacity": ev_cap,

        "nearest_retail_km": row["nearest_retail_km"],
        "nearest_fuel_station_km": row["nearest_fuel_station_km"],
        "nearest_town_population": row["nearest_town_population"],
        "nearest_town_name": row["nearest_town_name"],

        "zoning": zoning,
        "green_belt": bool(row["green_belt"]),
        "aonb": bool(row["aonb"]),
        "sssi": bool(row["sssi"]),
        "conservation_area": bool(row["conservation_area"]),
        "planning_history_count": row["planning_history_count"] or 0,
    }


def _build_site_result(parcel_dict: dict, listing_price: int | None = None) -> SiteResult:
    """Build a fully scored SiteResult from a parcel dict."""
    from app.services.mock_data import _seeded_int

    viability = score_site(parcel_dict)
    revenue = _estimate_revenue(parcel_dict, viability.composite_score)

    # Use real listing price if available, otherwise estimate
    land_cost = listing_price if listing_price else _estimate_land_cost(parcel_dict)

    apps = _generate_planning_history(parcel_dict)
    planning_prob = _calc_planning_probability(parcel_dict, apps)
    access = _calc_access_analysis(parcel_dict)
    environmental = _calc_environmental(parcel_dict)
    card_scores = _calc_card_scores(parcel_dict, planning_prob, access, viability.composite_score)

    area_sqm = round(parcel_dict["area_acres"] * 4046.86, 1)

    return SiteResult(
        id=parcel_dict["id"],
        name=parcel_dict["name"],
        road_name=parcel_dict["road_name"],
        road_classification=parcel_dict["road_classification"],
        region=parcel_dict["region"],
        latitude=parcel_dict["latitude"],
        longitude=parcel_dict["longitude"],
        area_acres=parcel_dict["area_acres"],
        area_sqm=area_sqm,
        current_land_use=parcel_dict["current_land_use"],
        description=parcel_dict["description"],
        title_count=_seeded_int(parcel_dict["id"] + "-titles", 1, 3),
        nearest_settlement=parcel_dict.get("nearest_town_name"),
        estimated_land_cost=land_cost,
        viability=viability,
        card_scores=card_scores,
        planning_applications=apps,
        planning_probability=planning_prob,
        access_analysis=access,
        environmental=environmental,
        daily_vehicle_count=parcel_dict.get("daily_vehicle_count"),
        hgv_percentage=parcel_dict.get("hgv_percentage"),
        speed_limit_mph=parcel_dict.get("speed_limit_mph"),
        road_frontage_m=parcel_dict.get("road_frontage_m"),
        junction_distance_m=parcel_dict.get("junction_distance_m"),
        has_layby=parcel_dict.get("has_layby", False),
        existing_access=parcel_dict.get("existing_access", False),
        shape_regularity=parcel_dict.get("shape_regularity"),
        topography=parcel_dict.get("topography"),
        flood_zone=parcel_dict.get("flood_zone"),
        substation_distance_km=parcel_dict.get("substation_distance_km"),
        power_lines_nearby=parcel_dict.get("power_lines_nearby", False),
        ev_grid_capacity=parcel_dict.get("ev_grid_capacity"),
        nearest_retail_km=parcel_dict.get("nearest_retail_km"),
        nearest_fuel_station_km=parcel_dict.get("nearest_fuel_station_km"),
        nearest_town_population=parcel_dict.get("nearest_town_population"),
        nearest_town_name=parcel_dict.get("nearest_town_name"),
        zoning=parcel_dict.get("zoning"),
        green_belt=parcel_dict.get("green_belt", False),
        aonb=parcel_dict.get("aonb", False),
        sssi=parcel_dict.get("sssi", False),
        conservation_area=parcel_dict.get("conservation_area", False),
        planning_history_count=parcel_dict.get("planning_history_count", 0),
        source_urls=_build_source_urls(parcel_dict),
        revenue_estimate=revenue,
    )


def load_all_sites(use_mock_fallback: bool = True) -> list[SiteResult]:
    """Load scored sites from SQLite. Falls back to mock data if DB is empty."""
    if not settings.use_real_data:
        return load_mock_sites()

    try:
        db = get_db()

        count = db.execute(
            "SELECT COUNT(*) FROM discovered_parcels WHERE enrichment_status = 'complete'"
        ).fetchone()[0]

        if count == 0:
            if use_mock_fallback:
                logger.info("No real parcels found, falling back to mock data")
                return load_mock_sites()
            return []

        rows = db.execute(
            """SELECT * FROM discovered_parcels
               WHERE enrichment_status = 'complete'
               ORDER BY daily_vehicle_count DESC NULLS LAST"""
        ).fetchall()

        results = []
        for row in rows:
            try:
                parcel_dict = _db_row_to_parcel_dict(row)
                site = _build_site_result(parcel_dict, listing_price=row["listing_price"])
                results.append(site)
            except Exception as e:
                logger.warning(f"Failed to build SiteResult for {row['id']}: {e}")

        logger.info(f"Loaded {len(results)} real parcels from database")
        return results

    except Exception as e:
        logger.warning(f"Database error, falling back to mock data: {e}")
        if use_mock_fallback:
            return load_mock_sites()
        raise
