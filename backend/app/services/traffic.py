"""Stub: Traffic data service. Future: DfT traffic count API integration."""


async def get_traffic_data(lat: float, lng: float, road_name: str) -> dict:
    """Fetch real traffic counts from DfT API. Currently returns empty dict (mock data used)."""
    return {}
