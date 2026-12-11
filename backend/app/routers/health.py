"""Health check endpoint (safe operational status, never exposes secrets)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check(settings: Settings = Depends(get_settings)) -> dict[str, object]:
    key = settings.groq_api_key.strip()
    ai_configured = bool(key) and "your_groq_api_key" not in key.lower() and "paste" not in key.lower()
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "db_backend": settings.db_backend,
        "biopulse_configured": ai_configured,
        "biopulse_model": settings.groq_model,
    }
