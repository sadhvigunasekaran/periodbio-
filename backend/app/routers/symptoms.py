"""Symptom logging, history, and phase-correlation analytics endpoints."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import AuthenticatedUser, get_current_user
from app.db.repository import DataRepository, get_repository
from app.domain.physiology_data import PHASE_ORDER
from app.models.schemas import (
    PhaseMoodEnergyAvg,
    SymptomAnalyticsResponse,
    SymptomFrequencyItem,
    SymptomLogCreate,
    SymptomLogResponse,
)
from app.routers._helpers import compute_user_cycle_status, parse_iso_date

router = APIRouter(prefix="/api/v1/symptoms", tags=["symptoms"])


@router.get("", response_model=list[SymptomLogResponse])
async def list_symptoms(
    limit: int = Query(default=30, ge=1, le=365),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> list[SymptomLogResponse]:
    rows = await repo.list_symptom_logs(user, limit=limit)
    return [
        SymptomLogResponse(
            id=str(r["id"]),
            log_date=parse_iso_date(r["log_date"]),  # type: ignore[arg-type]
            symptoms=list(r.get("symptoms") or []),
            mood=int(r["mood"]),
            energy=int(r["energy"]),
            notes=r.get("notes"),
            cycle_day_snapshot=r.get("cycle_day_snapshot"),
            phase_snapshot=r.get("phase_snapshot"),
            logged_at=r.get("logged_at"),
        )
        for r in rows
    ]


@router.post("", response_model=SymptomLogResponse, status_code=status.HTTP_201_CREATED)
async def upsert_symptom_log(
    payload: SymptomLogCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> SymptomLogResponse:
    profile = await repo.get_or_create_profile(user)
    periods = await repo.list_period_logs(user)
    cycle_on_date = compute_user_cycle_status(profile, periods, today=payload.log_date)

    row = await repo.upsert_symptom_log(
        user,
        {
            "log_date": payload.log_date,
            "symptoms": payload.symptoms,
            "mood": payload.mood,
            "energy": payload.energy,
            "notes": payload.notes,
            "cycle_day_snapshot": cycle_on_date.cycle_day if cycle_on_date.has_period_data else None,
            "phase_snapshot": cycle_on_date.phase_key if cycle_on_date.has_period_data else None,
        },
    )
    return SymptomLogResponse(
        id=str(row["id"]),
        log_date=parse_iso_date(row["log_date"]),  # type: ignore[arg-type]
        symptoms=list(row.get("symptoms") or []),
        mood=int(row["mood"]),
        energy=int(row["energy"]),
        notes=row.get("notes"),
        cycle_day_snapshot=row.get("cycle_day_snapshot"),
        phase_snapshot=row.get("phase_snapshot"),
        logged_at=row.get("logged_at"),
    )


@router.delete("/{log_date}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_symptom_log(
    log_date: date,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> None:
    deleted = await repo.delete_symptom_log(user, log_date)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symptom log not found.")


@router.get("/analytics", response_model=SymptomAnalyticsResponse)
async def get_symptom_analytics(
    limit: int = Query(default=90, ge=7, le=365),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> SymptomAnalyticsResponse:
    rows = await repo.list_symptom_logs(user, limit=limit)
    symptom_counts: dict[str, int] = defaultdict(int)
    symptom_phases: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    phase_moods: dict[str, list[int]] = defaultdict(list)
    phase_energies: dict[str, list[int]] = defaultdict(list)

    for row in rows:
        phase = row.get("phase_snapshot")
        if phase in PHASE_ORDER:
            phase_moods[phase].append(int(row["mood"]))
            phase_energies[phase].append(int(row["energy"]))
        for sym in row.get("symptoms") or []:
            symptom_counts[sym] += 1
            if phase in PHASE_ORDER:
                symptom_phases[sym][phase] += 1

    top_symptoms = [
        SymptomFrequencyItem(
            symptom=sym,
            count=count,
            phases=dict(symptom_phases[sym]),
        )
        for sym, count in sorted(symptom_counts.items(), key=lambda x: (-x[1], x[0]))
    ]

    by_phase = [
        PhaseMoodEnergyAvg(
            phase=p,
            entries=len(phase_moods[p]),
            avg_mood=round(sum(phase_moods[p]) / len(phase_moods[p]), 1),
            avg_energy=round(sum(phase_energies[p]) / len(phase_energies[p]), 1),
        )
        for p in PHASE_ORDER
        if phase_moods[p]
    ]

    recent_trend = [
        {
            "date": str(r["log_date"])[:10],
            "mood": int(r["mood"]),
            "energy": int(r["energy"]),
            "symptom_count": len(r.get("symptoms") or []),
            "phase": r.get("phase_snapshot"),
        }
        for r in reversed(rows[:30])
    ]

    return SymptomAnalyticsResponse(
        total_logs=len(rows),
        top_symptoms=top_symptoms,
        by_phase=by_phase,
        recent_trend=recent_trend,
    )
