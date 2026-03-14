// ── Scoring ───────────────────────────────────────────────────

export interface GroupScore {
  score: number;
  max_score: number;
  signals: string[];
}

export interface RiskModifier {
  label: string;
  deduction: number;
}

export interface ViabilityScore {
  composite_score: number;
  tier: string; // Excellent | Good | Fair | Low
  raw_score: number;
  total_risk_deductions: number;
  risk_modifiers: RiskModifier[];

  // 6 scoring groups
  traffic: GroupScore;
  visibility: GroupScore;
  parcel_suitability: GroupScore;
  grid_infrastructure: GroupScore;
  commercial_precedent: GroupScore;
  planning_feasibility: GroupScore;
}

// ── Planning History ──────────────────────────────────────────

export interface PlanningApplication {
  application_id: string;
  application_type: string;
  decision: string; // Approved / Refused / Withdrawn
  decision_date: string;
  distance_from_site: number;
  previous_use: string;
  proposed_use: string;
  appeal_result: string | null;
}

// ── Planning Probability Score ───────────────────────────────

export interface PlanningProbabilityScore {
  overall: number; // 0-100
  commercial_precedent: number;
  zoning_compatibility: number;
  highway_access: number;
  environmental_constraints: number;
  traffic_suitability: number;
  la_approval_history: number;
  signals: string[];
}

// ── Access & Highways Analysis ───────────────────────────────

export interface AccessAnalysis {
  road_type: string;
  daily_traffic_volume: number | null;
  speed_limit: number | null;
  junction_distance: number | null;
  visibility_estimate: string | null; // good, moderate, poor
  access_score: number;
}

// ── Environmental Constraints ────────────────────────────────

export interface EnvironmentalConstraints {
  flood_zone: string | null;
  green_belt: boolean;
  protected_habitat: boolean;
  ancient_woodland_proximity: boolean;
  conservation_area: boolean;
  aonb: boolean;
  sssi: boolean;
  constraint_count: number;
  risk_level: string; // Low, Medium, High, Very High
}

// ── Property Card Summary Scores ─────────────────────────────

export interface PropertyCardScores {
  planning_score: number;
  access_score: number;
  commercial_score: number;
  delivery_score: number;
  confidence_score: number;
}

// ── Revenue ───────────────────────────────────────────────────

export interface RevenueEstimate {
  convenience_store: number | null;
  ev_charging: number | null;
  parcel_lockers: number | null;
  food_kiosk: number | null;
  total_annual: number | null;
}

// ── Site Result ───────────────────────────────────────────────

export interface SiteResult {
  id: string;
  name: string;
  road_name: string;
  road_classification: string;
  region: string;
  latitude: number;
  longitude: number;
  area_acres: number;
  area_sqm: number | null;
  current_land_use: string;
  description: string;
  title_count: number;
  nearest_settlement: string | null;

  estimated_land_cost: number | null;

  viability: ViabilityScore;

  // Property Card scores
  card_scores: PropertyCardScores;

  // Planning
  planning_applications: PlanningApplication[];
  planning_probability: PlanningProbabilityScore;

  // Access
  access_analysis: AccessAnalysis;

  // Environmental
  environmental: EnvironmentalConstraints;

  daily_vehicle_count: number | null;
  hgv_percentage: number | null;
  speed_limit_mph: number | null;

  road_frontage_m: number | null;
  junction_distance_m: number | null;
  has_layby: boolean;
  existing_access: boolean;

  shape_regularity: string | null;
  topography: string | null;
  flood_zone: string | null;

  substation_distance_km: number | null;
  power_lines_nearby: boolean;
  ev_grid_capacity: string | null;

  nearest_retail_km: number | null;
  nearest_fuel_station_km: number | null;
  nearest_town_population: number | null;
  nearest_town_name: string | null;

  zoning: string | null;
  green_belt: boolean;
  aonb: boolean;
  sssi: boolean;
  conservation_area: boolean;
  planning_history_count: number;

  source_urls: Record<string, string>;
  revenue_estimate: RevenueEstimate;
}

// ── GeoJSON ───────────────────────────────────────────────────

export interface GeoJSONProperties {
  id: string;
  name: string;
  score: number;
  tier: string;
  road_name: string;
  road_classification: string;
  area_acres: number;
  region: string;
  estimated_land_cost: number | null;
  planning_probability: number;
  env_risk_level: string;
}

export interface GeoJSONFeature {
  type: 'Feature';
  geometry: {
    type: 'Point';
    coordinates: [number, number]; // [lng, lat]
  };
  properties: GeoJSONProperties;
}

export interface GeoJSONFeatureCollection {
  type: 'FeatureCollection';
  features: GeoJSONFeature[];
}

// ── Search Request ────────────────────────────────────────────

export interface SiteSearchRequest {
  region: string | null;
  road_types: string[];
  min_area_acres: number | null;
  max_area_acres: number | null;
  min_score: number | null;
  min_price: number | null;
  max_price: number | null;
  sort_by: string;

  min_traffic_score: number | null;
  min_visibility_score: number | null;
  min_parcel_score: number | null;
  min_grid_score: number | null;
  min_commercial_score: number | null;
  min_planning_score: number | null;

  exclude_green_belt: boolean;
  exclude_aonb: boolean;
  exclude_sssi: boolean;
  exclude_flood_zone_3: boolean;
  exclude_conservation: boolean;

  limit?: number;
  offset?: number;

  bounds_sw_lat: number | null;
  bounds_sw_lng: number | null;
  bounds_ne_lat: number | null;
  bounds_ne_lng: number | null;
}

// ── Search Response ───────────────────────────────────────────

export interface SiteSearchResponse {
  results: SiteResult[];
  total: number;
  geojson: GeoJSONFeatureCollection;
}
