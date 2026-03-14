"""CLI entry point for running the pipeline.

Usage:
    python -m app.pipeline.cli                      # Full pipeline
    python -m app.pipeline.cli --stage dft_traffic  # Single stage
"""

import argparse
import asyncio
import logging
import uuid
import sys

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)


def main():
    parser = argparse.ArgumentParser(description="Landplot AI Discovery Pipeline")
    parser.add_argument(
        "--stage",
        choices=["dft_traffic", "land_listings", "flood_risk", "environmental", "planning", "enrichment"],
        help="Run a single stage only",
    )
    args = parser.parse_args()

    # Initialize database
    from app.db.database import init_db
    init_db()

    from app.pipeline.runner import _run_pipeline_async

    run_id = str(uuid.uuid4())[:8]
    stage = args.stage if args.stage else None

    print(f"\n{'='*60}")
    print(f"  Landplot AI Discovery Pipeline")
    print(f"  Run ID: {run_id}")
    print(f"  Stage:  {stage or 'ALL'}")
    print(f"{'='*60}\n")

    asyncio.run(_run_pipeline_async(run_id, stage))

    # Print summary
    from app.db.database import get_db
    db = get_db()
    run_row = db.execute("SELECT * FROM pipeline_runs WHERE id = ?", (run_id,)).fetchone()
    total = db.execute("SELECT COUNT(*) FROM discovered_parcels").fetchone()[0]
    complete = db.execute("SELECT COUNT(*) FROM discovered_parcels WHERE enrichment_status = 'complete'").fetchone()[0]

    print(f"\n{'='*60}")
    print(f"  Status:     {run_row['status'] if run_row else 'unknown'}")
    print(f"  Total parcels in DB: {total}")
    print(f"  Complete parcels:    {complete}")
    if run_row and run_row["error_message"]:
        print(f"  Error: {run_row['error_message']}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
