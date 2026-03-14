"""6-group viability scoring engine for roadside land parcels (0-100 points)."""

from app.models.schemas import GroupScore, RiskModifier, ViabilityScore
from app.data.scoring_benchmarks import (
    TRAFFIC_EXCELLENT, TRAFFIC_GOOD, TRAFFIC_FAIR, TRAFFIC_LOW,
    HGV_HIGH, HGV_MODERATE,
    FRONTAGE_IDEAL_M, JUNCTION_PROXIMITY_IDEAL_M, JUNCTION_PROXIMITY_MAX_M,
    AREA_IDEAL_MIN_ACRES, AREA_IDEAL_MAX_ACRES, AREA_MAX_ACRES,
    SUBSTATION_CLOSE_KM, SUBSTATION_MODERATE_KM, SUBSTATION_FAR_KM,
    TOWN_POPULATION_LARGE, TOWN_POPULATION_MEDIUM, TOWN_POPULATION_SMALL,
    RETAIL_PROXIMITY_CLOSE_KM, RETAIL_PROXIMITY_FAR_KM,
    PLANNING_HISTORY_POSITIVE,
    RISK_DEDUCTIONS,
    TIER_EXCELLENT, TIER_GOOD, TIER_FAIR,
)


def _score_traffic(parcel: dict) -> GroupScore:
    """Traffic volume & composition (0-25 pts)."""
    score = 0
    signals = []
    daily = parcel.get("daily_vehicle_count") or 0
    hgv = parcel.get("hgv_percentage") or 0
    speed = parcel.get("speed_limit_mph") or 60
    road_class = parcel.get("road_classification", "")

    # Daily volume (0-15) — continuous scale for better differentiation
    if daily >= 100000:
        score += 15
        signals.append(f"{daily:,} vehicles/day — exceptional")
    elif daily >= 50000:
        # Linear interpolation: 50k→12, 100k→15
        score += 12 + round(3 * (daily - 50000) / 50000)
        signals.append(f"{daily:,} vehicles/day — excellent")
    elif daily >= TRAFFIC_EXCELLENT:
        # 20k→9, 50k→12
        score += 9 + round(3 * (daily - 20000) / 30000)
        signals.append(f"{daily:,} vehicles/day — very good")
    elif daily >= TRAFFIC_GOOD:
        # 12k→7, 20k→9
        score += 7 + round(2 * (daily - 12000) / 8000)
        signals.append(f"{daily:,} vehicles/day — good")
    elif daily >= TRAFFIC_FAIR:
        # 6k→4, 12k→7
        score += 4 + round(3 * (daily - 6000) / 6000)
        signals.append(f"{daily:,} vehicles/day — fair")
    elif daily >= TRAFFIC_LOW:
        score += 2
        signals.append(f"{daily:,} vehicles/day — low")
    else:
        signals.append(f"{daily:,} vehicles/day — very low")

    # Road classification (0-5)
    if road_class == "motorway_junction":
        score += 5
        signals.append("Motorway junction — premium access")
    elif road_class == "A":
        score += 4
        signals.append("A-road classification")
    elif road_class == "B":
        score += 2
        signals.append("B-road classification")

    # HGV mix (0-3)
    if hgv >= HGV_HIGH:
        score += 3
        signals.append(f"{hgv}% HGV — strong logistics demand")
    elif hgv >= HGV_MODERATE:
        score += 2
        signals.append(f"{hgv}% HGV — moderate logistics")

    # Speed limit bonus (0-2) — slower = easier to stop
    if speed <= 40:
        score += 2
        signals.append(f"{speed}mph limit — easy pull-in")
    elif speed <= 50:
        score += 1
        signals.append(f"{speed}mph limit — moderate pull-in")

    return GroupScore(score=min(score, 25), max_score=25, signals=signals)


def _score_visibility(parcel: dict) -> GroupScore:
    """Visibility & access (0-15 pts)."""
    score = 0
    signals = []
    frontage = parcel.get("road_frontage_m") or 0
    junction = parcel.get("junction_distance_m") or 9999
    has_layby = parcel.get("has_layby", False)
    has_access = parcel.get("existing_access", False)

    # Road frontage (0-5)
    if frontage >= FRONTAGE_IDEAL_M:
        score += 5
        signals.append(f"{frontage}m frontage — excellent visibility")
    elif frontage >= 50:
        score += 3
        signals.append(f"{frontage}m frontage — good")
    elif frontage >= 30:
        score += 1
        signals.append(f"{frontage}m frontage — limited")
    else:
        signals.append("Minimal road frontage")

    # Junction proximity (0-4)
    if junction <= JUNCTION_PROXIMITY_IDEAL_M:
        score += 4
        signals.append(f"{junction}m from junction — prime")
    elif junction <= 500:
        score += 2
        signals.append(f"{junction}m from junction — accessible")
    elif junction <= JUNCTION_PROXIMITY_MAX_M:
        score += 1
        signals.append(f"{junction}m from junction — distant")

    # Layby potential (0-3)
    if has_layby:
        score += 3
        signals.append("Existing layby — ready for pull-in")
    elif junction <= 300:
        score += 1
        signals.append("No layby but junction nearby")

    # Existing access (0-3)
    if has_access:
        score += 3
        signals.append("Existing vehicular access point")
    else:
        signals.append("No existing access — new entrance needed")

    return GroupScore(score=min(score, 15), max_score=15, signals=signals)


def _score_parcel(parcel: dict) -> GroupScore:
    """Parcel suitability (0-20 pts)."""
    score = 0
    signals = []
    area = parcel.get("area_acres") or 0
    shape = parcel.get("shape_regularity", "irregular")
    topo = parcel.get("topography", "flat")
    land_use = parcel.get("current_land_use", "")

    # Area (0-8)
    if AREA_IDEAL_MIN_ACRES <= area <= AREA_IDEAL_MAX_ACRES:
        score += 8
        signals.append(f"{area} acres — ideal size")
    elif area < AREA_IDEAL_MIN_ACRES:
        score += 3
        signals.append(f"{area} acres — small, limited modules")
    elif area <= AREA_MAX_ACRES:
        score += 6
        signals.append(f"{area} acres — large, good capacity")
    else:
        score += 4
        signals.append(f"{area} acres — oversized for modular hub")

    # Shape regularity (0-4)
    if shape == "regular":
        score += 4
        signals.append("Regular shape — efficient layout")
    elif shape == "L-shaped":
        score += 2
        signals.append("L-shaped — workable layout")
    else:
        score += 1
        signals.append("Irregular shape — layout challenges")

    # Topography (0-4)
    if topo == "flat":
        score += 4
        signals.append("Flat terrain — minimal groundworks")
    elif topo == "gentle_slope":
        score += 2
        signals.append("Gentle slope — moderate groundworks")
    else:
        score += 0
        signals.append("Steep terrain — significant groundworks")

    # Current land use (0-4)
    if land_use in ("brownfield", "vacant", "scrubland"):
        score += 4
        signals.append(f"{land_use.replace('_', ' ').title()} — easier change of use")
    elif land_use in ("paddock", "garden_land"):
        score += 3
        signals.append(f"{land_use.replace('_', ' ').title()} — moderate conversion")
    elif land_use == "agricultural":
        score += 2
        signals.append("Agricultural — requires planning change")
    else:
        score += 1
        signals.append(f"{land_use.replace('_', ' ').title()} — complex conversion")

    return GroupScore(score=min(score, 20), max_score=20, signals=signals)


def _score_grid(parcel: dict) -> GroupScore:
    """Grid infrastructure (0-15 pts)."""
    score = 0
    signals = []
    sub_dist = parcel.get("substation_distance_km") or 99
    power = parcel.get("power_lines_nearby", False)
    ev_cap = parcel.get("ev_grid_capacity", "none")

    # Substation distance (0-6)
    if sub_dist <= SUBSTATION_CLOSE_KM:
        score += 6
        signals.append(f"{sub_dist}km to substation — excellent")
    elif sub_dist <= SUBSTATION_MODERATE_KM:
        score += 4
        signals.append(f"{sub_dist}km to substation — good")
    elif sub_dist <= SUBSTATION_FAR_KM:
        score += 2
        signals.append(f"{sub_dist}km to substation — moderate")
    else:
        signals.append(f"{sub_dist}km to substation — poor")

    # Power lines (0-3)
    if power:
        score += 3
        signals.append("Power lines nearby — connection feasible")
    else:
        signals.append("No nearby power lines")

    # EV charging viability (0-6)
    if ev_cap == "sufficient":
        score += 6
        signals.append("Grid capacity sufficient for EV chargers")
    elif ev_cap == "limited":
        score += 3
        signals.append("Limited grid capacity — upgrade may be needed")
    else:
        signals.append("No EV grid capacity — major upgrade required")

    return GroupScore(score=min(score, 15), max_score=15, signals=signals)


def _score_commercial(parcel: dict) -> GroupScore:
    """Commercial precedent (0-10 pts)."""
    score = 0
    signals = []
    retail_km = parcel.get("nearest_retail_km") or 99
    fuel_km = parcel.get("nearest_fuel_station_km") or 99
    pop = parcel.get("nearest_town_population") or 0
    town = parcel.get("nearest_town_name", "")

    # Nearby retail density (0-3) — want moderate, not too close (competition), not too far
    if RETAIL_PROXIMITY_CLOSE_KM <= retail_km <= RETAIL_PROXIMITY_FAR_KM:
        score += 3
        signals.append(f"Retail {retail_km}km away — gap in market")
    elif retail_km < RETAIL_PROXIMITY_CLOSE_KM:
        score += 1
        signals.append(f"Retail {retail_km}km away — competition nearby")
    else:
        score += 2
        signals.append(f"Retail {retail_km}km away — underserved area")

    # Fuel station proximity (0-3)
    if fuel_km > 5.0:
        score += 3
        signals.append(f"Nearest fuel {fuel_km}km — service gap")
    elif fuel_km > 2.0:
        score += 2
        signals.append(f"Nearest fuel {fuel_km}km — moderate gap")
    else:
        score += 1
        signals.append(f"Nearest fuel {fuel_km}km — competition")

    # Town population (0-4)
    if pop >= TOWN_POPULATION_LARGE:
        score += 4
        signals.append(f"{town} ({pop:,} pop) — strong catchment")
    elif pop >= TOWN_POPULATION_MEDIUM:
        score += 3
        signals.append(f"{town} ({pop:,} pop) — good catchment")
    elif pop >= TOWN_POPULATION_SMALL:
        score += 2
        signals.append(f"{town} ({pop:,} pop) — moderate catchment")
    else:
        score += 1
        signals.append(f"{town} ({pop:,} pop) — small catchment")

    return GroupScore(score=min(score, 10), max_score=10, signals=signals)


def _score_planning(parcel: dict) -> GroupScore:
    """Planning feasibility (0-15 pts)."""
    score = 0
    signals = []
    zoning = parcel.get("zoning", "")
    history = parcel.get("planning_history_count", 0)
    green_belt = parcel.get("green_belt", False)
    aonb = parcel.get("aonb", False)
    sssi = parcel.get("sssi", False)
    conservation = parcel.get("conservation_area", False)
    flood = parcel.get("flood_zone", "1")

    # Zoning (0-6)
    if zoning in ("commercial", "industrial", "mixed"):
        score += 6
        signals.append(f"{zoning.title()} zoning — favourable")
    elif zoning == "agricultural":
        score += 3
        signals.append("Agricultural zoning — change of use required")
    else:
        score += 1
        signals.append(f"{zoning.title()} zoning — challenging")

    # Planning history (0-4)
    if history >= PLANNING_HISTORY_POSITIVE:
        score += 4
        signals.append(f"{history} prior applications — active planning area")
    elif history >= 1:
        score += 2
        signals.append(f"{history} prior application(s)")
    else:
        signals.append("No planning history — unknown appetite")

    # Constraints (0-5 base, with risk modifiers applied separately)
    constraints = []
    if green_belt:
        constraints.append("Green Belt")
    if aonb:
        constraints.append("AONB")
    if sssi:
        constraints.append("SSSI")
    if conservation:
        constraints.append("Conservation Area")
    if flood == "3":
        constraints.append("Flood Zone 3")

    if not constraints:
        score += 5
        signals.append("No planning constraints — clear path")
    elif len(constraints) == 1:
        score += 2
        signals.append(f"Constraint: {constraints[0]}")
    else:
        score += 0
        signals.append(f"Multiple constraints: {', '.join(constraints)}")

    return GroupScore(score=min(score, 15), max_score=15, signals=signals)


def _calculate_risk_modifiers(parcel: dict) -> list[RiskModifier]:
    """Calculate risk modifier deductions."""
    modifiers = []

    if parcel.get("flood_zone") == "3":
        modifiers.append(RiskModifier(label="Flood Zone 3", deduction=RISK_DEDUCTIONS["flood_zone_3"]))
    if parcel.get("green_belt"):
        modifiers.append(RiskModifier(label="Green Belt", deduction=RISK_DEDUCTIONS["green_belt"]))
    if parcel.get("aonb"):
        modifiers.append(RiskModifier(label="AONB", deduction=RISK_DEDUCTIONS["aonb"]))
    if parcel.get("sssi"):
        modifiers.append(RiskModifier(label="SSSI", deduction=RISK_DEDUCTIONS["sssi"]))
    if parcel.get("conservation_area"):
        modifiers.append(RiskModifier(label="Conservation Area", deduction=RISK_DEDUCTIONS["conservation_area"]))
    if not parcel.get("existing_access") and (parcel.get("road_frontage_m") or 0) < 30:
        modifiers.append(RiskModifier(label="No frontage/access", deduction=RISK_DEDUCTIONS["no_frontage"]))
    if parcel.get("topography") == "steep":
        modifiers.append(RiskModifier(label="Steep terrain", deduction=RISK_DEDUCTIONS["steep_terrain"]))

    return modifiers


def _get_tier(score: int) -> str:
    if score >= TIER_EXCELLENT:
        return "Excellent"
    if score >= TIER_GOOD:
        return "Good"
    if score >= TIER_FAIR:
        return "Fair"
    return "Low"


def score_site(parcel: dict) -> ViabilityScore:
    """Main entry point: score a parcel dict and return ViabilityScore."""
    traffic = _score_traffic(parcel)
    visibility = _score_visibility(parcel)
    parcel_suit = _score_parcel(parcel)
    grid = _score_grid(parcel)
    commercial = _score_commercial(parcel)
    planning = _score_planning(parcel)

    raw = traffic.score + visibility.score + parcel_suit.score + grid.score + commercial.score + planning.score
    risk_mods = _calculate_risk_modifiers(parcel)
    total_deductions = sum(abs(m.deduction) for m in risk_mods)
    composite = max(0, raw - total_deductions)

    return ViabilityScore(
        composite_score=composite,
        tier=_get_tier(composite),
        raw_score=raw,
        total_risk_deductions=total_deductions,
        risk_modifiers=risk_mods,
        traffic=traffic,
        visibility=visibility,
        parcel_suitability=parcel_suit,
        grid_infrastructure=grid,
        commercial_precedent=commercial,
        planning_feasibility=planning,
    )
