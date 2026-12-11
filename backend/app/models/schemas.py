"""Pydantic v2 request and response schemas for PeriodBio API."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.physiology_data import PhaseKey

FlowIntensity = Literal["spotting", "light", "moderate", "heavy"]
DietaryPreference = Literal[
    "indian_balanced", "vegetarian", "vegan", "eggetarian", "pescatarian", "general"
]
UnitSystem = Literal["metric", "imperial"]
ContextType = Literal["chat", "daily_insight", "symptom_advice"]


# ── PROFILE & PREFERENCES ────────────────────────────────────────────────────


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    default_cycle_length: int | None = Field(default=None, ge=21, le=45)
    default_period_length: int | None = Field(default=None, ge=2, le=10)
    age_years: int | None = Field(default=None, ge=13, le=100)
    height_cm: float | None = Field(default=None, ge=100.0, le=230.0)
    weight_kg: float | None = Field(default=None, ge=30.0, le=250.0)


class PreferencesUpdate(BaseModel):
    dietary_preference: DietaryPreference | None = None
    unit_system: UnitSystem | None = None
    show_scientific_disclaimers: bool | None = None
    cycle_reminders_enabled: bool | None = None


class UserPreferencesResponse(BaseModel):
    dietary_preference: DietaryPreference = "indian_balanced"
    unit_system: UnitSystem = "metric"
    show_scientific_disclaimers: bool = True
    cycle_reminders_enabled: bool = False


class ProfileResponse(BaseModel):
    id: str
    email: str = ""
    full_name: str
    default_cycle_length: int
    default_period_length: int
    age_years: int | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    preferences: UserPreferencesResponse


# ── PERIODS & CYCLE TRACKING ─────────────────────────────────────────────────


class PeriodLogCreate(BaseModel):
    start_date: date
    end_date: date | None = None
    flow_intensity: FlowIntensity = "moderate"
    notes: str | None = Field(default=None, max_length=500)
    cycle_length_override: int | None = Field(default=None, ge=21, le=45)

    @field_validator("start_date")
    @classmethod
    def start_not_far_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("Period start date cannot be in the future.")
        return value

    @model_validator(mode="after")
    def validate_date_order(self) -> PeriodLogCreate:
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("Period end date cannot be earlier than start date.")
        return self


class PeriodLogUpdate(BaseModel):
    end_date: date | None = None
    flow_intensity: FlowIntensity | None = None
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("end_date")
    @classmethod
    def end_not_in_future(cls, value: date | None) -> date | None:
        if value is not None and value > date.today():
            raise ValueError("Period end date cannot be in the future.")
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> PeriodLogUpdate:
        if not self.model_fields_set:
            raise ValueError(
                "Provide at least one field to update (end_date, flow_intensity, or notes)."
            )
        return self


class PeriodLogResponse(BaseModel):
    id: str
    start_date: date
    end_date: date | None = None
    flow_intensity: FlowIntensity = "moderate"
    notes: str | None = None
    duration_days: int | None = None


class PhaseWindowSchema(BaseModel):
    key: PhaseKey
    name: str
    start_day: int
    end_day: int
    length: int
    color: str


class CycleHistorySummarySchema(BaseModel):
    total_periods_logged: int
    observed_cycle_lengths: list[int]
    average_cycle_length: float | None
    effective_cycle_length: int
    variability_days: int | None
    regularity_status: Literal["insufficient_data", "regular", "irregular"]
    prediction_window_plus_minus_days: int
    uncertainty_message: str


class CycleStatusResponse(BaseModel):
    has_period_data: bool
    is_estimate: bool = True
    cycle_day: int
    effective_cycle_length: int
    period_length: int
    phase_key: PhaseKey
    phase_name: str
    phase_color: str
    hormones: list[str]
    phase_windows: list[PhaseWindowSchema]
    last_period_date: date | None
    projected_cycle_start: date | None
    estimated_next_period: date | None
    days_until_next_period: int | None
    estimated_ovulation_date: date | None
    is_projected_forward: bool
    cycles_elapsed_since_last_log: int
    history: CycleHistorySummarySchema
    disclaimer: str


class CalendarDaySchema(BaseModel):
    day_date: date
    cycle_day: int | None
    phase_key: PhaseKey | None
    phase_color: str | None
    is_logged_period: bool
    is_predicted_period: bool
    is_estimated_ovulation: bool
    is_today: bool


class CalendarMonthResponse(BaseModel):
    year: int
    month: int
    is_estimate: bool = True
    days: list[CalendarDaySchema]
    disclaimer: str


# ── SYMPTOM TRACKING & ANALYTICS ─────────────────────────────────────────────


class SymptomLogCreate(BaseModel):
    log_date: date = Field(default_factory=date.today)
    symptoms: list[str] = Field(default_factory=list, max_length=20)
    mood: int = Field(default=5, ge=1, le=10)
    energy: int = Field(default=5, ge=1, le=10)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("log_date")
    @classmethod
    def log_date_not_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("Symptom log date cannot be in the future.")
        return value

    @field_validator("symptoms")
    @classmethod
    def clean_symptoms(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in values:
            text = item.strip()
            if text and text not in cleaned:
                cleaned.append(text)
        return cleaned


class SymptomLogResponse(BaseModel):
    id: str
    log_date: date
    symptoms: list[str]
    mood: int
    energy: int
    notes: str | None = None
    cycle_day_snapshot: int | None = None
    phase_snapshot: PhaseKey | None = None
    logged_at: datetime | None = None


class SymptomFrequencyItem(BaseModel):
    symptom: str
    count: int
    phases: dict[str, int]


class PhaseMoodEnergyAvg(BaseModel):
    phase: PhaseKey
    entries: int
    avg_mood: float
    avg_energy: float


class SymptomAnalyticsResponse(BaseModel):
    total_logs: int
    top_symptoms: list[SymptomFrequencyItem]
    by_phase: list[PhaseMoodEnergyAvg]
    recent_trend: list[dict[str, Any]]


# ── INSIGHTS & NUTRITION ─────────────────────────────────────────────────────


class FoodSuggestionSchema(BaseModel):
    emoji: str
    name: str
    reason: str


class MacroTargetSchema(BaseModel):
    name: str
    percent: int
    grams: int


class NutrientIndicatorSchema(BaseModel):
    name: str
    level_pct: int
    color: str
    status_label: str
    food_sources: str


class GlycemicFoodSchema(BaseModel):
    name: str
    glycemic_tier: Literal["low", "high"]


class PhasePhysiologySchema(BaseModel):
    key: PhaseKey
    name: str
    color: str
    hormones: list[str]
    foods: list[FoodSuggestionSchema]
    base_bmr_kcal: int
    bmr_source_label: str
    bmr_shift_kcal: int
    estimated_total_kcal: int
    bmr_explanation: str
    macros: list[MacroTargetSchema]
    nutrients: list[NutrientIndicatorSchema]
    insulin_meter_pos: int
    insulin_description: str
    glycemic_foods: list[GlycemicFoodSchema]
    hepatic_clearance_pct: int
    hepatic_clearance_description: str
    hepatic_support_foods: list[str]
    is_illustrative_indicator: bool = True


class DailyInsightsResponse(BaseModel):
    cycle: CycleStatusResponse
    physiology: PhasePhysiologySchema
    educational_disclaimer: str
    medical_disclaimer: str


class LearnPhaseSchema(BaseModel):
    key: PhaseKey
    name: str
    color: str
    biology: str
    practical_tip: str
    default_day_range: str


# ── BIOPULSE AI ──────────────────────────────────────────────────────────────


class SymptomAdviceRequest(BaseModel):
    symptoms: list[str] = Field(..., min_length=1, max_length=20)
    mood: int = Field(default=5, ge=1, le=10)
    energy: int = Field(default=5, ge=1, le=10)


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)
    conversation_id: str | None = None


class AIMessageSchema(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    model_used: str | None = None
    created_at: datetime | None = None


class ConversationSummarySchema(BaseModel):
    id: str
    title: str
    context_type: ContextType
    updated_at: datetime | None = None


class ConversationDetailSchema(ConversationSummarySchema):
    messages: list[AIMessageSchema]


class BioPulseReplyResponse(BaseModel):
    ok: bool
    reply: str
    model_used: str
    finish_reason: str | None = None
    fallback_used: bool = False
    error_code: str | None = None
    conversation_id: str | None = None
    disclaimer: str
