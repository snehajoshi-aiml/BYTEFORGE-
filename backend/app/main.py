from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.alerts import router as alerts_router
from app.api.routes.auth import router as auth_router
from app.api.routes.contacts import router as contacts_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.hazards import router as hazards_router
from app.api.routes.health import router as health_router
from app.api.routes.live import router as live_router
from app.api.routes.roads import router as roads_router
from app.api.routes.routes import router as routes_router
from app.api.routes.shelters import router as shelters_router
from app.api.routes.sos import sos_router, volunteers_router
from app.api.routes.ws import router as ws_router
from app.core.config import settings
from app.db.database import init_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite storage on application startup."""
    init_database()
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Backend API for Disaster Relief Shelter Coordination & Flood-Safe Route Navigator.",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router, prefix="/api")
    application.include_router(live_router, prefix="/api")
    application.include_router(auth_router, prefix="/api")
    application.include_router(shelters_router, prefix="/api")
    application.include_router(hazards_router, prefix="/api")
    application.include_router(roads_router, prefix="/api")
    application.include_router(routes_router, prefix="/api")
    application.include_router(alerts_router, prefix="/api")
    application.include_router(contacts_router, prefix="/api")
    application.include_router(dashboard_router, prefix="/api")
    application.include_router(sos_router, prefix="/api")
    application.include_router(volunteers_router, prefix="/api")
    application.include_router(ws_router, prefix="/api")
    return application


app = create_app()
