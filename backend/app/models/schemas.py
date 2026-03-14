from pydantic import BaseModel, Field
from typing import Optional


# ── Search Request ─────────────────────────────────────────────

class SiteSearchRequest(BaseModel):
    region: Optional[str] = Field(default=None, description="UK region filter e.g. 'South East'")
    road_types: list[str] = Field(default=[], description="Road classifications: A, B, motorway_junction")
    min_area_acres: Optional[float] = Field(default=None, ge=0, description="Minimum parcel area in acres")
    max_area_acres: Optional[float] = Field(default=None, ge=0, description="Maximum parcel area in acres")
    min_score: Optional[int] = Field(default=None, ge=0, le=100, description="Minimum viability score")
    min_price: Optional[int] = Field(default=None, ge=0, description="Minimum estimated land cost (£)")
    max_price: Optional[int] = Field(default=None, ge=0, description="Maximum estimated land cost (£)")
    sort_by: str = Field(default="score_desc", description="Sort: score_desc, score_asc, area_desc, traffic_desc, price_asc, price_desc")

    # Score group thresholds
    min_traffic_score: Optional[int] = Field(default=None, ge=0, le=25)
    min_visibility_score: Optional[int] = Field(default=None, ge=0, le=15)
    min_parcel_score: Optional[int] = Field(default=None, ge=0, le=20)
    min_grid_score: Optional[int] = Field(default=None, ge=0, le=15)
    min_commercial_score: Optional[int] = Field(default=None, ge=0, le=10)
    min_planning_score: Optional[int] = Field(default=None, ge=0, le=15)

    # Exclusions
    exclude_green_belt: bool = Field(default=False)
    exclude_aonb: bool = Field(default=False)
    exclude_sssi: bool = Field(default=False)
    exclude_flood_zone_3: bool = Field(default=False)
    exclude_conservation: bool = Field(default=False)

    # Pagination
    limit: int = Field(default=200, ge=1, le=2000, description="Max results to return (detailed)")
    offset: int = Field(default=0, ge=0, description="Results offset for pagination")

    # Map bounds (for re-search on pan/zoom)
    bounds_sw_lat: Optional[float] = Field(default=None)
    bounds_sw_lng: Optional[float] = Field(default=None)
    bounds_ne_lat: Optional[float] = Field(default=None)
    bounds_ne_lng: Optional[float] = Field(default=None)


# ── Scoring ────────────────────────────────────────────────────

class GroupScore(BaseModel):
    score: int = 0
    max_score: int = 0
    signals: list[str] = []


class RiskModifier(BaseModel):
    label: str
    deduction: int


class ViabilityScore(BaseModel):
    composite_score: int = 0
    tier: str = "Low"  # Excellent | Good | Fair | Low
    raw_score: int = 0
    total_risk_deductions: int = 0
    risk_modifiers: list[RiskModifier] = []

    # 6 scoring groups
    traffic: GroupScore = GroupScore()
    visibility: GroupScore = GroupScore()
    parcel_suitability: GroupScore = GroupScore()
    grid_infrastructure: GroupScore = GroupScore()
    commercial_precedent: GroupScore = GroupScore()
    planning_feasibility: GroupScore = GroupScore()


# ── Planning History (Section 4) ────────────────────────────────

class PlanningApplication(BaseModel):
    application_id: str
    application_type: str  # e.g. "Change of use", "Full planning", "Outline"
    decision: str  # Approved / Refused / Withdrawn
    decision_date: str  # ISO date string
    distance_from_site: float  # km
    previous_use: str
    proposed_use: str
    appeal_result: Optional[str] = None  # Allowed / Dismissed / None


# ── Planning Probability Score (Section 5) ─────────────────────

class PlanningProbabilityScore(BaseModel):
    overall: int = 0  # 0-100
    commercial_precedent: int = 0  # 0-25
    zoning_compatibility: int = 0  # 0-20
    highway_access: int = 0  # 0-20
    environmental_constraints: int = 0  # 0-15
    traffic_suitability: int = 0  # 0-10
    la_approval_history: int = 0  # 0-10
    signals: list[str] = []


# ── Access & Highways Analysis (Section 6) ─────────────────────

class AccessAnalysis(BaseModel):
    road_type: str = ""  # A-road, B-road, local road
    daily_traffic_volume: Optional[int] = None
    speed_limit: Optional[int] = None
    junction_distance: Optional[float] = None  # metres
    visibility_estimate: Optional[str] = None  # good, moderate, poor
    access_score: int = 0  # 0-100


# ── Environmental Constraints (Section 7) ──────────────────────

class EnvironmentalConstraints(BaseModel):
    flood_zone: Optional[str] = None
    green_belt: bool = False
    protected_habitat: bool = False
    ancient_woodland_proximity: bool = False
    conservation_area: bool = False
    aonb: bool = False
    sssi: bool = False
    constraint_count: int = 0
    risk_level: str = "Low"  # Low, Medium, High, Very High


# ── Property Card Summary Scores (Section 8) ───────────────────

class PropertyCardScores(BaseModel):
    planning_score: int = 0  # 0-100
    access_score: int = 0  # 0-100
    commercial_score: int = 0  # 0-100
    delivery_score: int = 0  # 0-100
    confidence_score: int = 0  # 0-100


# ── Revenue Estimate ───────────────────────────────────────────

class RevenueEstimate(BaseModel):
    convenience_store: Optional[int] = None
    ev_charging: Optional[int] = None
    parcel_lockers: Optional[int] = None
    food_kiosk: Optional[int] = None
    total_annual: Optional[int] = None


# ── Site Result ────────────────────────────────────────────────

class SiteResult(BaseModel):
    id: str
    name: str
    road_name: str
    road_classification: str  # A, B, motorway_junction
    region: str
    latitude: float
    longitude: float
    area_acres: float
    area_sqm: Optional[float] = None  # parcel_area in sq metres
    current_land_use: str
    description: str
    title_count: int = 1  # number of land titles covering parcel
    nearest_settlement: Optional[str] = None

    # Cost
    estimated_land_cost: Optional[int] = None  # £ total estimated purchase price

    # Scoring
    viability: ViabilityScore = ViabilityScore()

    # Property Card scores (Section 8)
    card_scores: PropertyCardScores = PropertyCardScores()

    # Planning history & probability
    planning_applications: list[PlanningApplication] = []
    planning_probability: PlanningProbabilityScore = PlanningProbabilityScore()

    # Access & highways analysis
    access_analysis: AccessAnalysis = AccessAnalysis()

    # Environmental constraints
    environmental: EnvironmentalConstraints = EnvironmentalConstraints()

    # Traffic details
    daily_vehicle_count: Optional[int] = None
    hgv_percentage: Optional[float] = None
    speed_limit_mph: Optional[int] = None

    # Visibility & access
    road_frontage_m: Optional[float] = None
    junction_distance_m: Optional[float] = None
    has_layby: bool = False
    existing_access: bool = False

    # Parcel details
    shape_regularity: Optional[str] = None  # regular, irregular, L-shaped
    topography: Optional[str] = None  # flat, gentle_slope, steep
    flood_zone: Optional[str] = None  # 1, 2, 3

    # Grid infrastructure
    substation_distance_km: Optional[float] = None
    power_lines_nearby: bool = False
    ev_grid_capacity: Optional[str] = None  # sufficient, limited, none

    # Commercial context
    nearest_retail_km: Optional[float] = None
    nearest_fuel_station_km: Optional[float] = None
    nearest_town_population: Optional[int] = None
    nearest_town_name: Optional[str] = None

    # Planning
    zoning: Optional[str] = None
    green_belt: bool = False
    aonb: bool = False
    sssi: bool = False
    conservation_area: bool = False
    planning_history_count: int = 0

    # Source URLs — real UK land platforms
    source_urls: dict[str, str] = {}

    # Revenue
    revenue_estimate: RevenueEstimate = RevenueEstimate()


# ── GeoJSON ────────────────────────────────────────────────────

class GeoJSONProperties(BaseModel):
    id: str
    name: str
    score: int
    tier: str
    road_name: str
    road_classification: str
    area_acres: float
    region: str
    estimated_land_cost: Optional[int] = None
    planning_probability: int = 0
    env_risk_level: str = "Low"


class GeoJSONGeometry(BaseModel):
    type: str = "Point"
    coordinates: list[float]  # [lng, lat]


class GeoJSONFeature(BaseModel):
    type: str = "Feature"
    geometry: GeoJSONGeometry
    properties: GeoJSONProperties


class GeoJSONFeatureCollection(BaseModel):
    type: str = "FeatureCollection"
    features: list[GeoJSONFeature] = []


# ── Search Response ────────────────────────────────────────────

class SiteSearchResponse(BaseModel):
    results: list[SiteResult]
    total: int
    geojson: GeoJSONFeatureCollection
