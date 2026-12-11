"""PeriodBio FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.http_clients import HTTPClientPool
from app.middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from app.routers import auth_local, biopulse, cycles, health, insights, profile, symptoms


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        pool = HTTPClientPool(cfg)
        application.state.http_pool = pool
        try:
            yield
        finally:
            await pool.aclose()
            application.state.http_pool = None

    app = FastAPI(
        title=cfg.app_name,
        version="2.0.0",
        description=(
            "PeriodBio REST API — menstrual cycle tracking, physiological & nutritional "
            "wellness insights, symptom analytics, and BioPulse AI."
        ),
        lifespan=lifespan,
    )

    # Middleware runs outermost-first: CORS -> SecurityHeaders -> RateLimit -> Router
    app.add_middleware(RateLimitMiddleware, settings=cfg)
    app.add_middleware(SecurityHeadersMiddleware, settings=cfg)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.include_router(health.router)
    app.include_router(auth_local.router)
    app.include_router(profile.router)
    app.include_router(cycles.router)
    app.include_router(symptoms.router)
    app.include_router(insights.router)
    app.include_router(biopulse.router)
    return app


app = create_app()
