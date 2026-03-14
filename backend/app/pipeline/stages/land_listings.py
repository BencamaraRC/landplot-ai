"""Stage 2: Scrape Rightmove + Plotfinder for land listings."""

import logging
from app.db.database import get_db
from app.config import settings
from app.pipeline.utils.geo import haversine_km

logger = logging.getLogger(__name__)


async def _cluster_search_zones(max_zones: int = 50) -> list[dict]:
    """Group DfT parcels into search zones (cluster within 10km)."""
    db = get_db()
    rows = db.execute(
        """SELECT id, latitude, longitude, road_name, region
           FROM discovered_parcels
           WHERE source = 'dft_traffic'
           ORDER BY daily_vehicle_count DESC"""
    ).fetchall()

    zones: list[dict] = []
    used = set()

    for row in rows:
        if row["id"] in used or len(zones) >= max_zones:
            break

        zone = {
            "lat": row["latitude"],
            "lng": row["longitude"],
            "road_name": row["road_name"],
            "region": row["region"],
            "parcel_ids": [row["id"]],
        }

        # Group nearby points
        for other in rows:
            if other["id"] in used or other["id"] == row["id"]:
                continue
            if haversine_km(row["latitude"], row["longitude"],
                           other["latitude"], other["longitude"]) < 10:
                zone["parcel_ids"].append(other["id"])
                used.add(other["id"])

        used.add(row["id"])
        zones.append(zone)

    return zones


async def _scrape_rightmove(zones: list[dict], run_id: str) -> int:
    """Scrape Rightmove for land listings near each zone."""
    if not settings.rightmove_enabled:
        logger.info("Rightmove scraping disabled")
        return 0

    from app.pipeline.scrapers.rightmove import scrape_listings

    db = get_db()
    total = 0

    for i, zone in enumerate(zones[:settings.scrape_max_searches]):
        logger.info(f"Rightmove search {i+1}/{min(len(zones), settings.scrape_max_searches)}: "
                    f"{zone['road_name']} ({zone['lat']:.3f}, {zone['lng']:.3f})")

        listings = await scrape_listings(zone["lat"], zone["lng"])

        for listing in listings:
            # Dedup: check if a parcel exists within 500m
            nearby = db.execute(
                """SELECT id FROM discovered_parcels
                   WHERE ABS(latitude - ?) < 0.005
                   AND ABS(longitude - ?) < 0.005""",
                (listing["latitude"], listing["longitude"])
            ).fetchall()

            matched = False
            for existing in nearby:
                ex_row = db.execute(
                    "SELECT latitude, longitude FROM discovered_parcels WHERE id = ?",
                    (existing["id"],)
                ).fetchone()
                if ex_row and haversine_km(
                    listing["latitude"], listing["longitude"],
                    ex_row["latitude"], ex_row["longitude"]
                ) < 0.5:
                    # Update existing parcel with listing data
                    db.execute(
                        """UPDATE discovered_parcels
                           SET listing_price = ?,
                               listing_description = ?,
                               listing_agent = ?,
                               source_url = ?,
                               area_acres = COALESCE(?, area_acres),
                               updated_at = datetime('now')
                           WHERE id = ?""",
                        (
                            listing.get("price"),
                            listing.get("description"),
                            listing.get("agent"),
                            listing.get("url"),
                            listing.get("area_acres"),
                            existing["id"],
                        ),
                    )
                    matched = True
                    break

            if not matched:
                parcel_id = f"RL-RM-{listing['listing_id']}"
                exists = db.execute(
                    "SELECT 1 FROM discovered_parcels WHERE id = ?", (parcel_id,)
                ).fetchone()
                if not exists:
                    db.execute(
                        """INSERT INTO discovered_parcels
                           (id, source, source_id, source_url, name, road_name,
                            region, latitude, longitude, area_acres,
                            description, listing_price, listing_description,
                            listing_agent, enrichment_status, pipeline_run_id)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            parcel_id,
                            "rightmove",
                            listing["listing_id"],
                            listing.get("url"),
                            listing.get("name", "Land for sale"),
                            listing.get("road_name"),
                            zone["region"],
                            listing["latitude"],
                            listing["longitude"],
                            listing.get("area_acres"),
                            listing.get("description", ""),
                            listing.get("price"),
                            listing.get("description"),
                            listing.get("agent"),
                            "pending",
                            run_id,
                        ),
                    )
                    total += 1

        db.commit()

    return total


async def _scrape_plotfinder(zones: list[dict], run_id: str) -> int:
    """Scrape Plotfinder for land listings near each zone."""
    if not settings.plotfinder_enabled:
        logger.info("Plotfinder scraping disabled")
        return 0

    from app.pipeline.scrapers.plotfinder import scrape_listings

    db = get_db()
    total = 0

    for i, zone in enumerate(zones[:settings.scrape_max_searches]):
        logger.info(f"Plotfinder search {i+1}/{min(len(zones), settings.scrape_max_searches)}: "
                    f"{zone['road_name']} ({zone['lat']:.3f}, {zone['lng']:.3f})")

        listings = await scrape_listings(zone["lat"], zone["lng"])

        for listing in listings:
            parcel_id = f"RL-PF-{listing['listing_id']}"
            exists = db.execute(
                "SELECT 1 FROM discovered_parcels WHERE id = ?", (parcel_id,)
            ).fetchone()
            if exists:
                continue

            # Also check distance-based dedup
            nearby = db.execute(
                """SELECT id, latitude, longitude FROM discovered_parcels
                   WHERE ABS(latitude - ?) < 0.005
                   AND ABS(longitude - ?) < 0.005""",
                (listing["latitude"], listing["longitude"])
            ).fetchall()
            duplicate = any(
                haversine_km(listing["latitude"], listing["longitude"],
                             r["latitude"], r["longitude"]) < 0.3
                for r in nearby
            )
            if duplicate:
                continue

            db.execute(
                """INSERT INTO discovered_parcels
                   (id, source, source_id, source_url, name,
                    region, latitude, longitude, area_acres,
                    description, listing_price, listing_description,
                    enrichment_status, pipeline_run_id)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    parcel_id,
                    "plotfinder",
                    listing["listing_id"],
                    listing.get("url"),
                    listing.get("name", "Land for sale"),
                    zone["region"],
                    listing["latitude"],
                    listing["longitude"],
                    listing.get("area_acres"),
                    listing.get("description", ""),
                    listing.get("price"),
                    listing.get("description"),
                    "pending",
                    run_id,
                ),
            )
            total += 1

        db.commit()

    return total


async def run(run_id: str) -> dict:
    """Stage 2 entry point."""
    if not settings.scraping_enabled:
        logger.info("Scraping disabled in settings")
        return {"discovered": 0}

    zones = await _cluster_search_zones(settings.scrape_max_searches)
    logger.info(f"Clustered into {len(zones)} search zones")

    rm_count = await _scrape_rightmove(zones, run_id)
    pf_count = await _scrape_plotfinder(zones, run_id)

    return {
        "discovered": rm_count + pf_count,
        "rightmove": rm_count,
        "plotfinder": pf_count,
        "search_zones": len(zones),
    }
