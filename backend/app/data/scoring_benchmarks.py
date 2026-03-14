"""Scoring benchmarks and reference values for the viability scoring engine."""

# ── Traffic benchmarks ─────────────────────────────────────────
# Daily vehicle count thresholds
TRAFFIC_EXCELLENT = 20000  # 20k+ vehicles/day
TRAFFIC_GOOD = 12000
TRAFFIC_FAIR = 6000
TRAFFIC_LOW = 3000

# HGV mix bonus thresholds (% of total traffic)
HGV_HIGH = 15  # Good for truck stops / parcel lockers
HGV_MODERATE = 8

# ── Visibility & Access benchmarks ─────────────────────────────
FRONTAGE_IDEAL_M = 80  # metres of road frontage
JUNCTION_PROXIMITY_IDEAL_M = 200  # within 200m of junction
JUNCTION_PROXIMITY_MAX_M = 1000

# ── Parcel Suitability benchmarks ──────────────────────────────
AREA_IDEAL_MIN_ACRES = 0.5
AREA_IDEAL_MAX_ACRES = 2.0
AREA_MAX_ACRES = 5.0

# ── Grid Infrastructure benchmarks ─────────────────────────────
SUBSTATION_CLOSE_KM = 1.0
SUBSTATION_MODERATE_KM = 3.0
SUBSTATION_FAR_KM = 5.0

# ── Commercial Precedent benchmarks ────────────────────────────
TOWN_POPULATION_LARGE = 20000
TOWN_POPULATION_MEDIUM = 8000
TOWN_POPULATION_SMALL = 3000

RETAIL_PROXIMITY_CLOSE_KM = 2.0
RETAIL_PROXIMITY_FAR_KM = 8.0

# ── Planning Feasibility benchmarks ────────────────────────────
PLANNING_HISTORY_POSITIVE = 3  # 3+ approved applications nearby

# ── Risk modifier deductions ───────────────────────────────────
RISK_DEDUCTIONS = {
    "flood_zone_3": -8,
    "green_belt": -6,
    "aonb": -5,
    "sssi": -10,
    "conservation_area": -4,
    "no_frontage": -5,
    "steep_terrain": -3,
}

# ── Tier thresholds ────────────────────────────────────────────
TIER_EXCELLENT = 80
TIER_GOOD = 60
TIER_FAIR = 40

# ── Revenue estimate baselines (annual £) ──────────────────────
REVENUE_CONVENIENCE_STORE = 180000  # Base for good-traffic site
REVENUE_EV_CHARGING = 45000  # 4 chargers
REVENUE_PARCEL_LOCKERS = 25000
REVENUE_FOOD_KIOSK = 65000
