"""Baseline regression tests & improved scientific cycle-engine tests.

Follows Phase 6 scientific integrity protocol:
1. Verify baseline 28-day behaviour matches original PeriodBio logic exactly.
2. Verify improved forward-projection, ~14-day luteal scaling for 21-45 day
   cycles, irregularity detection, uncertainty messaging, and non-diagnostic
   framing.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.domain.cycle_engine import (
    analyze_cycle_history,
    calculate_cycle_status,
    compute_phase_windows,
    generate_calendar_month,
    legacy_cycle_position,
)
from app.domain.physiology_data import (
    BASE_REFERENCE_KCAL,
    PHASE_ORDER,
    PHASE_REFERENCES,
    SYMPTOM_CATALOG,
    estimate_reference_bmr,
)


# ── 1. BASELINE 28-DAY BEHAVIOUR PRESERVATION ─────────────────────────────────


@pytest.mark.parametrize(
    ("elapsed", "expected_day", "expected_phase"),
    [
        (0, 1, "menstrual"),
        (4, 5, "menstrual"),
        (5, 6, "follicular"),
        (12, 13, "follicular"),
        (13, 14, "ovulation"),
        (15, 16, "ovulation"),
        (16, 17, "luteal"),
        (27, 28, "luteal"),
        (28, 1, "menstrual"),  # wrap-around after 28 days
    ],
)
def test_baseline_28_day_parity_between_legacy_and_improved(
    elapsed: int, expected_day: int, expected_phase: str
) -> None:
    start = date(2026, 3, 1)
    today = start + timedelta(days=elapsed)

    legacy_day, legacy_phase, legacy_last = legacy_cycle_position([start], 28, today=today)
    improved = calculate_cycle_status([start], default_cycle_length=28, default_period_length=5, today=today)

    assert legacy_day == expected_day
    assert legacy_phase.key == expected_phase
    assert legacy_last == start

    assert improved.cycle_day == legacy_day
    assert improved.phase_key == legacy_phase.key
    assert improved.last_period_date == legacy_last
    assert improved.is_estimate is True


def test_legacy_and_improved_ignore_future_dates() -> None:
    today = date(2026, 5, 10)
    future = date(2026, 5, 25)
    legacy_day, legacy_phase, legacy_last = legacy_cycle_position([future], 28, today=today)
    improved = calculate_cycle_status([future], default_cycle_length=28, today=today)

    assert legacy_day == 1
    assert legacy_phase.key == "menstrual"
    assert legacy_last is None
    assert improved.has_period_data is False
    assert improved.estimated_next_period is None


# ── 2. VARIABLE CYCLE-LENGTH PHASE SCALING (21..45 DAYS) ──────────────────────


@pytest.mark.parametrize("cycle_length", range(21, 46))
@pytest.mark.parametrize("period_length", [3, 5, 7])
def test_phase_windows_contiguous_and_complete_for_all_valid_cycles(
    cycle_length: int, period_length: int
) -> None:
    windows = compute_phase_windows(cycle_length=cycle_length, period_length=period_length)
    assert [w.key for w in windows] == list(PHASE_ORDER)
    assert windows[0].start_day == 1
    assert windows[-1].end_day == cycle_length

    covered: list[int] = []
    for idx, win in enumerate(windows):
        assert win.start_day <= win.end_day
        if idx > 0:
            assert win.start_day == windows[idx - 1].end_day + 1
        covered.extend(range(win.start_day, win.end_day + 1))

    assert covered == list(range(1, cycle_length + 1))


def test_variable_cycle_uses_approx_14_day_luteal_anchor() -> None:
    # 35-day cycle -> estimated ovulation starts at day 35 - 14 = 21
    w35 = {w.key: w for w in compute_phase_windows(cycle_length=35, period_length=5)}
    assert (w35["menstrual"].start_day, w35["menstrual"].end_day) == (1, 5)
    assert (w35["follicular"].start_day, w35["follicular"].end_day) == (6, 20)
    assert (w35["ovulation"].start_day, w35["ovulation"].end_day) == (21, 23)
    assert (w35["luteal"].start_day, w35["luteal"].end_day) == (24, 35)
    # 14 days from ovulation day (21) to end of cycle (35)
    assert 35 - w35["ovulation"].start_day == 14

    # 21-day cycle -> ovulation anchored at day 7 (14 days before day 21)
    w21 = {w.key: w for w in compute_phase_windows(cycle_length=21, period_length=5)}
    assert (w21["menstrual"].start_day, w21["menstrual"].end_day) == (1, 5)
    assert (w21["follicular"].start_day, w21["follicular"].end_day) == (6, 6)
    assert (w21["ovulation"].start_day, w21["ovulation"].end_day) == (7, 9)
    assert (w21["luteal"].start_day, w21["luteal"].end_day) == (10, 21)

    # 45-day cycle -> ovulation anchored at day 31
    w45 = {w.key: w for w in compute_phase_windows(cycle_length=45, period_length=5)}
    assert w45["ovulation"].start_day == 31
    assert w45["luteal"].end_day == 45


# ── 3. FORWARD-PROJECTED NEXT PERIOD (FIXES PAST-DATE BUG) ────────────────────


def test_next_period_is_always_in_future_even_when_multiple_cycles_elapsed() -> None:
    # Last logged period was 60 days ago on a 28-day cycle (2 full cycles + 4 days elapsed)
    last_logged = date(2026, 1, 1)
    today = last_logged + timedelta(days=60)  # 2026-03-02

    status = calculate_cycle_status([last_logged], default_cycle_length=28, today=today)
    assert status.cycles_elapsed_since_last_log == 2
    assert status.is_projected_forward is True
    assert status.cycle_day == (60 % 28) + 1  # Day 5
    assert status.estimated_next_period is not None
    assert status.estimated_next_period > today
    assert status.days_until_next_period == (status.estimated_next_period - today).days
    assert status.days_until_next_period == 24
    assert "projected forward" in status.history.uncertainty_message.lower()


def test_next_period_within_current_cycle() -> None:
    last_logged = date(2026, 4, 1)
    today = date(2026, 4, 10)  # Day 10
    status = calculate_cycle_status([last_logged], default_cycle_length=28, today=today)

    assert status.is_projected_forward is False
    assert status.cycle_day == 10
    assert status.phase_key == "follicular"
    assert status.estimated_next_period == date(2026, 4, 29)
    assert status.days_until_next_period == 19


# ── 4. REGULARITY & UNCERTAINTY MESSAGING ─────────────────────────────────────


def test_regular_cycle_history_computes_average_and_narrow_window() -> None:
    starts = [
        date(2026, 1, 1),
        date(2026, 1, 30),  # 29d
        date(2026, 2, 27),  # 28d
        date(2026, 3, 28),  # 29d
    ]
    analysis = analyze_cycle_history(starts, default_cycle_length=28, today=date(2026, 4, 5))
    assert analysis.observed_cycle_lengths == (29, 28, 29)
    assert analysis.average_cycle_length == 28.7
    assert analysis.effective_cycle_length == 29
    assert analysis.variability_days == 1
    assert analysis.regularity_status == "regular"
    assert analysis.prediction_window_plus_minus_days == 2


def test_irregular_cycle_history_flags_uncertainty_and_wider_window() -> None:
    starts = [
        date(2026, 1, 1),
        date(2026, 1, 24),  # 23d
        date(2026, 3, 5),   # 40d -> variability 17d & >38d
        date(2026, 4, 2),   # 28d
    ]
    analysis = analyze_cycle_history(starts, default_cycle_length=28, today=date(2026, 4, 10))
    assert analysis.regularity_status == "irregular"
    assert analysis.variability_days == 17
    assert analysis.prediction_window_plus_minus_days >= 4
    assert "irregular" in analysis.uncertainty_message.lower()
    assert "clinician" in analysis.uncertainty_message.lower() or "healthcare" in analysis.uncertainty_message.lower()


def test_calendar_month_projection_marks_logged_and_predicted_days() -> None:
    spans = [(date(2026, 4, 1), date(2026, 4, 5))]
    cal = generate_calendar_month(
        spans, default_cycle_length=28, default_period_length=5, year=2026, month=4, today=date(2026, 4, 10)
    )
    assert len(cal) == 30
    by_day = {d.day_date: d for d in cal}
    assert by_day[date(2026, 4, 1)].is_logged_period is True
    assert by_day[date(2026, 4, 5)].is_logged_period is True
    assert by_day[date(2026, 4, 6)].is_logged_period is False
    assert by_day[date(2026, 4, 10)].is_today is True
    # Next predicted period begins April 29 (day 1 of next cycle)
    assert by_day[date(2026, 4, 29)].is_predicted_period is True
    assert by_day[date(2026, 4, 30)].is_predicted_period is True


# ── 5. SCIENTIFIC INTEGRITY OF PHYSIOLOGY DATA ────────────────────────────────


def test_physiology_data_completeness_and_no_unsupported_claims() -> None:
    assert len(PHASE_REFERENCES) == 4
    assert len(SYMPTOM_CATALOG) == 10
    for key in PHASE_ORDER:
        ref = PHASE_REFERENCES[key]
        assert len(ref.foods) == 5
        assert len(ref.nutrients) == 4
        assert len(ref.glycemic_foods) >= 4
        assert len(ref.hepatic_support_foods) >= 3
        combined_text = (
            ref.bmr_explanation
            + " "
            + ref.insulin_description
            + " "
            + ref.hepatic_clearance_description
            + " "
            + ref.learn_biology
            + " "
            + ref.learn_tip
        ).lower()
        assert "detox excess" not in combined_text
        assert "immune system is slightly suppressed" not in combined_text

    # Default BMR falls back cleanly to original 1700 kcal reference
    base, source = estimate_reference_bmr()
    assert base == BASE_REFERENCE_KCAL
    assert "1,700" in source

    # Optional Mifflin-St Jeor estimate when valid biometrics provided
    personal, p_source = estimate_reference_bmr(age_years=26, height_cm=162.0, weight_kg=58.0)
    assert personal == round(10 * 58.0 + 6.25 * 162.0 - 5 * 26 - 161)
    assert "mifflin" in p_source.lower()
