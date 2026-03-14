"""Site search API — POST /api/sites/search"""

from fastapi import APIRouter
from app.models.schemas import (
    SiteSearchRequest, SiteSearchResponse, SiteResult,
    GeoJSONFeatureCollection, GeoJSONFeature, GeoJSONGeometry, GeoJSONProperties,
)
from app.services.data_loader import load_all_sites

router = APIRouter(prefix="/api/sites", tags=["sites"])

# Cache scored sites at module load (mock data is static)
_ALL_SITES: list[SiteResult] | None = None


def _get_sites() -> list[SiteResult]:
    global _ALL_SITES
    if _ALL_SITES is None:
        _ALL_SITES = load_all_sites()
    return _ALL_SITES


def _to_geojson(sites: list[SiteResult]) -> GeoJSONFeatureCollection:
    features = []
    for s in sites:
        features.append(GeoJSONFeature(
            geometry=GeoJSONGeometry(coordinates=[s.longitude, s.latitude]),
            properties=GeoJSONProperties(
                id=s.id,
                name=s.name,
                score=s.viability.composite_score,
                tier=s.viability.tier,
                road_name=s.road_name,
                road_classification=s.road_classification,
                area_acres=s.area_acres,
                region=s.region,
                estimated_land_cost=s.estimated_land_cost,
                planning_probability=s.planning_probability.overall,
                env_risk_level=s.environmental.risk_level,
            ),
        ))
    return GeoJSONFeatureCollection(features=features)


@router.post("/search", response_model=SiteSearchResponse)
async def search_sites(req: SiteSearchRequest = SiteSearchRequest()):
    sites = _get_sites()
    filtered = list(sites)

    # Region filter
    if req.region:
        filtered = [s for s in filtered if s.region == req.region]

    # Road type filter
    if req.road_types:
        filtered = [s for s in filtered if s.road_classification in req.road_types]

    # Area filter
    if req.min_area_acres is not None:
        filtered = [s for s in filtered if s.area_acres >= req.min_area_acres]
    if req.max_area_acres is not None:
        filtered = [s for s in filtered if s.area_acres <= req.max_area_acres]

    # Price filter
    if req.min_price is not None:
        filtered = [s for s in filtered if s.estimated_land_cost is not None and s.estimated_land_cost >= req.min_price]
    if req.max_price is not None:
        filtered = [s for s in filtered if s.estimated_land_cost is not None and s.estimated_land_cost <= req.max_price]

    # Score threshold
    if req.min_score is not None:
        filtered = [s for s in filtered if s.viability.composite_score >= req.min_score]

    # Group score thresholds
    if req.min_traffic_score is not None:
        filtered = [s for s in filtered if s.viability.traffic.score >= req.min_traffic_score]
    if req.min_visibility_score is not None:
        filtered = [s for s in filtered if s.viability.visibility.score >= req.min_visibility_score]
    if req.min_parcel_score is not None:
        filtered = [s for s in filtered if s.viability.parcel_suitability.score >= req.min_parcel_score]
    if req.min_grid_score is not None:
        filtered = [s for s in filtered if s.viability.grid_infrastructure.score >= req.min_grid_score]
    if req.min_commercial_score is not None:
        filtered = [s for s in filtered if s.viability.commercial_precedent.score >= req.min_commercial_score]
    if req.min_planning_score is not None:
        filtered = [s for s in filtered if s.viability.planning_feasibility.score >= req.min_planning_score]

    # Exclusions
    if req.exclude_green_belt:
        filtered = [s for s in filtered if not s.green_belt]
    if req.exclude_aonb:
        filtered = [s for s in filtered if not s.aonb]
    if req.exclude_sssi:
        filtered = [s for s in filtered if not s.sssi]
    if req.exclude_flood_zone_3:
        filtered = [s for s in filtered if s.flood_zone != "3"]
    if req.exclude_conservation:
        filtered = [s for s in filtered if not s.conservation_area]

    # Map bounds
    if all(v is not None for v in [req.bounds_sw_lat, req.bounds_sw_lng, req.bounds_ne_lat, req.bounds_ne_lng]):
        filtered = [
            s for s in filtered
            if req.bounds_sw_lat <= s.latitude <= req.bounds_ne_lat
            and req.bounds_sw_lng <= s.longitude <= req.bounds_ne_lng
        ]

    # Sort
    if req.sort_by == "score_desc":
        filtered.sort(key=lambda s: s.viability.composite_score, reverse=True)
    elif req.sort_by == "score_asc":
        filtered.sort(key=lambda s: s.viability.composite_score)
    elif req.sort_by == "area_desc":
        filtered.sort(key=lambda s: s.area_acres, reverse=True)
    elif req.sort_by == "traffic_desc":
        filtered.sort(key=lambda s: s.daily_vehicle_count or 0, reverse=True)
    elif req.sort_by == "price_asc":
        filtered.sort(key=lambda s: s.estimated_land_cost or 0)
    elif req.sort_by == "price_desc":
        filtered.sort(key=lambda s: s.estimated_land_cost or 0, reverse=True)

    geojson = _to_geojson(filtered)

    # Paginate detailed results (GeoJSON still includes all for map markers)
    paginated = filtered[req.offset : req.offset + req.limit]

    return SiteSearchResponse(
        results=paginated,
        total=len(filtered),
        geojson=geojson,
    )
