"""Stage 3: Flood zone enrichment from Planning Data API."""

import json
import logging

from app.db.database import get_db
from app.config import settings
from app.pipeline.utils.http_client import get_api_client, fetch_with_retry
from app.pipeline.utils.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

PLANNING_DATA_BASE = "https://www.planning.data.gov.uk/entity.json"


async def run(run_id: str) -> dict:
    """Enrich parcels with flood zone data."""
    db = get_db()
    limiter = RateLimiter(settings.planning_api_rate_per_sec)

    parcels = db.execute(
        """SELECT id, latitude, longitude FROM discovered_parcels
           WHERE flood_zone IS NULL
           AND enrichment_status IN ('pending', 'partial')
           LIMIT ?""",
        (settings.enrichment_batch_size,)
    ).fetchall()

    if not parcels:
        logger.info("No parcels need flood risk enrichment")
        return {"enriched": 0}

    enriched = 0

    async with get_api_client() as client:
        for parcel in parcels:
            await limiter.acquire()

            resp = await fetch_with_retry(
                client,
                PLANNING_DATA_BASE,
                params={
                    "dataset": "flood-risk-zone",
                    "longitude": str(parcel["longitude"]),
                    "latitude": str(parcel["latitude"]),
                    "limit": "5",
                },
            )

            flood_zone = "1"  # Default: minimal risk

            if resp:
                try:
                    data = resp.json()
                    entities = data.get("entities", [])

                    # Store raw response
                    db.execute(
                        """INSERT INTO enrichment_results
                           (parcel_id, source, raw_response, extracted, status)
                           VALUES (?, 'flood_api', ?, ?, 'success')""",
                        (parcel["id"], resp.text[:2000], json.dumps({"count": len(entities)})),
                    )

                    if entities:
                        for entity in entities:
                            name = (entity.get("name", "") or "").lower()
                            if "flood zone 3" in name or "zone 3" in name:
                                flood_zone = "3"
                                break
                            elif "flood zone 2" in name or "zone 2" in name:
                                flood_zone = "2"

                except Exception as e:
                    logger.debug(f"Error parsing flood data for {parcel['id']}: {e}")

            db.execute(
                """UPDATE discovered_parcels
                   SET flood_zone = ?, updated_at = datetime('now')
                   WHERE id = ?""",
                (flood_zone, parcel["id"]),
            )
            enriched += 1

    db.commit()
    logger.info(f"Enriched {enriched} parcels with flood zone data")
    return {"enriched": enriched}
