"""Shared serialization helpers between pure domain objects and API schemas."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.domain.cycle_engine import CycleStatus, calculate_cycle_status
from app.domain.physiology_data import (
    PhaseReference,
    estimate_reference_bmr,
)
from app.models.schemas import (
    CycleHistorySummarySchema,
    CycleStatusResponse,
    FoodSuggestionSchema,
    GlycemicFoodSchema,
    MacroTargetSchema,
    NutrientIndicatorSchema,
    PeriodLogResponse,
    PhasePhysiologySchema,
    PhaseWindowSchema,
)


def parse_iso_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def compute_user_cycle_status(
    profile: dict[str, Any],
    period_rows: list[dict[str, Any]],
    today: date | None = None,
) -> CycleStatus:
    starts = [d for r in period_rows if (d := parse_iso_date(r.get("start_date"))) is not None]
    return calculate_cycle_status(
        period_starts=starts,
        default_cycle_length=int(profile.get("default_cycle_length", 28)),
        default_period_length=int(profile.get("default_period_length", 5)),
        today=today,
    )


def serialize_period_log(row: dict[str, Any]) -> PeriodLogResponse:
    start = parse_iso_date(row["start_date"])
    end = parse_iso_date(row.get("end_date"))
    duration = (end - start).days + 1 if (start and end and end >= start) else None
    return PeriodLogResponse(
        id=str(row["id"]),
        start_date=start,  # type: ignore[arg-type]
        end_date=end,
        flow_intensity=row.get("flow_intensity", "moderate"),
        notes=row.get("notes"),
        duration_days=duration,
    )


def serialize_cycle_status(status: CycleStatus) -> CycleStatusResponse:
    return CycleStatusResponse(
        has_period_data=status.has_period_data,
        is_estimate=status.is_estimate,
        cycle_day=status.cycle_day,
        effective_cycle_length=status.effective_cycle_length,
        period_length=status.period_length,
        phase_key=status.phase_key,
        phase_name=status.phase.name,
        phase_color=status.phase.color,
        hormones=list(status.phase.hormones),
        phase_windows=[
            PhaseWindowSchema(
                key=w.key,
                name=w.name,
                start_day=w.start_day,
                end_day=w.end_day,
                length=w.length,
                color=w.color,
            )
            for w in status.phase_windows
        ],
        last_period_date=status.last_period_date,
        projected_cycle_start=status.projected_cycle_start,
        estimated_next_period=status.estimated_next_period,
        days_until_next_period=status.days_until_next_period,
        estimated_ovulation_date=status.estimated_ovulation_date,
        is_projected_forward=status.is_projected_forward,
        cycles_elapsed_since_last_log=status.cycles_elapsed_since_last_log,
        history=CycleHistorySummarySchema(
            total_periods_logged=status.history.total_periods_logged,
            observed_cycle_lengths=list(status.history.observed_cycle_lengths),
            average_cycle_length=status.history.average_cycle_length,
            effective_cycle_length=status.history.effective_cycle_length,
            variability_days=status.history.variability_days,
            regularity_status=status.history.regularity_status,
            prediction_window_plus_minus_days=status.history.prediction_window_plus_minus_days,
            uncertainty_message=status.history.uncertainty_message,
        ),
        disclaimer=status.disclaimer,
    )


def serialize_phase_physiology(
    phase: PhaseReference,
    profile: dict[str, Any] | None = None,
) -> PhasePhysiologySchema:
    prof = profile or {}
    base_bmr, bmr_source = estimate_reference_bmr(
        age_years=prof.get("age_years"),
        height_cm=prof.get("height_cm"),
        weight_kg=prof.get("weight_kg"),
    )
    return PhasePhysiologySchema(
        key=phase.key,
        name=phase.name,
        color=phase.color,
        hormones=list(phase.hormones),
        foods=[FoodSuggestionSchema(emoji=f.emoji, name=f.name, reason=f.reason) for f in phase.foods],
        base_bmr_kcal=base_bmr,
        bmr_source_label=bmr_source,
        bmr_shift_kcal=phase.bmr_shift_kcal,
        estimated_total_kcal=base_bmr + phase.bmr_shift_kcal,
        bmr_explanation=phase.bmr_explanation,
        macros=[
            MacroTargetSchema(name=name.title(), percent=target.percent, grams=target.grams)
            for name, target in phase.macros.items()
        ],
        nutrients=[
            NutrientIndicatorSchema(
                name=n.name,
                level_pct=n.level_pct,
                color=n.color,
                status_label=n.status_label,
                food_sources=n.food_sources,
            )
            for n in phase.nutrients
        ],
        insulin_meter_pos=phase.insulin_meter_pos,
        insulin_description=phase.insulin_description,
        glycemic_foods=[
            GlycemicFoodSchema(name=g.name, glycemic_tier=g.glycemic_tier)
            for g in phase.glycemic_foods
        ],
        hepatic_clearance_pct=phase.hepatic_clearance_pct,
        hepatic_clearance_description=phase.hepatic_clearance_description,
        hepatic_support_foods=list(phase.hepatic_support_foods),
        is_illustrative_indicator=True,
    )
