"""Hormonal, physiological, nutrition, and Learn educational endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth import AuthenticatedUser, get_current_user
from app.db.repository import DataRepository, get_repository
from app.domain.physiology_data import (
    EDUCATIONAL_INDICATOR_DISCLAIMER,
    MEDICAL_DISCLAIMER,
    PHASE_ORDER,
    PHASE_REFERENCES,
    SYMPTOM_CATALOG,
)
from app.models.schemas import (
    DailyInsightsResponse,
    LearnPhaseSchema,
    PhasePhysiologySchema,
)
from app.routers._helpers import (
    compute_user_cycle_status,
    serialize_cycle_status,
    serialize_phase_physiology,
)

router = APIRouter(prefix="/api/v1/insights", tags=["insights"])


@router.get("/today", response_model=DailyInsightsResponse)
async def get_today_insights(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> DailyInsightsResponse:
    profile = await repo.get_or_create_profile(user)
    periods = await repo.list_period_logs(user)
    status = compute_user_cycle_status(profile, periods)
    return DailyInsightsResponse(
        cycle=serialize_cycle_status(status),
        physiology=serialize_phase_physiology(status.phase, profile),
        educational_disclaimer=EDUCATIONAL_INDICATOR_DISCLAIMER,
        medical_disclaimer=MEDICAL_DISCLAIMER,
    )


@router.get("/nutrition", response_model=list[PhasePhysiologySchema])
async def get_all_phase_nutrition(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> list[PhasePhysiologySchema]:
    profile = await repo.get_or_create_profile(user)
    return [serialize_phase_physiology(PHASE_REFERENCES[k], profile) for k in PHASE_ORDER]


@router.get("/learn", response_model=list[LearnPhaseSchema])
async def get_learn_library() -> list[LearnPhaseSchema]:
    return [
        LearnPhaseSchema(
            key=PHASE_REFERENCES[k].key,
            name=PHASE_REFERENCES[k].name,
            color=PHASE_REFERENCES[k].color,
            biology=PHASE_REFERENCES[k].learn_biology,
            practical_tip=PHASE_REFERENCES[k].learn_tip,
            default_day_range=f"Days {PHASE_REFERENCES[k].default_days[0]}–{PHASE_REFERENCES[k].default_days[1]} (28-day reference)",
        )
        for k in PHASE_ORDER
    ]


@router.get("/symptoms-catalog")
async def get_symptoms_catalog() -> list[dict[str, str]]:
    return [{"id": s.id, "name": s.name, "emoji": s.emoji} for s in SYMPTOM_CATALOG]
