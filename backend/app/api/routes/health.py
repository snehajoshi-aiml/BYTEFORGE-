import sqlite3
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.db.database import check_database_health

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Verify API availability and live SQLite database connectivity."""
    try:
        is_healthy = check_database_health()
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database check failed: {exc}",
        ) from exc

    if not is_healthy:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database health query returned unexpected result",
        )

    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "database": "connected",
    }
