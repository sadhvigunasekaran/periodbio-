"""Pure, deterministic menstrual cycle calculation engine.

Scientific & algorithmic integrity:
1. `legacy_cycle_position` preserves the exact baseline calculation from the
   Streamlit/original PeriodBio applications for regression verification.
2. `compute_phase_windows` preserves the exact 28-day phase boundaries
   (Menstrual 1-5, Follicular 6-13, Ovulation 14-16, Luteal 17-28) when
   `cycle_length == 28` and `period_length == 5`, while generalizing cleanly to
   variable cycle lengths (21-45 days) using an approximately 14-day luteal
   phase estimate.
3. `calculate_cycle_status` fixes the past-date next-period bug by projecting
   forward when more than one cycle has elapsed since the last logged period,
   and surfaces explicit uncertainty & irregularity messaging.
"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.domain.physiology_data import (
    CYCLE_ESTIMATE_DISCLAIMER,
    PHASE_REFERENCES,
    PhaseKey,
    PhaseReference,
)

MIN_CYCLE_LENGTH = 21
MAX_CYCLE_LENGTH = 45
DEFAULT_CYCLE_LENGTH = 28
MIN_PERIOD_LENGTH = 2
MAX_PERIOD_LENGTH = 10
DEFAULT_PERIOD_LENGTH = 5
ESTIMATED_LUTEAL_DAYS = 14

# Physiological interval bounds for including consecutive period starts in averaging.
MIN_OBSERVED_INTERVAL = 15
MAX_OBSERVED_INTERVAL = 90
REGULAR_MAX_VARIATION_DAYS = 7
FIGO_NORMAL_MIN_CYCLE = 21
FIGO_NORMAL_MAX_CYCLE = 38


@dataclass(frozen=True)
class PhaseWindow:
    key: PhaseKey
    name: str
    start_day: int
    end_day: int
    color: str

    @property
    def length(self) -> int:
        return self.end_day - self.start_day + 1


@dataclass(frozen=True)
class CycleHistoryAnalysis:
    total_periods_logged: int
    observed_cycle_lengths: tuple[int, ...]
    average_cycle_length: float | None
    effective_cycle_length: int
    variability_days: int | None
    regularity_status: Literal["insufficient_data", "regular", "irregular"]
    prediction_window_plus_minus_days: int
    uncertainty_message: str


@dataclass(frozen=True)
class CycleStatus:
    has_period_data: bool
    is_estimate: bool
    cycle_day: int
    effective_cycle_length: int
    period_length: int
    phase_key: PhaseKey
    phase: PhaseReference
    phase_windows: tuple[PhaseWindow, ...]
    last_period_date: date | None
    projected_cycle_start: date | None
    estimated_next_period: date | None
    days_until_next_period: int | None
    estimated_ovulation_date: date | None
    is_projected_forward: bool
    cycles_elapsed_since_last_log: int
    history: CycleHistoryAnalysis
    disclaimer: str


@dataclass(frozen=True)
class CalendarDayInfo:
    day_date: date
    cycle_day: int | None
    phase_key: PhaseKey | None
    phase_color: str | None
    is_logged_period: bool
    is_predicted_period: bool
    is_estimated_ovulation: bool
    is_today: bool


def legacy_cycle_position(
    periods: list[date],
    cycle_length: int,
    today: date | None = None,
) -> tuple[int, PhaseReference, date | None]:
    """Exact baseline port of Project B's `cycle_position` (28-day fixed windows).

    Retained for regression tests comparing legacy vs improved calculations.
    """
    today = today or date.today()
    past = [d for d in periods if d <= today]
    if not past:
        return 1, PHASE_REFERENCES["menstrual"], None
    last = max(past)
    day = ((today - last).days % max(1, cycle_length)) + 1
    for key in ("menstrual", "follicular", "ovulation", "luteal"):
        ref = PHASE_REFERENCES[key]
        if ref.default_days[0] <= day <= ref.default_days[1]:
            return day, ref, last
    return day, PHASE_REFERENCES["luteal"], last


def clamp_cycle_length(cycle_length: int) -> int:
    return max(MIN_CYCLE_LENGTH, min(MAX_CYCLE_LENGTH, int(cycle_length)))


def clamp_period_length(period_length: int) -> int:
    return max(MIN_PERIOD_LENGTH, min(MAX_PERIOD_LENGTH, int(period_length)))


def compute_phase_windows(
    cycle_length: int = DEFAULT_CYCLE_LENGTH,
    period_length: int = DEFAULT_PERIOD_LENGTH,
) -> tuple[PhaseWindow, ...]:
    """Compute contiguous phase day ranges covering days 1..cycle_length.

    Preserves the exact original 28-day PeriodBio windows when cycle_length=28
    and period_length=5:
      - Menstrual:  days 1-5
      - Follicular: days 6-13
      - Ovulation:  days 14-16  (anchored at estimated ovulation day = 28 - 14 = 14)
      - Luteal:     days 17-28

    For variable cycle lengths (21-45 days), anchors the estimated ovulation
    window start at `cycle_length - 14` (the physiological ~14-day luteal
    estimate), safely clamped so all 4 phases remain valid and non-overlapping.
    """
    c_len = clamp_cycle_length(cycle_length)
    p_len = clamp_period_length(period_length)

    # Ensure room for at least 1 follicular day, 3 ovulation days, and post-ovulatory luteal days.
    max_menstrual_end = min(p_len, c_len - 6)
    menstrual_end = max(MIN_PERIOD_LENGTH, max_menstrual_end)

    # Estimated ovulation day anchored ~14 days before next period.
    est_ov_start = c_len - ESTIMATED_LUTEAL_DAYS
    # Guarantee at least 1 follicular day after menstrual_end and room for a 3-day window + luteal days.
    ov_start = max(menstrual_end + 2, min(est_ov_start, c_len - 4))
    ov_end = min(ov_start + 2, c_len - 2)

    follicular_start = menstrual_end + 1
    follicular_end = ov_start - 1
    luteal_start = ov_end + 1
    luteal_end = c_len

    return (
        PhaseWindow("menstrual", "Menstrual", 1, menstrual_end, PHASE_REFERENCES["menstrual"].color),
        PhaseWindow("follicular", "Follicular", follicular_start, follicular_end, PHASE_REFERENCES["follicular"].color),
        PhaseWindow("ovulation", "Ovulation", ov_start, ov_end, PHASE_REFERENCES["ovulation"].color),
        PhaseWindow("luteal", "Luteal", luteal_start, luteal_end, PHASE_REFERENCES["luteal"].color),
    )


def analyze_cycle_history(
    period_starts: list[date],
    default_cycle_length: int = DEFAULT_CYCLE_LENGTH,
    today: date | None = None,
) -> CycleHistoryAnalysis:
    """Analyze historical period start dates to compute average cycle length and variability."""
    today = today or date.today()
    fallback_len = clamp_cycle_length(default_cycle_length)
    unique_past = sorted({d for d in period_starts if d <= today})

    if len(unique_past) < 2:
        return CycleHistoryAnalysis(
            total_periods_logged=len(unique_past),
            observed_cycle_lengths=(),
            average_cycle_length=None,
            effective_cycle_length=fallback_len,
            variability_days=None,
            regularity_status="insufficient_data",
            prediction_window_plus_minus_days=3,
            uncertainty_message=(
                f"Estimates currently use your {fallback_len}-day cycle setting because fewer than "
                "two consecutive cycles are logged. Predictions refine as you log more periods."
            ),
        )

    raw_intervals = [
        (unique_past[i] - unique_past[i - 1]).days for i in range(1, len(unique_past))
    ]
    valid_intervals = [
        days for days in raw_intervals if MIN_OBSERVED_INTERVAL <= days <= MAX_OBSERVED_INTERVAL
    ]

    if not valid_intervals:
        return CycleHistoryAnalysis(
            total_periods_logged=len(unique_past),
            observed_cycle_lengths=(),
            average_cycle_length=None,
            effective_cycle_length=fallback_len,
            variability_days=None,
            regularity_status="insufficient_data",
            prediction_window_plus_minus_days=4,
            uncertainty_message=(
                "Logged dates appear to have long gaps between entries, so your saved "
                f"{fallback_len}-day setting is used for estimates. Logging consecutive periods "
                "will improve prediction accuracy."
            ),
        )

    recent = valid_intervals[-6:]
    avg_len = round(sum(recent) / len(recent), 1)
    effective_len = clamp_cycle_length(round(avg_len))
    variability = max(recent) - min(recent) if len(recent) >= 2 else 0

    outside_typical = any(
        d < FIGO_NORMAL_MIN_CYCLE or d > FIGO_NORMAL_MAX_CYCLE for d in recent
    )

    if len(recent) < 2:
        if outside_typical:
            return CycleHistoryAnalysis(
                total_periods_logged=len(unique_past),
                observed_cycle_lengths=tuple(recent),
                average_cycle_length=avg_len,
                effective_cycle_length=effective_len,
                variability_days=0,
                regularity_status="irregular",
                prediction_window_plus_minus_days=5,
                uncertainty_message=(
                    f"Your most recent observed cycle ({recent[0]} days) falls outside the typical "
                    "21–38 day range. Calendar estimates carry wider uncertainty (±5 days); consider "
                    "discussing persistently unusual cycle lengths with a healthcare professional."
                ),
            )
        return CycleHistoryAnalysis(
            total_periods_logged=len(unique_past),
            observed_cycle_lengths=tuple(recent),
            average_cycle_length=avg_len,
            effective_cycle_length=effective_len,
            variability_days=0,
            regularity_status="insufficient_data",
            prediction_window_plus_minus_days=3,
            uncertainty_message=(
                f"Based on 1 completed cycle ({recent[0]} days). Log one or more additional "
                "cycles to measure cycle regularity and narrow the ±3 day estimate window."
            ),
        )

    if variability > REGULAR_MAX_VARIATION_DAYS or outside_typical:
        plus_minus = min(7, max(4, round(variability / 2)))
        return CycleHistoryAnalysis(
            total_periods_logged=len(unique_past),
            observed_cycle_lengths=tuple(recent),
            average_cycle_length=avg_len,
            effective_cycle_length=effective_len,
            variability_days=variability,
            regularity_status="irregular",
            prediction_window_plus_minus_days=plus_minus,
            uncertainty_message=(
                f"Your recent cycles varied by {variability} days (average ~{avg_len} days). "
                f"Irregular cycles reduce calendar prediction accuracy (estimated ±{plus_minus} days); "
                "treat phase and period dates as rough estimates and consult a clinician if irregularity "
                "is new or persistent."
            ),
        )

    plus_minus = 2 if variability <= 3 else 3
    return CycleHistoryAnalysis(
        total_periods_logged=len(unique_past),
        observed_cycle_lengths=tuple(recent),
        average_cycle_length=avg_len,
        effective_cycle_length=effective_len,
        variability_days=variability,
        regularity_status="regular",
        prediction_window_plus_minus_days=plus_minus,
        uncertainty_message=(
            f"Recent cycles averaged {avg_len} days with {variability}-day variation. "
            f"Predicted dates carry an estimated ±{plus_minus} day window and can still shift "
            "due to stress, illness, sleep, or life changes."
        ),
    )


def calculate_cycle_status(
    period_starts: list[date],
    default_cycle_length: int = DEFAULT_CYCLE_LENGTH,
    default_period_length: int = DEFAULT_PERIOD_LENGTH,
    today: date | None = None,
) -> CycleStatus:
    """Compute current cycle day, estimated phase, and forward-projected next period."""
    today = today or date.today()
    p_len = clamp_period_length(default_period_length)
    history = analyze_cycle_history(period_starts, default_cycle_length, today=today)
    effective_len = history.effective_cycle_length
    windows = compute_phase_windows(effective_len, p_len)

    past = sorted({d for d in period_starts if d <= today})
    if not past:
        return CycleStatus(
            has_period_data=False,
            is_estimate=True,
            cycle_day=1,
            effective_cycle_length=effective_len,
            period_length=p_len,
            phase_key="menstrual",
            phase=PHASE_REFERENCES["menstrual"],
            phase_windows=windows,
            last_period_date=None,
            projected_cycle_start=None,
            estimated_next_period=None,
            days_until_next_period=None,
            estimated_ovulation_date=None,
            is_projected_forward=False,
            cycles_elapsed_since_last_log=0,
            history=history,
            disclaimer=CYCLE_ESTIMATE_DISCLAIMER,
        )

    last_period = past[-1]
    elapsed_days = (today - last_period).days
    cycles_elapsed = elapsed_days // effective_len
    cycle_day = (elapsed_days % effective_len) + 1

    # Forward-projected cycle start ensures next_period is always strictly in the future (> today).
    projected_start = last_period + timedelta(days=cycles_elapsed * effective_len)
    estimated_next = projected_start + timedelta(days=effective_len)
    days_until_next = (estimated_next - today).days

    matched_window = next(
        (w for w in windows if w.start_day <= cycle_day <= w.end_day),
        windows[-1],
    )
    ov_window = next(w for w in windows if w.key == "ovulation")
    estimated_ov_date = projected_start + timedelta(days=ov_window.start_day - 1)

    is_projected = cycles_elapsed >= 1
    if is_projected:
        projected_note = (
            f"Note: Your last logged period was {elapsed_days} days ago "
            f"({last_period.isoformat()}). Because more than one {effective_len}-day cycle "
            "has elapsed without a new entry, today's cycle day and next period are "
            "projected forward — log your latest period to recalibrate."
        )
        history = CycleHistoryAnalysis(
            total_periods_logged=history.total_periods_logged,
            observed_cycle_lengths=history.observed_cycle_lengths,
            average_cycle_length=history.average_cycle_length,
            effective_cycle_length=history.effective_cycle_length,
            variability_days=history.variability_days,
            regularity_status=history.regularity_status,
            prediction_window_plus_minus_days=max(history.prediction_window_plus_minus_days, 4),
            uncertainty_message=projected_note + " " + history.uncertainty_message,
        )

    return CycleStatus(
        has_period_data=True,
        is_estimate=True,
        cycle_day=cycle_day,
        effective_cycle_length=effective_len,
        period_length=p_len,
        phase_key=matched_window.key,
        phase=PHASE_REFERENCES[matched_window.key],
        phase_windows=windows,
        last_period_date=last_period,
        projected_cycle_start=projected_start,
        estimated_next_period=estimated_next,
        days_until_next_period=days_until_next,
        estimated_ovulation_date=estimated_ov_date,
        is_projected_forward=is_projected,
        cycles_elapsed_since_last_log=cycles_elapsed,
        history=history,
        disclaimer=CYCLE_ESTIMATE_DISCLAIMER,
    )


def generate_calendar_month(
    period_spans: list[tuple[date, date | None]],
    default_cycle_length: int = DEFAULT_CYCLE_LENGTH,
    default_period_length: int = DEFAULT_PERIOD_LENGTH,
    year: int | None = None,
    month: int | None = None,
    today: date | None = None,
) -> list[CalendarDayInfo]:
    """Generate day-by-day phase, logged bleeding, and predicted period markers for a month."""
    today = today or date.today()
    year = year or today.year
    month = month or today.month
    _, days_in_month = monthrange(year, month)

    p_len = clamp_period_length(default_period_length)
    starts = sorted({start for start, _ in period_spans})
    status = calculate_cycle_status(starts, default_cycle_length, p_len, today=today)
    effective_len = status.effective_cycle_length
    windows = status.phase_windows
    ov_window = next(w for w in windows if w.key == "ovulation")

    # Build set of explicitly logged bleeding days (using end_date if recorded, else default period length).
    logged_days: set[date] = set()
    for start, end in period_spans:
        actual_end = end if (end is not None and end >= start) else start + timedelta(days=p_len - 1)
        cur = start
        while cur <= actual_end:
            logged_days.add(cur)
            cur += timedelta(days=1)

    results: list[CalendarDayInfo] = []
    anchor = status.last_period_date

    for day_num in range(1, days_in_month + 1):
        d = date(year, month, day_num)
        is_logged = d in logged_days

        if anchor is None:
            results.append(
                CalendarDayInfo(
                    day_date=d,
                    cycle_day=None,
                    phase_key=None,
                    phase_color=None,
                    is_logged_period=is_logged,
                    is_predicted_period=False,
                    is_estimated_ovulation=False,
                    is_today=(d == today),
                )
            )
            continue

        # Find the most recent logged period start <= d; if d is before all logs, project backward from earliest start.
        prior_starts = [s for s in starts if s <= d]
        ref_start = prior_starts[-1] if prior_starts else starts[0]
        diff = (d - ref_start).days
        c_day = (diff % effective_len) + 1
        win = next((w for w in windows if w.start_day <= c_day <= w.end_day), windows[-1])

        is_future_or_projected = d > today or (
            status.projected_cycle_start is not None and d >= status.projected_cycle_start and not is_logged
        )
        is_predicted = (not is_logged) and is_future_or_projected and (win.key == "menstrual")
        is_ov = ov_window.start_day <= c_day <= ov_window.end_day

        results.append(
            CalendarDayInfo(
                day_date=d,
                cycle_day=c_day,
                phase_key=win.key,
                phase_color=win.color,
                is_logged_period=is_logged,
                is_predicted_period=is_predicted,
                is_estimated_ovulation=is_ov,
                is_today=(d == today),
            )
        )

    return results
