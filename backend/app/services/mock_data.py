"""Loads mock parcels and builds scored SiteResult objects."""

import hashlib
from app.data.mock_parcels import MOCK_PARCELS
from app.data.scoring_benchmarks import (
    REVENUE_CONVENIENCE_STORE, REVENUE_EV_CHARGING,
    REVENUE_PARCEL_LOCKERS, REVENUE_FOOD_KIOSK,
)
from app.models.schemas import (
    SiteResult, RevenueEstimate, PlanningApplication,
    PlanningProbabilityScore, AccessAnalysis, EnvironmentalConstraints,
    PropertyCardScores,
)
from app.services.site_scorer import score_site


# ── Land cost estimation ───────────────────────────────────────

_REGION_PRICE_PER_ACRE = {
    "South East": 85000, "London": 250000, "South West": 55000,
    "East of England": 65000, "East Midlands": 45000, "West Midlands": 50000,
    "North West": 42000, "North East": 32000,
    "Yorkshire and the Humber": 38000, "Wales": 30000, "Scotland": 28000,
}

_ZONING_MULT = {
    "commercial": 3.5, "industrial": 2.8, "mixed": 2.2,
    "agricultural": 1.0, "forestry": 0.8, "green_belt": 0.6,
}

_ROAD_MULT = {"motorway_junction": 1.8, "A": 1.3, "B": 1.0}

_LAND_USE_MULT = {
    "brownfield": 2.0, "vacant": 1.5, "scrubland": 1.1, "garden_land": 1.4,
    "paddock": 1.0, "grassland": 0.9, "agricultural": 1.0,
    "rough_grazing": 0.7, "forestry_edge": 0.8, "industrial_edge": 1.6,
}


def _estimate_land_cost(parcel: dict) -> int:
    base = _REGION_PRICE_PER_ACRE.get(parcel.get("region", ""), 40000)
    zoning = _ZONING_MULT.get(parcel.get("zoning", ""), 1.0)
    road = _ROAD_MULT.get(parcel.get("road_classification", ""), 1.0)
    land_use = _LAND_USE_MULT.get(parcel.get("current_land_use", ""), 1.0)
    acres = parcel.get("area_acres", 1.0)
    total = round(base * zoning * road * land_use * acres / 5000) * 5000
    return max(total, 15000)


def _estimate_revenue(parcel: dict, composite_score: int) -> RevenueEstimate:
    factor = composite_score / 100.0
    conv = int(REVENUE_CONVENIENCE_STORE * factor) if parcel.get("area_acres", 0) >= 0.5 else None
    ev = int(REVENUE_EV_CHARGING * factor) if parcel.get("ev_grid_capacity") in ("sufficient", "limited") else None
    parcel_lock = int(REVENUE_PARCEL_LOCKERS * factor) if (parcel.get("daily_vehicle_count") or 0) >= 8000 else None
    food = int(REVENUE_FOOD_KIOSK * factor) if parcel.get("area_acres", 0) >= 0.3 else None
    total = sum(v for v in [conv, ev, parcel_lock, food] if v)
    return RevenueEstimate(
        convenience_store=conv, ev_charging=ev,
        parcel_lockers=parcel_lock, food_kiosk=food,
        total_annual=total if total else None,
    )


# ── Mock planning history generator ───────────────────────────

_APP_TYPES = [
    ("Change of use", "Agricultural", "Retail / commercial"),
    ("Change of use", "Agricultural", "Mixed use roadside services"),
    ("Full planning", "Vacant land", "Petrol filling station"),
    ("Full planning", "Scrubland", "Drive-through restaurant"),
    ("Outline", "Paddock", "Commercial development"),
    ("Full planning", "Agricultural", "EV charging hub"),
    ("Change of use", "Industrial", "Retail with parking"),
    ("Full planning", "Grassland", "Roadside services"),
    ("Outline", "Agricultural", "Mixed commercial and EV"),
    ("Full planning", "Brownfield", "Convenience store and forecourt"),
]

_DECISIONS = ["Approved", "Approved", "Approved", "Refused", "Withdrawn"]
_APPEAL_RESULTS = [None, None, None, "Allowed", "Dismissed"]


def _seeded_int(seed: str, lo: int, hi: int) -> int:
    h = int(hashlib.md5(seed.encode()).hexdigest()[:8], 16)
    return lo + (h % (hi - lo + 1))


def _generate_planning_history(parcel: dict) -> list[PlanningApplication]:
    """Generate realistic mock planning applications near the site."""
    pid = parcel["id"]
    count = parcel.get("planning_history_count", 0)
    if count == 0:
        return []

    apps = []
    for i in range(min(count, 6)):
        seed = f"{pid}-{i}"
        app_idx = _seeded_int(seed, 0, len(_APP_TYPES) - 1)
        app_type, prev_use, proposed_use = _APP_TYPES[app_idx]
        dec_idx = _seeded_int(f"{seed}-d", 0, len(_DECISIONS) - 1)
        decision = _DECISIONS[dec_idx]
        year = _seeded_int(f"{seed}-y", 2018, 2025)
        month = _seeded_int(f"{seed}-m", 1, 12)
        dist = round(_seeded_int(f"{seed}-dist", 2, 30) / 10, 1)

        appeal = None
        if decision == "Refused":
            ap_idx = _seeded_int(f"{seed}-a", 0, len(_APPEAL_RESULTS) - 1)
            appeal = _APPEAL_RESULTS[ap_idx]

        apps.append(PlanningApplication(
            application_id=f"PA/{year}/{_seeded_int(f'{seed}-ref', 1000, 9999)}",
            application_type=app_type,
            decision=decision,
            decision_date=f"{year}-{month:02d}-15",
            distance_from_site=dist,
            previous_use=prev_use,
            proposed_use=proposed_use,
            appeal_result=appeal,
        ))

    return apps


# ── Planning probability score (Section 5 weights) ────────────

def _calc_planning_probability(parcel: dict, apps: list[PlanningApplication]) -> PlanningProbabilityScore:
    """Calculate planning probability 0-100 with weighted components."""
    signals = []

    # 1. Commercial precedent (25%)
    approved_nearby = sum(1 for a in apps if a.decision == "Approved" and a.distance_from_site <= 2.0)
    if approved_nearby >= 3:
        comm_prec = 25
        signals.append(f"{approved_nearby} approved commercial apps within 2km")
    elif approved_nearby >= 1:
        comm_prec = 15
        signals.append(f"{approved_nearby} approved app(s) within 2km")
    elif parcel.get("nearest_retail_km", 99) < 3:
        comm_prec = 10
        signals.append("Existing retail within 3km")
    else:
        comm_prec = 5
        signals.append("No commercial precedent nearby")

    # 2. Zoning compatibility (20%)
    zoning = parcel.get("zoning", "")
    if zoning in ("commercial", "industrial", "mixed"):
        zone_compat = 20
        signals.append(f"{zoning.title()} zoning — compatible")
    elif zoning == "agricultural":
        zone_compat = 8
        signals.append("Agricultural — change of use needed")
    else:
        zone_compat = 4
        signals.append(f"{zoning.title()} zoning — challenging")

    # 3. Highway access feasibility (20%)
    access = parcel.get("existing_access", False)
    frontage = parcel.get("road_frontage_m", 0) or 0
    speed = parcel.get("speed_limit_mph", 60) or 60
    if access and frontage >= 50 and speed <= 50:
        hwy_access = 20
        signals.append("Good access: existing entrance, adequate frontage, low speed")
    elif access and frontage >= 30:
        hwy_access = 14
        signals.append("Moderate access feasibility")
    elif access:
        hwy_access = 8
        signals.append("Access exists but frontage limited")
    else:
        hwy_access = 4
        signals.append("No existing access — new junction required")

    # 4. Environmental constraints (15%)
    constraints = sum([
        parcel.get("green_belt", False),
        parcel.get("aonb", False),
        parcel.get("sssi", False),
        parcel.get("conservation_area", False),
        parcel.get("flood_zone", "1") in ("2", "3"),
    ])
    if constraints == 0:
        env_score = 15
        signals.append("No environmental constraints")
    elif constraints == 1:
        env_score = 8
        signals.append("1 environmental constraint")
    else:
        env_score = 3
        signals.append(f"{constraints} environmental constraints")

    # 5. Traffic suitability (10%)
    daily = parcel.get("daily_vehicle_count", 0) or 0
    if daily >= 15000:
        traffic = 10
        signals.append(f"{daily:,} daily vehicles — strong demand case")
    elif daily >= 8000:
        traffic = 6
    else:
        traffic = 3

    # 6. LA approval history (10%)
    total_apps = len(apps)
    approved = sum(1 for a in apps if a.decision == "Approved")
    if total_apps >= 3 and approved / total_apps >= 0.6:
        la_hist = 10
        signals.append(f"{approved}/{total_apps} apps approved — favourable LA")
    elif total_apps >= 1:
        la_hist = 5
        signals.append(f"{approved}/{total_apps} apps approved")
    else:
        la_hist = 3
        signals.append("No local planning history")

    overall = comm_prec + zone_compat + hwy_access + env_score + traffic + la_hist

    return PlanningProbabilityScore(
        overall=overall,
        commercial_precedent=comm_prec,
        zoning_compatibility=zone_compat,
        highway_access=hwy_access,
        environmental_constraints=env_score,
        traffic_suitability=traffic,
        la_approval_history=la_hist,
        signals=signals,
    )


# ── Access & Highways Analysis ─────────────────────────────────

def _calc_access_analysis(parcel: dict) -> AccessAnalysis:
    road_class = parcel.get("road_classification", "B")
    road_label = {"A": "A-road", "B": "B-road", "motorway_junction": "A-road (motorway junction)"}.get(road_class, road_class)

    frontage = parcel.get("road_frontage_m", 0) or 0
    speed = parcel.get("speed_limit_mph", 60) or 60
    access = parcel.get("existing_access", False)
    junction = parcel.get("junction_distance_m", 9999) or 9999

    # Visibility estimate based on frontage + speed
    if frontage >= 80 and speed <= 50:
        vis = "good"
    elif frontage >= 40 or speed <= 40:
        vis = "moderate"
    else:
        vis = "poor"

    # Access score 0-100
    score = 0
    if access:
        score += 30
    if frontage >= 80:
        score += 25
    elif frontage >= 50:
        score += 15
    elif frontage >= 30:
        score += 8
    if speed <= 40:
        score += 20
    elif speed <= 50:
        score += 12
    elif speed <= 60:
        score += 6
    if junction <= 200:
        score += 15
    elif junction <= 500:
        score += 8
    if parcel.get("has_layby"):
        score += 10

    return AccessAnalysis(
        road_type=road_label,
        daily_traffic_volume=parcel.get("daily_vehicle_count"),
        speed_limit=parcel.get("speed_limit_mph"),
        junction_distance=parcel.get("junction_distance_m"),
        visibility_estimate=vis,
        access_score=min(score, 100),
    )


# ── Environmental Constraints ─────────────────────────────────

def _calc_environmental(parcel: dict) -> EnvironmentalConstraints:
    gb = parcel.get("green_belt", False)
    aonb = parcel.get("aonb", False)
    sssi = parcel.get("sssi", False)
    cons = parcel.get("conservation_area", False)
    flood = parcel.get("flood_zone", "1")
    # Mock: derive protected_habitat and ancient_woodland from sssi/aonb
    protected = sssi
    ancient = aonb and sssi

    count = sum([gb, aonb, sssi, cons, flood in ("2", "3"), protected, ancient])
    if count == 0:
        risk = "Low"
    elif count <= 2:
        risk = "Medium"
    elif count <= 4:
        risk = "High"
    else:
        risk = "Very High"

    return EnvironmentalConstraints(
        flood_zone=flood,
        green_belt=gb,
        protected_habitat=protected,
        ancient_woodland_proximity=ancient,
        conservation_area=cons,
        aonb=aonb,
        sssi=sssi,
        constraint_count=count,
        risk_level=risk,
    )


# ── Property Card 5 Summary Scores (Section 8) ────────────────

def _calc_card_scores(
    parcel: dict,
    planning_prob: PlanningProbabilityScore,
    access: AccessAnalysis,
    viability_composite: int,
) -> PropertyCardScores:
    planning = planning_prob.overall

    access_s = access.access_score

    # Commercial: scale from viability commercial + traffic groups
    daily = parcel.get("daily_vehicle_count", 0) or 0
    pop = parcel.get("nearest_town_population", 0) or 0
    fuel_gap = parcel.get("nearest_fuel_station_km", 0) or 0
    commercial = min(100, int(
        (min(daily, 40000) / 40000) * 40 +
        (min(pop, 100000) / 100000) * 30 +
        (min(fuel_gap, 10) / 10) * 30
    ))

    # Delivery: combines parcel shape, topography, grid, access
    delivery = 0
    if parcel.get("shape_regularity") == "regular":
        delivery += 25
    elif parcel.get("shape_regularity") == "L-shaped":
        delivery += 15
    else:
        delivery += 8
    if parcel.get("topography") == "flat":
        delivery += 25
    elif parcel.get("topography") == "gentle_slope":
        delivery += 15
    else:
        delivery += 5
    if parcel.get("ev_grid_capacity") == "sufficient":
        delivery += 25
    elif parcel.get("ev_grid_capacity") == "limited":
        delivery += 15
    else:
        delivery += 5
    if parcel.get("existing_access"):
        delivery += 15
    if parcel.get("power_lines_nearby"):
        delivery += 10
    delivery = min(delivery, 100)

    # Confidence: weighted average of other 4
    confidence = int(planning * 0.3 + access_s * 0.25 + commercial * 0.25 + delivery * 0.2)

    return PropertyCardScores(
        planning_score=planning,
        access_score=access_s,
        commercial_score=commercial,
        delivery_score=delivery,
        confidence_score=min(confidence, 100),
    )


# ── Source URLs — real UK land platforms ───────────────────────

def _build_source_urls(parcel: dict) -> dict[str, str]:
    """Generate links to real UK land search/registry platforms."""
    lat = parcel["latitude"]
    lng = parcel["longitude"]
    region = parcel.get("region", "").replace(" ", "+")
    acres = parcel.get("area_acres", 1.0)

    # Approximate price range for Rightmove search
    cost_low = max(10000, int(acres * 20000))
    cost_high = int(acres * 300000)

    return {
        "Google Maps": f"https://www.google.com/maps/@{lat},{lng},15z",
        "HM Land Registry": f"https://search-property-information.service.gov.uk/search/map?lat={lat}&lng={lng}&zoom=15",
        "Rightmove Land": f"https://www.rightmove.co.uk/land-for-sale/find.html?searchLocation={lat}%2C{lng}&radius=3.0&minPrice={cost_low}&maxPrice={cost_high}&propertyTypes=land",
        "OnTheMarket": f"https://www.onthemarket.com/land/property/?search-lat={lat}&search-lng={lng}&radius=3",
        "Plotfinder": f"https://www.plotfinder.net/land-for-sale?latitude={lat}&longitude={lng}&radius=3",
    }


# ── Main loader ────────────────────────────────────────────────

def load_all_sites() -> list[SiteResult]:
    results = []
    for p in MOCK_PARCELS:
        viability = score_site(p)
        revenue = _estimate_revenue(p, viability.composite_score)
        land_cost = _estimate_land_cost(p)

        apps = _generate_planning_history(p)
        planning_prob = _calc_planning_probability(p, apps)
        access = _calc_access_analysis(p)
        environmental = _calc_environmental(p)
        card_scores = _calc_card_scores(p, planning_prob, access, viability.composite_score)

        area_sqm = round(p["area_acres"] * 4046.86, 1)

        site = SiteResult(
            id=p["id"],
            name=p["name"],
            road_name=p["road_name"],
            road_classification=p["road_classification"],
            region=p["region"],
            latitude=p["latitude"],
            longitude=p["longitude"],
            area_acres=p["area_acres"],
            area_sqm=area_sqm,
            current_land_use=p["current_land_use"],
            description=p["description"],
            title_count=_seeded_int(p["id"] + "-titles", 1, 3),
            nearest_settlement=p.get("nearest_town_name"),
            estimated_land_cost=land_cost,
            viability=viability,
            card_scores=card_scores,
            planning_applications=apps,
            planning_probability=planning_prob,
            access_analysis=access,
            environmental=environmental,
            daily_vehicle_count=p.get("daily_vehicle_count"),
            hgv_percentage=p.get("hgv_percentage"),
            speed_limit_mph=p.get("speed_limit_mph"),
            road_frontage_m=p.get("road_frontage_m"),
            junction_distance_m=p.get("junction_distance_m"),
            has_layby=p.get("has_layby", False),
            existing_access=p.get("existing_access", False),
            shape_regularity=p.get("shape_regularity"),
            topography=p.get("topography"),
            flood_zone=p.get("flood_zone"),
            substation_distance_km=p.get("substation_distance_km"),
            power_lines_nearby=p.get("power_lines_nearby", False),
            ev_grid_capacity=p.get("ev_grid_capacity"),
            nearest_retail_km=p.get("nearest_retail_km"),
            nearest_fuel_station_km=p.get("nearest_fuel_station_km"),
            nearest_town_population=p.get("nearest_town_population"),
            nearest_town_name=p.get("nearest_town_name"),
            zoning=p.get("zoning"),
            green_belt=p.get("green_belt", False),
            aonb=p.get("aonb", False),
            sssi=p.get("sssi", False),
            conservation_area=p.get("conservation_area", False),
            planning_history_count=p.get("planning_history_count", 0),
            source_urls=_build_source_urls(p),
            revenue_estimate=revenue,
        )
        results.append(site)

    return results
