"""Menstrual cycle status, period logs CRUD, and calendar projection endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import AuthenticatedUser, get_current_user
from app.db.repository import DataRepository, get_repository
from app.domain.cycle_engine import generate_calendar_month
from app.domain.physiology_data import CYCLE_ESTIMATE_DISCLAIMER
from app.models.schemas import (
    CalendarDaySchema,
    CalendarMonthResponse,
    CycleStatusResponse,
    PeriodLogCreate,
    PeriodLogResponse,
    PeriodLogUpdate,
)
from app.routers._helpers import (
    compute_user_cycle_status,
    parse_iso_date,
    serialize_cycle_status,
    serialize_period_log,
)

router = APIRouter(prefix="/api/v1/cycles", tags=["cycles"])


@router.get("/status", response_model=CycleStatusResponse)
async def get_cycle_status(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> CycleStatusResponse:
    profile = await repo.get_or_create_profile(user)
    periods = await repo.list_period_logs(user)
    cycle_status = compute_user_cycle_status(profile, periods)
    return serialize_cycle_status(cycle_status)


@router.get("/periods", response_model=list[PeriodLogResponse])
async def list_periods(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> list[PeriodLogResponse]:
    rows = await repo.list_period_logs(user)
    return [serialize_period_log(r) for r in rows]


@router.post("/periods", response_model=PeriodLogResponse, status_code=status.HTTP_201_CREATED)
async def create_or_update_period(
    payload: PeriodLogCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> PeriodLogResponse:
    if payload.cycle_length_override is not None:
        await repo.update_profile(user, {"default_cycle_length": payload.cycle_length_override})
    row = await repo.upsert_period_log(
        user,
        {
            "start_date": payload.start_date,
            "end_date": payload.end_date,
            "flow_intensity": payload.flow_intensity,
            "notes": payload.notes,
        },
    )
    return serialize_period_log(row)


@router.patch("/periods/{period_id}", response_model=PeriodLogResponse)
async def update_period(
    period_id: str,
    payload: PeriodLogUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> PeriodLogResponse:
    row = await repo.update_period_log(user, period_id, payload.model_dump(exclude_unset=True))
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Period log not found.")
    return serialize_period_log(row)


@router.delete("/periods/{period_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_period(
    period_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> None:
    deleted = await repo.delete_period_log(user, period_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Period log not found.")


@router.get("/calendar", response_model=CalendarMonthResponse)
async def get_calendar_month(
    year: int = Query(default_factory=lambda: date.today().year, ge=2000, le=2100),
    month: int = Query(default_factory=lambda: date.today().month, ge=1, le=12),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> CalendarMonthResponse:
    profile = await repo.get_or_create_profile(user)
    rows = await repo.list_period_logs(user)
    spans = [
        (start, parse_iso_date(r.get("end_date")))
        for r in rows
        if (start := parse_iso_date(r.get("start_date"))) is not None
    ]
    days = generate_calendar_month(
        period_spans=spans,
        default_cycle_length=int(profile.get("default_cycle_length", 28)),
        default_period_length=int(profile.get("default_period_length", 5)),
        year=year,
        month=month,
    )
    return CalendarMonthResponse(
        year=year,
        month=month,
        is_estimate=True,
        days=[
            CalendarDaySchema(
                day_date=d.day_date,
                cycle_day=d.cycle_day,
                phase_key=d.phase_key,
                phase_color=d.phase_color,
                is_logged_period=d.is_logged_period,
                is_predicted_period=d.is_predicted_period,
                is_estimated_ovulation=d.is_estimated_ovulation,
                is_today=d.is_today,
            )
            for d in days
        ],
        disclaimer=CYCLE_ESTIMATE_DISCLAIMER,
    )
