"""Pipeline orchestrator — runs discovery stages in sequence."""

import asyncio
import json
import logging
import time
from datetime import datetime, timezone

from app.db.database import get_db

logger = logging.getLogger(__name__)

STAGE_ORDER = [
    "dft_traffic",
    "land_listings",
    "flood_risk",
    "environmental",
    "planning",
    "enrichment",
]


async def _run_stage(stage_name: str, run_id: str) -> dict:
    """Run a single pipeline stage and return stats."""
    start = time.monotonic()

    if stage_name == "dft_traffic":
        from app.pipeline.stages.dft_traffic import run as stage_fn
    elif stage_name == "land_listings":
        from app.pipeline.stages.land_listings import run as stage_fn
    elif stage_name == "flood_risk":
        from app.pipeline.stages.flood_risk import run as stage_fn
    elif stage_name == "environmental":
        from app.pipeline.stages.environmental import run as stage_fn
    elif stage_name == "planning":
        from app.pipeline.stages.planning import run as stage_fn
    elif stage_name == "enrichment":
        from app.pipeline.stages.enrichment import run as stage_fn
    else:
        raise ValueError(f"Unknown stage: {stage_name}")

    result = await stage_fn(run_id)
    duration = round(time.monotonic() - start, 1)

    return {
        "stage": stage_name,
        "duration_s": duration,
        **result,
    }


def run_pipeline(run_id: str, stage: str | None = None) -> None:
    """Entry point — runs the pipeline synchronously (called from BackgroundTasks)."""
    asyncio.run(_run_pipeline_async(run_id, stage))


async def _run_pipeline_async(run_id: str, stage: str | None = None) -> None:
    """Async pipeline orchestrator."""
    db = get_db()

    # Create pipeline run record
    db.execute(
        "INSERT INTO pipeline_runs (id, status) VALUES (?, 'running')",
        (run_id,),
    )
    db.commit()

    stages_to_run = [stage] if stage else STAGE_ORDER
    stages_log = {}
    total_discovered = 0
    total_enriched = 0

    try:
        for stage_name in stages_to_run:
            if stage_name not in STAGE_ORDER:
                logger.warning(f"Skipping unknown stage: {stage_name}")
                continue

            logger.info(f"[{run_id}] Starting stage: {stage_name}")
            result = await _run_stage(stage_name, run_id)
            stages_log[stage_name] = result
            total_discovered += result.get("discovered", 0)
            total_enriched += result.get("enriched", 0)
            logger.info(f"[{run_id}] Completed {stage_name} in {result['duration_s']}s")

        # Mark run as completed
        db.execute(
            """UPDATE pipeline_runs
               SET status = 'completed',
                   finished_at = ?,
                   stages_log = ?,
                   total_discovered = ?,
                   total_enriched = ?
               WHERE id = ?""",
            (
                datetime.now(timezone.utc).isoformat(),
                json.dumps(stages_log),
                total_discovered,
                total_enriched,
                run_id,
            ),
        )
        db.commit()

        # Invalidate cached site data so next API call loads fresh data
        _invalidate_site_cache()

        logger.info(f"[{run_id}] Pipeline completed: {total_discovered} discovered, {total_enriched} enriched")

    except Exception as e:
        logger.exception(f"[{run_id}] Pipeline failed: {e}")
        db.execute(
            """UPDATE pipeline_runs
               SET status = 'failed',
                   finished_at = ?,
                   stages_log = ?,
                   error_message = ?
               WHERE id = ?""",
            (
                datetime.now(timezone.utc).isoformat(),
                json.dumps(stages_log),
                str(e),
                run_id,
            ),
        )
        db.commit()


def _invalidate_site_cache() -> None:
    """Reset the cached site data in routers so they reload from DB."""
    try:
        from app.routers import sites, parcels
        sites._ALL_SITES = None
        parcels._ALL_SITES = None
    except Exception:
        pass
