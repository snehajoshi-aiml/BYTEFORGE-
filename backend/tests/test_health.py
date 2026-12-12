from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def test_health_endpoint_returns_ok_with_sqlite(tmp_path: Path, monkeypatch) -> None:
    """Health endpoint returns HTTP 200 when SQLite database is reachable."""
    test_db = tmp_path / "test_byteforge.db"
    monkeypatch.setattr(settings, "database_path", str(test_db))

    with TestClient(create_app()) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
    assert test_db.exists()


def test_health_endpoint_returns_503_when_database_fails(monkeypatch) -> None:
    """Health endpoint returns HTTP 503 if the SQLite health check raises an error."""
    import sqlite3
    from app.api.routes import health as health_route

    def raise_db_error() -> bool:
        raise sqlite3.OperationalError("simulated database failure")

    monkeypatch.setattr(health_route, "check_database_health", raise_db_error)

    with TestClient(create_app()) as client:
        response = client.get("/api/health")

    assert response.status_code == 503
    assert "Database check failed" in response.json()["detail"]
