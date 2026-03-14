"""Stage 4: Environmental constraints — green belt, AONB, SSSI, conservation area."""

import asyncio
import json
import logging

from app.db.database import get_db
from app.config import settings
from app.pipeline.utils.http_client import get_api_client, fetch_with_retry
from app.pipeline.utils.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

PLANNING_DATA_BASE = "https://www.planning.data.gov.uk/entity.json"

DATASETS = [
    ("green-belt", "green_belt"),
    ("area-of-outstanding-natural-beauty", "aonb"),
    ("site-of-special-scientific-interest", "sssi"),
    ("conservation-area", "conservation_area"),
]


async def _check_constraint(
    client, limiter: RateLimiter, dataset: str, lat: float, lng: float
) -> bool:
    """Check if a point intersects a given constraint dataset."""
    await limiter.acquire()

    resp = await fetch_with_retry(
        client,
        PLANNING_DATA_BASE,
        params={
            "dataset": dataset,
            "longitude": str(lng),
            "latitude": str(lat),
            "limit": "1",
        },
    )

    if resp:
        try:
            data = resp.json()
            return data.get("count", 0) > 0
        except Exception:
            pass

    return False


async def run(run_id: str) -> dict:
    """Enrich parcels with environmental constraint data."""
    db = get_db()
    limiter = RateLimiter(settings.planning_api_rate_per_sec)

    # Find parcels that haven't been checked yet (all env fields are default 0)
    parcels = db.execute(
        """SELECT id, latitude, longitude FROM discovered_parcels
           WHERE enrichment_status IN ('pending', 'partial')
           AND green_belt = 0 AND aonb = 0 AND sssi = 0 AND conservation_area = 0
           LIMIT ?""",
        (settings.enrichment_batch_size,)
    ).fetchall()

    if not parcels:
        logger.info("No parcels need environmental enrichment")
        return {"enriched": 0}

    enriched = 0

    async with get_api_client() as client:
        for parcel in parcels:
            results = {}
            for dataset, field in DATASETS:
                is_constrained = await _check_constraint(
                    client, limiter, dataset,
                    parcel["latitude"], parcel["longitude"]
                )
                results[field] = 1 if is_constrained else 0

            # Store enrichment result
            db.execute(
                """INSERT INTO enrichment_results
                   (parcel_id, source, extracted, status)
                   VALUES (?, 'environmental', ?, 'success')""",
                (parcel["id"], json.dumps(results)),
            )

            db.execute(
                """UPDATE discovered_parcels
                   SET green_belt = ?,
                       aonb = ?,
                       sssi = ?,
                       conservation_area = ?,
                       updated_at = datetime('now')
                   WHERE id = ?""",
                (
                    results["green_belt"],
                    results["aonb"],
                    results["sssi"],
                    results["conservation_area"],
                    parcel["id"],
                ),
            )
            enriched += 1

    db.commit()
    logger.info(f"Enriched {enriched} parcels with environmental constraints")
    return {"enriched": enriched}
