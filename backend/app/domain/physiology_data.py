"""Educational physiology, nutrition, symptom, and learning reference data.

Scientific integrity note:
- Phase-linked hormone summaries and educational descriptions reflect general
  textbook menstrual-cycle physiology (established educational knowledge).
- Metabolic calorie shifts, micronutrient tank percentages, insulin sensitivity
  meter positions, and hepatic estrogen-clearance indicators are preserved from
  the original PeriodBio interface as illustrative educational indicators, NOT
  measured personal biomarkers or clinical prescriptions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

PhaseKey = Literal["menstrual", "follicular", "ovulation", "luteal"]

BASE_REFERENCE_KCAL = 1700

CYCLE_ESTIMATE_DISCLAIMER = (
    "Cycle day, phase windows, and predicted period dates are calendar-based "
    "estimates derived from your logged dates. They are not diagnostic, medical, "
    "fertility, or contraception guidance."
)

EDUCATIONAL_INDICATOR_DISCLAIMER = (
    "Phase-linked metabolic shifts, micronutrient gauges, glycemic indicators, "
    "and hepatic clearance indicators are illustrative educational references "
    "carried forward from PeriodBio — not measured individual biomarkers or "
    "clinical prescriptions."
)

MEDICAL_DISCLAIMER = (
    "PeriodBio provides cycle tracking and general wellness information only. "
    "It does not diagnose, treat, or replace advice from a qualified healthcare "
    "professional. Seek medical care for severe, sudden, or persistent symptoms."
)


@dataclass(frozen=True)
class FoodSuggestion:
    emoji: str
    name: str
    reason: str


@dataclass(frozen=True)
class MacroTarget:
    percent: int
    grams: int


@dataclass(frozen=True)
class NutrientIndicator:
    name: str
    level_pct: int
    color: str
    food_sources: str

    @property
    def status_label(self) -> str:
        if self.level_pct < 40:
            return "Focus — replenish"
        if self.level_pct < 60:
            return "Moderate priority"
        return "Maintained focus"


@dataclass(frozen=True)
class GlycemicFoodExample:
    name: str
    glycemic_tier: Literal["low", "high"]


@dataclass(frozen=True)
class PhaseReference:
    key: PhaseKey
    name: str
    default_days: tuple[int, int]
    color: str
    hormones: tuple[str, ...]
    foods: tuple[FoodSuggestion, ...]
    bmr_shift_kcal: int
    bmr_explanation: str
    macros: dict[str, MacroTarget]
    nutrients: tuple[NutrientIndicator, ...]
    insulin_meter_pos: int
    insulin_description: str
    glycemic_foods: tuple[GlycemicFoodExample, ...]
    hepatic_clearance_pct: int
    hepatic_clearance_description: str
    hepatic_support_foods: tuple[str, ...]
    learn_biology: str
    learn_tip: str


PHASE_REFERENCES: dict[PhaseKey, PhaseReference] = {
    "menstrual": PhaseReference(
        key="menstrual",
        name="Menstrual",
        default_days=(1, 5),
        color="#c04070",
        hormones=("Oestrogen ↓", "Progesterone ↓", "Prostaglandins active"),
        foods=(
            FoodSuggestion("🍫", "Dark Chocolate", "Magnesium-rich comfort food"),
            FoodSuggestion("🫚", "Sesame (Til)", "Plant iron & calcium source"),
            FoodSuggestion("🥬", "Spinach (Palak)", "Iron and folate support"),
            FoodSuggestion("🧃", "Jaggery (Gur)", "Traditional iron-containing sweetener"),
            FoodSuggestion("🍵", "Ginger Tea", "Warming anti-inflammatory herbal drink"),
        ),
        bmr_shift_kcal=0,
        bmr_explanation=(
            "Reference baseline energy level (0 kcal illustrative phase shift). "
            "During menstruation, iron-rich foods paired with vitamin C can help "
            "support dietary iron intake as bleeding occurs."
        ),
        macros={
            "carbs": MacroTarget(percent=50, grams=200),
            "protein": MacroTarget(percent=25, grams=80),
            "fats": MacroTarget(percent=25, grams=55),
        },
        nutrients=(
            NutrientIndicator("Iron", 30, "#e85a5a", "Sesame + Vitamin C, spinach"),
            NutrientIndicator("Magnesium", 35, "#dc8aee", "Dark chocolate, nuts"),
            NutrientIndicator("Vitamin B6", 60, "#f0b97d", "Banana, chickpeas"),
            NutrientIndicator("Zinc", 55, "#5dcfb8", "Pumpkin seeds, lentils"),
        ),
        insulin_meter_pos=45,
        insulin_description=(
            "Illustrative moderate sensitivity marker. Warm, balanced, easy-to-digest "
            "meals are commonly preferred during early bleeding days; actual glucose "
            "response varies individually."
        ),
        glycemic_foods=(
            GlycemicFoodExample("Khichdi", "low"),
            GlycemicFoodExample("Moong dal", "low"),
            GlycemicFoodExample("Banana", "high"),
            GlycemicFoodExample("White rice", "high"),
        ),
        hepatic_clearance_pct=50,
        hepatic_clearance_description=(
            "Oestrogen levels are typically near their cycle low, so hepatic oestrogen "
            "conjugation load is lower. This percentage is an illustrative educational "
            "indicator, not a clinical liver function score."
        ),
        hepatic_support_foods=("Turmeric", "Ginger", "Garlic"),
        learn_biology=(
            "Prostaglandins trigger uterine muscle contractions to shed the endometrial "
            "lining, which can contribute to cramping. Oestrogen and progesterone are at "
            "their lowest levels of the cycle, and menstrual bleeding involves variable "
            "iron loss between individuals."
        ),
        learn_tip=(
            "Prioritise rest, hydration, gentle movement if comfortable, and warmth "
            "(such as a warm compress) for cramps."
        ),
    ),
    "follicular": PhaseReference(
        key="follicular",
        name="Follicular",
        default_days=(6, 13),
        color="#6aaa5e",
        hormones=("FSH active", "Oestrogen ↑"),
        foods=(
            FoodSuggestion("🥚", "Eggs", "Quality protein and choline"),
            FoodSuggestion("🌱", "Sprouts", "Zinc, folate, and plant protein"),
            FoodSuggestion("🍋", "Citrus", "Vitamin C for iron absorption"),
            FoodSuggestion("🌾", "Ragi", "Complex carbohydrates and calcium"),
            FoodSuggestion("🥗", "Salads", "Dietary fibre and micronutrients"),
        ),
        bmr_shift_kcal=0,
        bmr_explanation=(
            "Reference baseline energy level (0 kcal illustrative phase shift). "
            "Rising oestrogen is generally associated with efficient carbohydrate "
            "utilisation in textbook physiology, though individual energy needs vary."
        ),
        macros={
            "carbs": MacroTarget(percent=55, grams=225),
            "protein": MacroTarget(percent=25, grams=80),
            "fats": MacroTarget(percent=20, grams=45),
        },
        nutrients=(
            NutrientIndicator("Iron", 75, "#e85a5a", "Replenishing post-period"),
            NutrientIndicator("Folate", 55, "#dc8aee", "Leafy greens, lentils"),
            NutrientIndicator("Vitamin C", 60, "#f0b97d", "Citrus, bell peppers"),
            NutrientIndicator("Zinc", 65, "#5dcfb8", "Sprouts, pumpkin seeds"),
        ),
        insulin_meter_pos=15,
        insulin_description=(
            "Illustrative higher insulin-sensitivity marker associated with rising "
            "oestrogen in general physiology. Personal insulin sensitivity cannot be "
            "measured from cycle day alone."
        ),
        glycemic_foods=(
            GlycemicFoodExample("Oats", "low"),
            GlycemicFoodExample("Brown rice", "low"),
            GlycemicFoodExample("Whole fruits", "low"),
            GlycemicFoodExample("Refined pasta", "high"),
        ),
        hepatic_clearance_pct=70,
        hepatic_clearance_description=(
            "As ovarian oestrogen production rises, hepatic Phase I/II oestrogen "
            "metabolism increases. Cruciferous vegetables and fibre support general "
            "gut-liver nutrition; this bar is illustrative, not a liver test."
        ),
        hepatic_support_foods=("Broccoli", "Cauliflower", "Cabbage"),
        learn_biology=(
            "Follicle-stimulating hormone (FSH) guides ovarian follicles to mature while "
            "oestrogen gradually rises to rebuild the uterine lining. Many people notice "
            "steadier energy, mood, or focus as oestrogen increases."
        ),
        learn_tip=(
            "Notice how your energy and recovery respond during these days — many find "
            "it a comfortable window for structured routines or higher-intensity training."
        ),
    ),
    "ovulation": PhaseReference(
        key="ovulation",
        name="Ovulation",
        default_days=(14, 16),
        color="#d4a843",
        hormones=("LH surge", "Oestrogen peak", "Testosterone may rise"),
        foods=(
            FoodSuggestion("🫐", "Berries", "Antioxidants and polyphenols"),
            FoodSuggestion("🥜", "Flaxseeds", "Fibre, lignans, and ALA omega-3"),
            FoodSuggestion("🧄", "Garlic", "Flavour and plant bioactive compounds"),
            FoodSuggestion("🐟", "Fish", "EPA/DHA omega-3 fatty acids"),
            FoodSuggestion("🥦", "Broccoli", "Fibre, folate, and cruciferous compounds"),
        ),
        bmr_shift_kcal=100,
        bmr_explanation=(
            "Illustrative +100 kcal mid-cycle reference shift reflecting the slight "
            "thermogenic transition around ovulation. Actual daily energy needs vary "
            "widely by body composition and activity."
        ),
        macros={
            "carbs": MacroTarget(percent=45, grams=185),
            "protein": MacroTarget(percent=35, grams=110),
            "fats": MacroTarget(percent=20, grams=50),
        },
        nutrients=(
            NutrientIndicator("Iron", 80, "#e85a5a", "Maintain iron-rich foods"),
            NutrientIndicator("Selenium", 50, "#dc8aee", "Nuts, seeds, seafood"),
            NutrientIndicator("Omega-3", 45, "#f0b97d", "Flaxseeds, fatty fish"),
            NutrientIndicator("Antioxidants", 55, "#5dcfb8", "Berries, dark greens"),
        ),
        insulin_meter_pos=20,
        insulin_description=(
            "Illustrative favourable sensitivity marker around peak oestrogen. "
            "Individual post-meal glucose responses still depend on meal composition "
            "and personal metabolic health."
        ),
        glycemic_foods=(
            GlycemicFoodExample("Quinoa", "low"),
            GlycemicFoodExample("Lentils", "low"),
            GlycemicFoodExample("Sweet potato", "low"),
            GlycemicFoodExample("Mango", "low"),
        ),
        hepatic_clearance_pct=85,
        hepatic_clearance_description=(
            "Oestrogen reaches its cycle peak before ovulation, corresponding to peak "
            "hepatic oestrogen processing. Fibre-rich cruciferous foods support general "
            "digestive health; this percentage is illustrative only."
        ),
        hepatic_support_foods=("Broccoli", "Brussels sprouts", "Kale", "Flaxseeds"),
        learn_biology=(
            "A sharp surge in luteinising hormone (LH) triggers the release of an egg "
            "from the dominant follicle. Shortly after ovulation, rising progesterone "
            "causes a small (~0.2–0.5°C) increase in basal body temperature."
        ),
        learn_tip=(
            "If you are curious about your personal cycle pattern, tracking cervical "
            "mucus or basal body temperature provides more direct signals than calendar "
            "estimates alone."
        ),
    ),
    "luteal": PhaseReference(
        key="luteal",
        name="Luteal",
        default_days=(17, 28),
        color="#7a5caa",
        hormones=("Progesterone ↑", "Oestrogen fluctuates"),
        foods=(
            FoodSuggestion("🍌", "Banana", "Vitamin B6 and potassium"),
            FoodSuggestion("🌰", "Cashews", "Magnesium and healthy fats"),
            FoodSuggestion("🍠", "Sweet Potato", "Slow-release complex carbs"),
            FoodSuggestion("🫖", "Chamomile", "Caffeine-free calming warm drink"),
            FoodSuggestion("🥑", "Avocado", "Monounsaturated fats and fibre"),
        ),
        bmr_shift_kcal=250,
        bmr_explanation=(
            "Illustrative +250 kcal reference shift reflecting research showing resting "
            "metabolic rate can rise modestly (often ~5–10%, roughly 100–300 kcal/day) "
            "during the luteal phase due to progesterone's thermogenic effect. Treat "
            "as a general estimate, not a personal calorie prescription."
        ),
        macros={
            "carbs": MacroTarget(percent=40, grams=185),
            "protein": MacroTarget(percent=25, grams=85),
            "fats": MacroTarget(percent=35, grams=70),
        },
        nutrients=(
            NutrientIndicator("Iron", 70, "#e85a5a", "Maintain dietary stores"),
            NutrientIndicator("Magnesium", 40, "#dc8aee", "Cashews, seeds, dark cocoa"),
            NutrientIndicator("Vitamin B6", 35, "#f0b97d", "Banana, chickpeas"),
            NutrientIndicator("Calcium", 50, "#5dcfb8", "Curd, sesame, ragi"),
        ),
        insulin_meter_pos=75,
        insulin_description=(
            "Illustrative lower insulin-sensitivity marker: elevated progesterone is "
            "associated in studies with mildly reduced insulin sensitivity for some "
            "people. Pairing complex carbs with protein/fibre helps steady energy; "
            "this is not a personal glucose measurement."
        ),
        glycemic_foods=(
            GlycemicFoodExample("Ragi", "low"),
            GlycemicFoodExample("Curd (Dahi)", "low"),
            GlycemicFoodExample("Whole-grain bread", "low"),
            GlycemicFoodExample("Refined sweets", "high"),
        ),
        hepatic_clearance_pct=60,
        hepatic_clearance_description=(
            "Both progesterone and secondary oestrogen peaks are metabolised by the "
            "liver before declining prior to menstruation. This percentage is an "
            "illustrative educational gauge, not a liver function measurement."
        ),
        hepatic_support_foods=("Cauliflower", "Turmeric", "Green tea", "Beetroot"),
        learn_biology=(
            "After ovulation, the corpus luteum secretes progesterone to support the "
            "uterine lining and elevate core temperature slightly. If pregnancy does not "
            "occur, progesterone and oestrogen fall prior to menstruation, which can "
            "coincide with premenstrual symptoms (PMS) in some individuals."
        ),
        learn_tip=(
            "Consistent meal timing with complex carbs, magnesium-rich foods, sleep "
            "hygiene, and symptom journaling can help you spot what eases PMS for you."
        ),
    ),
}

PHASE_ORDER: tuple[PhaseKey, ...] = ("menstrual", "follicular", "ovulation", "luteal")


@dataclass(frozen=True)
class SymptomOption:
    id: str
    name: str
    emoji: str


SYMPTOM_CATALOG: tuple[SymptomOption, ...] = (
    SymptomOption("cramps", "Cramps", "😣"),
    SymptomOption("fatigue", "Fatigue", "😴"),
    SymptomOption("nausea", "Nausea", "🤢"),
    SymptomOption("mood_swings", "Mood swings", "😤"),
    SymptomOption("headache", "Headache", "🤯"),
    SymptomOption("bloating", "Bloating", "🫃"),
    SymptomOption("brain_fog", "Brain fog", "🧠"),
    SymptomOption("insomnia", "Insomnia", "💤"),
    SymptomOption("hot_flashes", "Hot flashes", "🔥"),
    SymptomOption("water_retention", "Water retention", "💧"),
)

VALID_SYMPTOM_NAMES: frozenset[str] = frozenset(s.name for s in SYMPTOM_CATALOG)


def estimate_reference_bmr(
    age_years: int | None = None,
    height_cm: float | None = None,
    weight_kg: float | None = None,
) -> tuple[int, str]:
    """Return estimated base BMR kcal and its provenance label.

    Uses the published Mifflin-St Jeor female equation when optional body metrics
    are provided in the user profile; otherwise preserves the original PeriodBio
    1,700 kcal educational reference value.
    """
    if (
        age_years is not None
        and height_cm is not None
        and weight_kg is not None
        and 13 <= age_years <= 100
        and 100 <= height_cm <= 230
        and 30 <= weight_kg <= 250
    ):
        bmr = round(10 * weight_kg + 6.25 * height_cm - 5 * age_years - 161)
        return max(1000, bmr), "Mifflin-St Jeor equation estimate (not measured calorimetry)"
    return BASE_REFERENCE_KCAL, "PeriodBio illustrative reference baseline (1,700 kcal)"
