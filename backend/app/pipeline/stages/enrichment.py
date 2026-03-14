"""Stage 6: Final assembly — apply defaults, compute derived fields, mark complete."""

import logging

from app.db.database import get_db
from app.pipeline.utils.geo import find_nearest_town

logger = logging.getLogger(__name__)


async def run(run_id: str) -> dict:
    """Finalize enrichment: apply defaults and mark parcels complete."""
    db = get_db()

    parcels = db.execute(
        """SELECT * FROM discovered_parcels
           WHERE enrichment_status != 'complete'"""
    ).fetchall()

    if not parcels:
        logger.info("No parcels need final assembly")
        return {"enriched": 0}

    enriched = 0

    for parcel in parcels:
        updates = {}

        # Apply defaults for NULL fields
        if not parcel["shape_regularity"]:
            updates["shape_regularity"] = "regular"
        if not parcel["topography"]:
            updates["topography"] = "flat"
        if not parcel["current_land_use"]:
            updates["current_land_use"] = "agricultural"
        if not parcel["ev_grid_capacity"]:
            updates["ev_grid_capacity"] = "limited"
        if parcel["substation_distance_km"] is None:
            updates["substation_distance_km"] = 3.0
        if not parcel["zoning"]:
            updates["zoning"] = "agricultural"
        if parcel["area_acres"] is None:
            updates["area_acres"] = 1.0
        if not parcel["flood_zone"]:
            updates["flood_zone"] = "1"

        # Compute nearest town if not set
        if not parcel["nearest_town_name"]:
            town = find_nearest_town(parcel["latitude"], parcel["longitude"])
            if town:
                updates["nearest_town_name"] = town["name"]
                updates["nearest_town_population"] = town["population"]
                # Estimate retail/fuel distance from town distance
                updates["nearest_retail_km"] = min(town["distance_km"] + 1.0, 15.0)
                updates["nearest_fuel_station_km"] = min(town["distance_km"] + 0.5, 10.0)

        # Mark complete
        updates["enrichment_status"] = "complete"

        if updates:
            set_clauses = ", ".join(f"{k} = ?" for k in updates)
            values = list(updates.values()) + [parcel["id"]]
            db.execute(
                f"UPDATE discovered_parcels SET {set_clauses}, updated_at = datetime('now') WHERE id = ?",
                values,
            )
            enriched += 1

    db.commit()
    logger.info(f"Finalized {enriched} parcels")
    return {"enriched": enriched}
