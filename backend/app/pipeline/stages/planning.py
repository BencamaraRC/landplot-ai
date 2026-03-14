"""Stage 5: Planning history enrichment from Planning Data API."""

import json
import logging

from app.db.database import get_db
from app.config import settings
from app.pipeline.utils.http_client import get_api_client, fetch_with_retry
from app.pipeline.utils.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

PLANNING_DATA_BASE = "https://www.planning.data.gov.uk/entity.json"


async def run(run_id: str) -> dict:
    """Enrich parcels with planning application counts."""
    db = get_db()
    limiter = RateLimiter(settings.planning_api_rate_per_sec)

    parcels = db.execute(
        """SELECT id, latitude, longitude FROM discovered_parcels
           WHERE planning_history_count = 0
           AND enrichment_status IN ('pending', 'partial')
           LIMIT ?""",
        (settings.enrichment_batch_size,)
    ).fetchall()

    if not parcels:
        logger.info("No parcels need planning history enrichment")
        return {"enriched": 0}

    enriched = 0

    async with get_api_client() as client:
        for parcel in parcels:
            await limiter.acquire()

            resp = await fetch_with_retry(
                client,
                PLANNING_DATA_BASE,
                params={
                    "dataset": "planning-application",
                    "longitude": str(parcel["longitude"]),
                    "latitude": str(parcel["latitude"]),
                    "limit": "20",
                },
            )

            count = 0
            if resp:
                try:
                    data = resp.json()
                    count = data.get("count", 0)

                    db.execute(
                        """INSERT INTO enrichment_results
                           (parcel_id, source, raw_response, extracted, status)
                           VALUES (?, 'planning_data', ?, ?, 'success')""",
                        (parcel["id"], resp.text[:2000], json.dumps({"count": count})),
                    )
                except Exception as e:
                    logger.debug(f"Error parsing planning data for {parcel['id']}: {e}")

            db.execute(
                """UPDATE discovered_parcels
                   SET planning_history_count = ?,
                       updated_at = datetime('now')
                   WHERE id = ?""",
                (count, parcel["id"]),
            )
            enriched += 1

    db.commit()
    logger.info(f"Enriched {enriched} parcels with planning history")
    return {"enriched": enriched}
