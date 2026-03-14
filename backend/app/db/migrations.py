"""SQLite schema creation."""

import sqlite3


def run_migrations(db: sqlite3.Connection) -> None:
    """Create all tables if they don't exist."""

    db.executescript("""
        -- DfT traffic count point cache
        CREATE TABLE IF NOT EXISTS dft_count_points (
            count_point_id   INTEGER PRIMARY KEY,
            road_name        TEXT,
            road_category    TEXT,
            road_type        TEXT,
            latitude         REAL,
            longitude        REAL,
            easting          INTEGER,
            northing         INTEGER,
            region_id        INTEGER,
            local_authority_id INTEGER,
            local_authority_name TEXT,
            start_junction   TEXT,
            end_junction     TEXT,
            link_length_km   REAL,
            aadf_year        INTEGER,
            all_motor_vehicles INTEGER,
            all_hgvs         INTEGER,
            cars_and_taxis   INTEGER,
            lgvs             INTEGER,
            buses_and_coaches INTEGER,
            pedal_cycles     INTEGER,
            fetched_at       TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_dft_road ON dft_count_points(road_category);
        CREATE INDEX IF NOT EXISTS idx_dft_traffic ON dft_count_points(all_motor_vehicles);

        -- Discovered land parcels
        CREATE TABLE IF NOT EXISTS discovered_parcels (
            id                    TEXT PRIMARY KEY,
            source                TEXT NOT NULL,
            source_id             TEXT,
            source_url            TEXT,

            name                  TEXT NOT NULL,
            road_name             TEXT,
            road_classification   TEXT,
            region                TEXT,
            latitude              REAL NOT NULL,
            longitude             REAL NOT NULL,
            area_acres            REAL,
            current_land_use      TEXT,
            description           TEXT,

            dft_count_point_id    INTEGER,
            daily_vehicle_count   INTEGER,
            hgv_percentage        REAL,
            speed_limit_mph       INTEGER,
            all_hgvs              INTEGER,
            cars_and_taxis        INTEGER,
            lgvs                  INTEGER,
            buses_and_coaches     INTEGER,

            road_frontage_m       REAL,
            junction_distance_m   REAL,
            has_layby             INTEGER DEFAULT 0,
            existing_access       INTEGER DEFAULT 0,

            shape_regularity      TEXT,
            topography            TEXT,
            flood_zone            TEXT,

            substation_distance_km REAL,
            power_lines_nearby    INTEGER DEFAULT 0,
            ev_grid_capacity      TEXT,

            nearest_retail_km     REAL,
            nearest_fuel_station_km REAL,
            nearest_town_population INTEGER,
            nearest_town_name     TEXT,

            zoning                TEXT,
            green_belt            INTEGER DEFAULT 0,
            aonb                  INTEGER DEFAULT 0,
            sssi                  INTEGER DEFAULT 0,
            conservation_area     INTEGER DEFAULT 0,
            planning_history_count INTEGER DEFAULT 0,

            listing_price         INTEGER,
            listing_description   TEXT,
            listing_agent         TEXT,

            enrichment_status     TEXT DEFAULT 'pending',
            created_at            TEXT DEFAULT (datetime('now')),
            updated_at            TEXT DEFAULT (datetime('now')),
            pipeline_run_id       TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_parcels_source ON discovered_parcels(source);
        CREATE INDEX IF NOT EXISTS idx_parcels_region ON discovered_parcels(region);
        CREATE INDEX IF NOT EXISTS idx_parcels_road_class ON discovered_parcels(road_classification);
        CREATE INDEX IF NOT EXISTS idx_parcels_enrichment ON discovered_parcels(enrichment_status);
        CREATE INDEX IF NOT EXISTS idx_parcels_coords ON discovered_parcels(latitude, longitude);

        -- Raw API responses for auditability
        CREATE TABLE IF NOT EXISTS enrichment_results (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            parcel_id     TEXT NOT NULL REFERENCES discovered_parcels(id),
            source        TEXT NOT NULL,
            raw_response  TEXT,
            extracted     TEXT,
            status        TEXT DEFAULT 'success',
            fetched_at    TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_enrichment_parcel ON enrichment_results(parcel_id);

        -- Pipeline run audit log
        CREATE TABLE IF NOT EXISTS pipeline_runs (
            id            TEXT PRIMARY KEY,
            started_at    TEXT DEFAULT (datetime('now')),
            finished_at   TEXT,
            status        TEXT DEFAULT 'running',
            stages_log    TEXT,
            total_discovered INTEGER DEFAULT 0,
            total_enriched   INTEGER DEFAULT 0,
            error_message TEXT
        );
    """)

    db.commit()
