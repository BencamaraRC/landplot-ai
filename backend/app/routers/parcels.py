"""Individual parcel endpoints."""

from fastapi import APIRouter, HTTPException
from app.models.schemas import SiteResult, GeoJSONFeatureCollection, GeoJSONFeature, GeoJSONGeometry, GeoJSONProperties
from app.services.data_loader import load_all_sites

router = APIRouter(prefix="/api/parcels", tags=["parcels"])

_ALL_SITES: list[SiteResult] | None = None


def _get_sites() -> list[SiteResult]:
    global _ALL_SITES
    if _ALL_SITES is None:
        _ALL_SITES = load_all_sites()
    return _ALL_SITES


@router.get("/geojson", response_model=GeoJSONFeatureCollection)
async def get_geojson():
    sites = _get_sites()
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


@router.get("/{parcel_id}", response_model=SiteResult)
async def get_parcel(parcel_id: str):
    for site in _get_sites():
        if site.id == parcel_id:
            return site
    raise HTTPException(status_code=404, detail="Parcel not found")
