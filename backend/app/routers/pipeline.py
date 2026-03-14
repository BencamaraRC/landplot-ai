"""Pipeline management endpoints — trigger discovery runs and check status."""

import uuid
import json
from fastapi import APIRouter, BackgroundTasks

from app.db.database import get_db

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


@router.post("/run")
async def trigger_pipeline(background_tasks: BackgroundTasks):
    """Trigger a full discovery pipeline run in the background."""
    from app.pipeline.runner import run_pipeline

    run_id = str(uuid.uuid4())[:8]
    background_tasks.add_task(run_pipeline, run_id)
    return {"run_id": run_id, "status": "started"}


@router.post("/run/{stage}")
async def trigger_stage(stage: str, background_tasks: BackgroundTasks):
    """Trigger a single pipeline stage."""
    from app.pipeline.runner import run_pipeline

    run_id = str(uuid.uuid4())[:8]
    background_tasks.add_task(run_pipeline, run_id, stage=stage)
    return {"run_id": run_id, "stage": stage, "status": "started"}


@router.get("/status/{run_id}")
async def pipeline_status(run_id: str):
    """Check the status of a pipeline run."""
    db = get_db()
    row = db.execute("SELECT * FROM pipeline_runs WHERE id = ?", (run_id,)).fetchone()
    if not row:
        return {"run_id": run_id, "status": "not_found"}
    return {
        "run_id": row["id"],
        "status": row["status"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "total_discovered": row["total_discovered"],
        "total_enriched": row["total_enriched"],
        "stages_log": json.loads(row["stages_log"]) if row["stages_log"] else {},
        "error_message": row["error_message"],
    }


@router.get("/stats")
async def pipeline_stats():
    """Overall statistics: total parcels by source and enrichment status."""
    db = get_db()

    total = db.execute("SELECT COUNT(*) FROM discovered_parcels").fetchone()[0]

    by_source = {}
    for row in db.execute("SELECT source, COUNT(*) as cnt FROM discovered_parcels GROUP BY source"):
        by_source[row["source"]] = row["cnt"]

    by_status = {}
    for row in db.execute("SELECT enrichment_status, COUNT(*) as cnt FROM discovered_parcels GROUP BY enrichment_status"):
        by_status[row["enrichment_status"]] = row["cnt"]

    return {
        "total_parcels": total,
        "by_source": by_source,
        "by_enrichment_status": by_status,
    }
