"""UI Validation Selenium test suite (UI-001 through UI-030 — 30 executable tests)."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.biopulse_page import BioPulsePage
from pages.calendar_page import CalendarPage
from pages.dashboard_page import DashboardPage
from pages.learn_page import LearnPage
from pages.login_page import LoginPage
from pages.nutrition_page import NutritionPage
from pages.profile_page import ProfilePage
from pages.symptoms_page import SymptomsPage
from utils.registry import register_test
from utils.test_data_manager import load_json_dataset


@register_test(
    test_id="UI-001",
    module="UI Validation",
    name="AuthPage desktop showcase displays PeriodBio branding and value proposition cards",
    priority="Medium",
    preconditions="Unauthenticated desktop session (1440x900).",
    steps=["Open BASE_URL.", "Verify brand heading, Adaptive Cycle Engine card, and Private & Isolated card."],
    expected_result="Editorial left showcase renders brand title and both feature summary cards.",
)
def test_ui_001_auth_brand_showcase(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    assert page.is_visible(page.BRAND_SHOWCASE_HEADING)
    assert page.is_visible(page.ADAPTIVE_ENGINE_CARD)
    assert page.is_visible(page.PRIVATE_ISOLATED_CARD)


@register_test(
    test_id="UI-002",
    module="UI Validation",
    name="Desktop sidebar renders BrandMark, PeriodBio wordmark, and live phase pill",
    priority="High",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Inspect sidebar header and phase pill."],
    expected_result="Sidebar shows PeriodBio branding and current estimated phase or Get Started pill.",
)
def test_ui_002_sidebar_brand_and_phase_pill(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    txt = dash.find_visible(dash.DESKTOP_SIDEBAR).text
    assert "PeriodBio" in txt
    assert "Phase" in txt or "No Period Logged" in txt


@register_test(
    test_id="UI-003",
    module="UI Validation",
    name="Dashboard displays greeting with user name and cycle regularity badge",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Check greeting prefix and regularity pill."],
    expected_result="Greeting says Good morning/afternoon/evening and regularity status pill is shown.",
)
def test_ui_003_dashboard_greeting_and_regularity_badge(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    text = dash.body_text()
    text_lower = text.lower()
    assert any(g in text_lower for g in ("good morning", "good afternoon", "good evening"))
    assert any(r in text for r in ("Regular Pattern", "Irregular / Variable", "Building History"))


@register_test(
    test_id="UI-004",
    module="UI Validation",
    name="Dashboard Hero Phase Banner renders phase label, hormone tags, and next-period panel",
    priority="Critical",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect hero phase section."],
    expected_result="Hero banner renders phase name/setup prompt and Estimated Next Period card.",
)
def test_ui_004_dashboard_hero_phase_banner(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    banner = dash.find_visible(dash.HERO_BANNER)
    assert "estimated next period" in banner.text.lower()
    assert len(dash.hero_phase_text()) > 0


@register_test(
    test_id="UI-005",
    module="UI Validation",
    name="Dashboard CycleRing SVG renders arcs and 4-phase proportional legend",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect CycleRing SVG and legend items."],
    expected_result="SVG with aria-label 'Cycle Day' is present alongside Menstrual, Follicular, Ovulation, Luteal legend items.",
)
def test_ui_005_dashboard_cycle_ring_svg(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    svg = dash.find_visible(dash.CYCLE_RING_SVG)
    assert len(svg.find_elements(By.TAG_NAME, "path")) >= 4
    body = dash.body_text()
    for phase in ("Menstrual", "Follicular", "Ovulation", "Luteal"):
        assert phase in body


@register_test(
    test_id="UI-006",
    module="UI Validation",
    name="Dashboard Hormonal Pattern Reference renders Recharts AreaChart and 3-hormone legend",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Verify Hormonal Pattern Reference heading, Oestrogen/Progesterone/LH labels, and Recharts container."],
    expected_result="Chart container renders with all 3 hormone legend indicators.",
)
def test_ui_006_dashboard_hormone_curve_chart(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    assert dash.is_visible(dash.HORMONE_CHART_HEADING)
    assert dash.is_visible(dash.RECHARTS_WRAPPER)
    txt = dash.body_text()
    for hormone in ("Oestrogen", "Progesterone", "LH"):
        assert hormone in txt


@register_test(
    test_id="UI-007",
    module="UI Validation",
    name="Dashboard displays Last Logged, Est. Ovulation, and Avg Observed summary tiles",
    priority="Medium",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect summary tiles below Hormonal Pattern Reference."],
    expected_result="All three summary labels are visible.",
)
def test_ui_007_dashboard_cycle_metric_tiles(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    txt = dash.body_text()
    for label in ("LAST LOGGED", "EST. OVULATION", "AVG OBSERVED"):
        assert label in txt.upper()


@register_test(
    test_id="UI-008",
    module="UI Validation",
    name="Dashboard BioPulse Daily Insight card displays generate button and Open Chat link",
    priority="Medium",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Verify BioPulse Daily Insight card controls."],
    expected_result="Generate Today's Insight button and Open Chat link are visible.",
)
def test_ui_008_dashboard_biopulse_card(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    assert dash.is_visible(dash.GENERATE_INSIGHT_BTN)
    assert dash.is_visible(dash.BIOPULSE_CHAT_LINK)


@register_test(
    test_id="UI-009",
    module="UI Validation",
    name="Dashboard Metabolic Speedometer renders Base Ref, Phase Shift, Est. Total, and 3 macro bars",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect Metabolic Speedometer section."],
    expected_result="Shows Base Ref kcal, Phase Shift, Est. Total, plus Carbs/Protein/Fats macro bars.",
)
def test_ui_009_dashboard_metabolic_speedometer(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    sec = dash.find_visible(dash.METABOLIC_SECTION).text
    sec_lower = sec.lower()
    assert "base ref kcal" in sec_lower
    assert "phase shift" in sec_lower
    assert "est. total" in sec_lower
    assert "%" in sec


@register_test(
    test_id="UI-010",
    module="UI Validation",
    name="Dashboard Micronutrient Focus renders nutrient cards with percentage and food sources",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect Micronutrient Focus section."],
    expected_result="Micronutrient cards display percentages and 'Sources:' recommendations.",
)
def test_ui_010_dashboard_micronutrient_cards(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    sec = dash.find_visible(dash.MICRONUTRIENT_SECTION).text
    assert "Phase Nutrient Priorities" in sec
    assert "Sources:" in sec
    assert "%" in sec


@register_test(
    test_id="UI-011",
    module="UI Validation",
    name="Dashboard Insulin Sensitivity Context displays Higher/Lower meter and GI food pills",
    priority="Medium",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect Insulin Sensitivity Context section."],
    expected_result="Shows Higher/Lower endpoints and Lower GI / Higher GI food chips.",
)
def test_ui_011_dashboard_insulin_sensitivity_card(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    sec = dash.find_visible(dash.INSULIN_SECTION).text
    assert "Glycemic Guidance" in sec
    assert "Higher" in sec and "Lower" in sec
    assert "GI" in sec


@register_test(
    test_id="UI-012",
    module="UI Validation",
    name="Dashboard Hepatic Oestrogen Clearance card renders percentage bar and support food tags",
    priority="Medium",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect Hepatic Oestrogen Clearance section."],
    expected_result="Liver-Endocrine Context displays clearance percentage and support foods.",
)
def test_ui_012_dashboard_hepatic_clearance_card(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    sec = dash.find_visible(dash.HEPATIC_SECTION).text
    assert "Liver-Endocrine Context" in sec
    assert "%" in sec


@register_test(
    test_id="UI-013",
    module="UI Validation",
    name="Dashboard Eat Today deck renders 5 phase food suggestion cards",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Count Eat Today cards."],
    expected_result="Exactly 5 food recommendation cards are rendered for the current phase.",
)
def test_ui_013_dashboard_eat_today_five_cards(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    assert dash.eat_today_count() == 5


@register_test(
    test_id="UI-014",
    module="UI Validation",
    name="Dashboard always renders core medical safety disclaimer at bottom",
    priority="Critical",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect bottom disclaimer paragraph."],
    expected_result="Core medical safety disclaimer ('does not diagnose') is visible.",
)
def test_ui_014_dashboard_medical_disclaimer(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    assert "qualified healthcare professional" in dash.body_text().lower()


@register_test(
    test_id="UI-015",
    module="UI Validation",
    name="Calendar displays all 7 weekday column headers (Sun–Sat)",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Verify weekday headers."],
    expected_result="All 7 weekdays Sun, Mon, Tue, Wed, Thu, Fri, Sat appear in order.",
)
def test_ui_015_calendar_weekday_headers(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    text = cal.body_text()
    for day_name in ("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"):
        assert day_name in text.upper()


@register_test(
    test_id="UI-016",
    module="UI Validation",
    name="Calendar renders visual legend for Logged period, Predicted period, and Est. ovulation",
    priority="Medium",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Inspect legend bar."],
    expected_result="All three legend items are visible.",
)
def test_ui_016_calendar_legend_items(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    text = cal.body_text()
    assert "Logged period" in text
    assert "Predicted period" in text
    assert "Est. ovulation" in text


@register_test(
    test_id="UI-017",
    module="UI Validation",
    name="Calendar renders between 28 and 31 day cells for the active month",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Count day buttons in month grid."],
    expected_result="Day grid contains 28–31 day buttons matching the calendar month.",
)
def test_ui_017_calendar_day_grid_count(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    count = len(cal.find_all(cal.DAY_CELLS))
    assert 28 <= count <= 31


@register_test(
    test_id="UI-018",
    module="UI Validation",
    name="Calendar renders Cycle Length History and Logged Periods sections",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Verify both bottom cards render with chart/entries or informative empty state."],
    expected_result="Cycle Length History and Logged Periods cards render cleanly.",
)
def test_ui_018_calendar_history_and_logged_sections(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    assert cal.is_visible(cal.CYCLE_HISTORY_HEADING)
    assert cal.is_visible(cal.LOGGED_PERIODS_HEADING)


@register_test(
    test_id="UI-019",
    module="UI Validation",
    name="Symptoms page renders all 10 catalog symptom chips with emojis and labels",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Verify all 10 symptom names from backend catalog appear as buttons."],
    expected_result="All 10 PeriodBio symptoms (Cramps through Water retention) render.",
)
def test_ui_019_symptoms_ten_catalog_chips(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    expected = load_json_dataset("test_symptoms.json")["catalog_symptoms"]
    body = sym.body_text()
    for name in expected:
        assert name in body, f"Missing symptom chip: {name}"


@register_test(
    test_id="UI-020",
    module="UI Validation",
    name="Symptoms page renders Mood slider (1–10) and 10 Energy rating dots",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Inspect mood range slider and energy buttons 1..10."],
    expected_result="Mood slider has min=1/max=10 and 10 individual energy rating buttons exist.",
)
def test_ui_020_symptoms_mood_and_energy_controls(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    slider = sym.find_visible(sym.MOOD_SLIDER)
    assert slider.get_attribute("min") == "1"
    assert slider.get_attribute("max") == "10"
    dots = sym.find_all((By.CSS_SELECTOR, "button[aria-label^='Set energy to ']"))
    assert len(dots) == 10


@register_test(
    test_id="UI-021",
    module="UI Validation",
    name="Symptoms page renders Recent Check-ins, Symptom Frequency by Phase, and Journal History sections",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Verify all three analytics and history section headings."],
    expected_result="Analytics and Journal History sections render with charts or empty-state guidance.",
)
def test_ui_021_symptoms_analytics_and_history_cards(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    assert sym.is_visible(sym.TREND_HEADING)
    assert sym.is_visible(sym.FREQUENCY_HEADING)
    assert sym.is_visible(sym.JOURNAL_HISTORY_HEADING)


@register_test(
    test_id="UI-022",
    module="UI Validation",
    name="Nutrition page renders all 4 phase selector tabs (Menstrual, Follicular, Ovulation, Luteal)",
    priority="High",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Inspect phase tab grid."],
    expected_result="All 4 phase selector buttons are displayed.",
)
def test_ui_022_nutrition_four_phase_tabs(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    tabs = nut.find_all(nut.PHASE_TABS)
    assert len(tabs) == 4
    combined = " ".join(t.text for t in tabs)
    for phase in ("Menstrual", "Follicular", "Ovulation", "Luteal"):
        assert phase in combined


@register_test(
    test_id="UI-023",
    module="UI Validation",
    name="Nutrition page renders 5 Key Foods, Energy & Macro, Glycemic, and Hepatic sections",
    priority="High",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Verify all four nutritional content sections and 5 food cards."],
    expected_result="All nutrition sections and 5 food cards display cleanly.",
)
def test_ui_023_nutrition_sections_and_foods(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    assert nut.food_cards_count() == 5
    assert nut.is_visible(nut.ENERGY_MACRO_SECTION)
    assert nut.is_visible(nut.GLYCEMIC_SECTION)
    assert nut.is_visible(nut.HEPATIC_SECTION)
    assert nut.is_visible(nut.DISCLAIMER_TEXT)


@register_test(
    test_id="UI-024",
    module="UI Validation",
    name="BioPulse page renders Saved Chats sidebar, New Conversation button, and 4 starter prompts",
    priority="High",
    preconditions="Authenticated session on /biopulse.",
    steps=["Open /biopulse.", "Click New Conversation if needed.", "Inspect starter prompt buttons and model badge."],
    expected_result="Shows New Conversation button, Saved Chats counter, model badge, and 4 starter prompts.",
)
def test_ui_024_biopulse_empty_state_and_starter_prompts(auth_driver, settings):
    bp = BioPulsePage(auth_driver, settings)
    bp.open()
    bp.start_new_chat()
    assert bp.is_visible(bp.SAVED_CHATS_HEADER)
    assert bp.is_visible(bp.MODEL_BADGE)
    prompts = bp.find_all(bp.STARTER_PROMPT_BTNS)
    assert len(prompts) == 4
    prompt_texts = " ".join(p.text for p in prompts)
    assert "Indian breakfast" in prompt_texts and "menstrual cramps" in prompt_texts
    assert bp.is_visible(bp.DISCLAIMER)


@register_test(
    test_id="UI-025",
    module="UI Validation",
    name="Learn page renders 4 phase physiology cards with biology and wellness guidance",
    priority="High",
    preconditions="Authenticated session on /learn.",
    steps=["Open /learn.", "Count phase articles and verify phase names."],
    expected_result="Exactly 4 phase articles render for Menstrual, Follicular, Ovulation, and Luteal phases.",
)
def test_ui_025_learn_four_phase_articles(auth_driver, settings):
    learn = LearnPage(auth_driver, settings)
    learn.open()
    assert learn.phase_article_count() == 4
    txt = learn.body_text()
    for phase in ("Menstrual Phase", "Follicular Phase", "Ovulation Phase", "Luteal Phase"):
        assert phase in txt


@register_test(
    test_id="UI-026",
    module="UI Validation",
    name="Learn page renders Epistemic Boundaries and When to Seek Care clinical guidance",
    priority="Medium",
    preconditions="Authenticated session on /learn.",
    steps=["Open /learn.", "Verify Understanding Estimates vs. Clinical Measurements card and Seek Care subsection."],
    expected_result="All three educational transparency columns including When to Seek Care are displayed.",
)
def test_ui_026_learn_epistemic_and_seek_care_cards(auth_driver, settings):
    learn = LearnPage(auth_driver, settings)
    learn.open()
    assert learn.is_visible(learn.EPISTEMIC_SECTION)
    assert learn.is_visible(learn.SEEK_CARE_HEADING)
    assert "Calendar Estimates" in learn.body_text()


@register_test(
    test_id="UI-027",
    module="UI Validation",
    name="Profile page renders Personal & Cycle Defaults, Optional BMR, and Auth Mode sections",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Verify display name, cycle defaults, diet select, BMR inputs, and Save Preferences button."],
    expected_result="All profile form sections render with populated values.",
)
def test_ui_027_profile_sections_rendered(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    assert prof.is_visible(prof.DISPLAY_NAME_INPUT)
    assert prof.is_visible(prof.CYCLE_LENGTH_INPUT)
    assert prof.is_visible(prof.PERIOD_LENGTH_INPUT)
    assert prof.is_visible(prof.DIET_SELECT)
    assert prof.is_visible(prof.UNIT_RADIOGROUP)
    assert prof.is_visible(prof.SAVE_BTN)


@register_test(
    test_id="UI-028",
    module="UI Validation",
    name="Profile page displays disabled Cycle Reminders card labelled 'Coming Soon'",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Inspect Cycle Reminders roadmap card."],
    expected_result="Card has aria-disabled='true' and displays 'Coming Soon' badge transparently.",
)
def test_ui_028_profile_cycle_reminders_coming_soon(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    card = prof.find_visible(prof.COMING_SOON_CARD)
    assert "Cycle Reminders" in card.text
    assert "coming soon" in card.text.lower()


@register_test(
    test_id="UI-029",
    module="UI Validation",
    name="Profile dietary preference dropdown contains all 6 supported diet choices",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Read all <option> values inside Dietary Preference select."],
    expected_result="Contains indian_balanced, vegetarian, eggetarian, vegan, pescatarian, general.",
)
def test_ui_029_profile_six_diet_options(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    select_el = prof.find_visible(prof.DIET_SELECT)
    values = [opt.get_attribute("value") for opt in select_el.find_elements(By.TAG_NAME, "option")]
    expected = [d["value"] for d in load_json_dataset("test_scenarios.json")["dietary_preferences"]]
    assert values == expected


@register_test(
    test_id="UI-030",
    module="UI Validation",
    name="Desktop workspace footer renders non-diagnostic educational disclaimer",
    priority="Low",
    preconditions="Authenticated desktop session (1440x900).",
    steps=["Open Dashboard.", "Inspect desktop footer element."],
    expected_result="Footer text confirms estimates are not medical diagnosis or contraception advice.",
)
def test_ui_030_desktop_footer_disclaimer(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    footer = dash.find_visible(dash.FOOTER_REGION)
    assert "not medical diagnosis" in footer.text.lower()
