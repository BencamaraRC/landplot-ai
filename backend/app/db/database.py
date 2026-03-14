"""SQLite database connection and initialization."""

import sqlite3
import logging
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

_connection: sqlite3.Connection | None = None


def _db_path() -> Path:
    """Resolve the database file path relative to the backend directory."""
    backend_dir = Path(__file__).resolve().parent.parent.parent
    return backend_dir / settings.database_path


def get_db() -> sqlite3.Connection:
    """Get a SQLite connection (singleton per process)."""
    global _connection
    if _connection is None:
        path = _db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        _connection = sqlite3.connect(str(path), check_same_thread=False)
        _connection.row_factory = sqlite3.Row
        _connection.execute("PRAGMA journal_mode=WAL")
        _connection.execute("PRAGMA foreign_keys=ON")
    return _connection


def init_db() -> None:
    """Create all tables if they don't exist."""
    from app.db.migrations import run_migrations
    db = get_db()
    run_migrations(db)
    logger.info(f"Database initialized at {_db_path()}")


def close_db() -> None:
    """Close the database connection."""
    global _connection
    if _connection is not None:
        _connection.close()
        _connection = None
