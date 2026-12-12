import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from app.core.config import settings


def init_database(db_path: Path | None = None) -> Path:
    """Ensure the SQLite database directory and file can be opened."""
    target = db_path or settings.resolved_database_path
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
    return target


@contextmanager
def get_connection(db_path: Path | None = None) -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection configured with row factory and foreign keys."""
    target = db_path or settings.resolved_database_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
    finally:
        conn.close()


def check_database_health(db_path: Path | None = None) -> bool:
    """Execute a lightweight query to verify SQLite connectivity."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT 1").fetchone()
        return row is not None and row[0] == 1
