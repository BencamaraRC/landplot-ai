"""Stage 1: Discover high-traffic road segments from DfT AADF data.

Downloads the bulk AADF CSV from DfT (much faster than paginated API),
filters to A/B roads with >= 6000 daily vehicles, and creates candidate parcels.
"""

import csv
import io
import logging
import tempfile
import zipfile

from app.db.database import get_db
from app.config import settings
from app.pipeline.utils.http_client import get_api_client
from app.pipeline.utils.geo import dft_region_to_uk_region

logger = logging.getLogger(__name__)

AADF_ZIP_URL = "https://storage.googleapis.com/dft-statistics/road-traffic/downloads/data-gov-uk/dft_traffic_counts_aadf.zip"

# Map DfT road_category to our road_classification
ROAD_CAT_MAP = {
    "TA": "A",   # Trunk A
    "PA": "A",   # Principal A
    "TB": "B",   # Trunk B
    "PB": "B",   # Principal B
}

# Target year — use most recent available
TARGET_YEAR = 2024


async def _download_and_cache_aadf(run_id: str) -> int:
    """Download DfT AADF bulk CSV and cache A/B road count points."""
    db = get_db()

    # Check if we already have data
    existing = db.execute("SELECT COUNT(*) FROM dft_count_points").fetchone()[0]
    if existing > 100:
        logger.info(f"DfT count points already cached ({existing} rows)")
        return existing

    logger.info("Downloading DfT AADF bulk CSV...")

    async with get_api_client() as client:
        resp = await client.get(AADF_ZIP_URL, timeout=120.0)
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to download AADF CSV: HTTP {resp.status_code}")

    logger.info(f"Downloaded {len(resp.content) / 1024 / 1024:.1f} MB, extracting...")

    # Extract CSV from ZIP
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        csv_names = zf.namelist()
        csv_name = csv_names[0]  # Should be the AADF CSV
        logger.info(f"Extracting {csv_name}")
        csv_data = zf.read(csv_name).decode("utf-8-sig")

    # Parse CSV and filter
    reader = csv.DictReader(io.StringIO(csv_data))
    total_inserted = 0
    skipped_year = 0
    skipped_cat = 0
    batch = []

    for row in reader:
        # Only keep target year data
        year = int(row.get("year", 0))
        if year != TARGET_YEAR:
            skipped_year += 1
            continue

        # Only keep A/B roads
        road_cat = row.get("road_category", "")
        if road_cat not in ROAD_CAT_MAP:
            skipped_cat += 1
            continue

        cp_id = int(row.get("count_point_id", 0))
        if not cp_id:
            continue

        batch.append((
            cp_id,
            row.get("road_name", ""),
            road_cat,
            row.get("road_type", ""),
            float(row.get("latitude", 0)),
            float(row.get("longitude", 0)),
            int(row.get("easting", 0) or 0),
            int(row.get("northing", 0) or 0),
            int(row.get("region_id", 0) or 0),
            int(row.get("local_authority_id", 0) or 0),
            row.get("local_authority_name", ""),
            row.get("start_junction_road_name", ""),
            row.get("end_junction_road_name", ""),
            float(row.get("link_length_km", 0) or 0),
            year,
            int(row.get("all_motor_vehicles", 0) or 0),
            int(row.get("all_hgvs", 0) or 0),
            int(row.get("cars_and_taxis", 0) or 0),
            int(row.get("lgvs", 0) or 0),
            int(row.get("buses_and_coaches", 0) or 0),
            int(row.get("pedal_cycles", 0) or 0),
        ))

        if len(batch) >= 1000:
            db.executemany(
                """INSERT OR REPLACE INTO dft_count_points
                   (count_point_id, road_name, road_category, road_type,
                    latitude, longitude, easting, northing,
                    region_id, local_authority_id, local_authority_name,
                    start_junction, end_junction, link_length_km,
                    aadf_year, all_motor_vehicles, all_hgvs,
                    cars_and_taxis, lgvs, buses_and_coaches, pedal_cycles)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                batch,
            )
            total_inserted += len(batch)
            batch = []

    # Insert remaining
    if batch:
        db.executemany(
            """INSERT OR REPLACE INTO dft_count_points
               (count_point_id, road_name, road_category, road_type,
                latitude, longitude, easting, northing,
                region_id, local_authority_id, local_authority_name,
                start_junction, end_junction, link_length_km,
                aadf_year, all_motor_vehicles, all_hgvs,
                cars_and_taxis, lgvs, buses_and_coaches, pedal_cycles)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            batch,
        )
        total_inserted += len(batch)

    db.commit()
    logger.info(
        f"Cached {total_inserted} A/B road count points for year {TARGET_YEAR} "
        f"(skipped {skipped_year} non-{TARGET_YEAR}, {skipped_cat} non-A/B)"
    )
    return total_inserted


async def _create_candidate_parcels(run_id: str) -> int:
    """Create discovered_parcels from high-traffic count points."""
    db = get_db()

    rows = db.execute(
        """SELECT * FROM dft_count_points
           WHERE all_motor_vehicles >= ?
           AND road_category IN ('TA','PA','TB','PB')
           ORDER BY all_motor_vehicles DESC""",
        (settings.dft_min_daily_vehicles,)
    ).fetchall()

    created = 0
    for row in rows:
        parcel_id = f"RL-DFT-{row['count_point_id']}"

        # Skip if already exists
        exists = db.execute(
            "SELECT 1 FROM discovered_parcels WHERE id = ?", (parcel_id,)
        ).fetchone()
        if exists:
            continue

        road_class = ROAD_CAT_MAP.get(row["road_category"], "B")
        road_name = row["road_name"] or "Unknown"
        region = dft_region_to_uk_region(row["region_id"] or 0)

        # Build a descriptive name
        start_j = row["start_junction"] or ""
        end_j = row["end_junction"] or ""
        junction_info = start_j or end_j
        name = f"{road_name} near {junction_info}".strip() if junction_info else f"{road_name} count point {row['count_point_id']}"

        all_mv = row["all_motor_vehicles"] or 0
        all_hgvs = row["all_hgvs"] or 0
        hgv_pct = round(all_hgvs / all_mv * 100, 1) if all_mv > 0 else 0

        description = (
            f"Roadside land opportunity on the {road_name} ({road_class}-road) "
            f"with {all_mv:,} daily vehicles ({hgv_pct}% HGV). "
            f"Located in {region}."
        )

        db.execute(
            """INSERT INTO discovered_parcels
               (id, source, source_id, name, road_name, road_classification,
                region, latitude, longitude, description,
                dft_count_point_id, daily_vehicle_count, hgv_percentage,
                all_hgvs, cars_and_taxis, lgvs, buses_and_coaches,
                enrichment_status, pipeline_run_id)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                parcel_id,
                "dft_traffic",
                str(row["count_point_id"]),
                name,
                road_name,
                road_class,
                region,
                row["latitude"],
                row["longitude"],
                description,
                row["count_point_id"],
                all_mv,
                hgv_pct,
                all_hgvs,
                row["cars_and_taxis"],
                row["lgvs"],
                row["buses_and_coaches"],
                "pending",
                run_id,
            ),
        )
        created += 1

    db.commit()
    logger.info(f"Created {created} candidate parcels from {len(rows)} high-traffic count points")
    return created


async def run(run_id: str) -> dict:
    """Stage 1 entry point."""
    cached = await _download_and_cache_aadf(run_id)
    discovered = await _create_candidate_parcels(run_id)
    return {"cached_count_points": cached, "discovered": discovered}
