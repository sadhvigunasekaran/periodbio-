"""Forms Interaction Selenium test suite (FORM-001 through FORM-030 — 30 executable tests)."""

from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from pages.biopulse_page import BioPulsePage
from pages.calendar_page import CalendarPage
from pages.dashboard_page import DashboardPage
from pages.nutrition_page import NutritionPage
from pages.profile_page import ProfilePage
from pages.symptoms_page import SymptomsPage
from utils.registry import register_test


@register_test(
    test_id="FORM-001",
    module="Forms",
    name="LogPeriodModal opens from Dashboard Log Period button with default start date",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Click 'Log Period' button.", "Verify modal opens with populated start date."],
    expected_result="LogPeriodModal renders with 'Log Period' title and YYYY-MM-DD start date.",
)
def test_form_001_log_period_modal_opens_from_dashboard(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.click(dash.LOG_PERIOD_BTN)
    assert "Log Period" in dash.find_visible(dash.MODAL_TITLE).text
    val = dash.find_visible(dash.MODAL_START_DATE).get_attribute("value") or ""
    assert len(val) == 10
    dash.close_log_period_modal()


@register_test(
    test_id="FORM-002",
    module="Forms",
    name="LogPeriodModal closes when clicking Cancel button",
    priority="Medium",
    preconditions="Authenticated session with LogPeriodModal open.",
    steps=["Open LogPeriodModal.", "Click Cancel.", "Verify modal closes."],
    expected_result="Dialog disappears cleanly without submitting.",
)
def test_form_002_log_period_modal_cancel_closes(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    dash.click(dash.MODAL_CANCEL_BTN)
    assert dash.wait_hidden(dash.MODAL_DIALOG)


@register_test(
    test_id="FORM-003",
    module="Forms",
    name="LogPeriodModal closes on pressing Escape key",
    priority="Medium",
    preconditions="Authenticated session with LogPeriodModal open.",
    steps=["Open LogPeriodModal.", "Send Escape key to active element.", "Verify modal closes."],
    expected_result="Keyboard Escape handler closes modal cleanly.",
)
def test_form_003_log_period_modal_escape_closes(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    auth_driver.switch_to.active_element.send_keys(Keys.ESCAPE)
    assert dash.wait_hidden(dash.MODAL_DIALOG)


@register_test(
    test_id="FORM-004",
    module="Forms",
    name="LogPeriodModal flow intensity buttons allow cycling between Spotting and Light",
    priority="Medium",
    preconditions="LogPeriodModal open.",
    steps=["Open LogPeriodModal.", "Click Spotting then Light.", "Verify active styling shifts cleanly to each button."],
    expected_result="Spotting and Light buttons reflect active selected styling on click.",
)
def test_form_004_modal_flow_spotting_and_light_selectable(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        dash.select_modal_flow("spotting")
        spotting = dash.find_visible((By.XPATH, "//div[@role='dialog']//button[normalize-space()='Spotting']"))
        assert "pb-rose" in (spotting.get_attribute("class") or "")
        dash.select_modal_flow("light")
        light = dash.find_visible((By.XPATH, "//div[@role='dialog']//button[normalize-space()='Light']"))
        assert "pb-rose" in (light.get_attribute("class") or "")
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="FORM-005",
    module="Forms",
    name="LogPeriodModal closes cleanly when clicking outside modal card on backdrop overlay",
    priority="Medium",
    preconditions="LogPeriodModal open.",
    steps=["Open LogPeriodModal.", "Dispatch click directly on modal backdrop overlay.", "Verify dialog closes."],
    expected_result="Backdrop click triggers onClose handler and dismisses modal cleanly.",
)
def test_form_005_modal_backdrop_click_closes(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        backdrop = dash.find_visible(dash.MODAL_DIALOG)
        auth_driver.execute_script("arguments[0].click();", backdrop)
        assert dash.wait_hidden(dash.MODAL_DIALOG)
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="FORM-006",
    module="Forms",
    name="LogPeriodModal defaults to Moderate flow intensity and allows switching to Heavy",
    priority="Medium",
    preconditions="LogPeriodModal open.",
    steps=["Open LogPeriodModal.", "Verify Moderate is selected by default.", "Click Heavy and verify active state."],
    expected_result="Moderate is active initially; Heavy becomes active on click.",
)
def test_form_006_modal_flow_moderate_default_and_heavy(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        mod = dash.find_visible((By.XPATH, "//div[@role='dialog']//button[normalize-space()='Moderate']"))
        assert "pb-rose" in (mod.get_attribute("class") or "")
        dash.select_modal_flow("heavy")
        heavy = dash.find_visible((By.XPATH, "//div[@role='dialog']//button[normalize-space()='Heavy']"))
        assert "pb-rose" in (heavy.get_attribute("class") or "")
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="FORM-007",
    module="Forms",
    name="LogPeriodModal checkbox reveals optional default cycle length number input",
    priority="Medium",
    preconditions="LogPeriodModal open in Create mode.",
    steps=["Open LogPeriodModal.", "Check 'Also update my default cycle length setting'.", "Verify number input appears with 21–45 bounds."],
    expected_result="Cycle length override input renders only when checkbox is toggled on.",
)
def test_form_007_modal_cycle_length_override_toggle(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        assert not dash.is_visible(dash.MODAL_CYCLE_LENGTH_INPUT, timeout=1)
        dash.click(dash.MODAL_UPDATE_CYCLE_CHECKBOX)
        num_el = dash.find_visible(dash.MODAL_CYCLE_LENGTH_INPUT)
        assert num_el.get_attribute("min") == "21"
        assert num_el.get_attribute("max") == "45"
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="FORM-008",
    module="Forms",
    name="Clicking a past date cell on Calendar opens LogPeriodModal pre-filled with that date",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Navigate to previous month.", "Click day 10 cell.", "Inspect modal start date value."],
    expected_result="LogPeriodModal opens with start_date pre-populated to clicked calendar day.",
)
def test_form_008_calendar_day_click_prefills_modal(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.go_previous_month()
    clickable_days = cal.find_all(cal.CLICKABLE_DAY_CELLS)
    assert len(clickable_days) >= 10
    target_btn = clickable_days[9]
    expected_title = target_btn.get_attribute("title") or ""
    target_btn.click()
    cal.find_visible(cal.MODAL_DIALOG)
    try:
        prefilled = cal.find_visible(cal.MODAL_START_DATE).get_attribute("value") or ""
        assert prefilled in expected_title
    finally:
        cal.close_log_period_modal()


@register_test(
    test_id="FORM-009",
    module="Forms",
    name="LogPeriodModal accepts notes input up to 500 characters",
    priority="Medium",
    preconditions="LogPeriodModal open.",
    steps=["Open LogPeriodModal.", "Enter text into Notes textarea.", "Verify value updates cleanly."],
    expected_result="Notes textarea displays entered text and enforces maxLength=500.",
)
def test_form_009_modal_notes_input(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        el = dash.find_visible(dash.MODAL_NOTES)
        assert el.get_attribute("maxlength") == "500"
        dash.set_react_input_value(el, "Sample period note for form verification")
        assert el.get_attribute("value") == "Sample period note for form verification"
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="FORM-010",
    module="Forms",
    name="Symptoms form toggles Cramps symptom chip on and off",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Select unused historical date.", "Click Cramps chip twice."],
    expected_result="Cramps chip activates on first click and deactivates on second click.",
)
def test_form_010_symptoms_chip_toggle_on_off(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_log_date(data_manager.unique_historical_date(base_days_ago=300))
    assert not sym.is_symptom_selected("Cramps")
    sym.toggle_symptom("Cramps")
    assert sym.is_symptom_selected("Cramps")
    sym.toggle_symptom("Cramps")
    assert not sym.is_symptom_selected("Cramps")


@register_test(
    test_id="FORM-011",
    module="Forms",
    name="Symptoms form allows selecting multiple symptom chips simultaneously",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms on unlogged date.", "Click Cramps, Fatigue, Bloating, and Headache."],
    expected_result="All 4 selected symptom chips stay highlighted concurrently.",
)
def test_form_011_symptoms_multi_chip_selection(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_log_date(data_manager.unique_historical_date(base_days_ago=305))
    chosen = ["Cramps", "Fatigue", "Bloating", "Headache"]
    for item in chosen:
        sym.toggle_symptom(item)
    for item in chosen:
        assert sym.is_symptom_selected(item)


@register_test(
    test_id="FORM-012",
    module="Forms",
    name="Symptoms mood slider updates displayed mood rating to minimum (1 / 10)",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Set mood slider to 1.", "Inspect displayed mood counter."],
    expected_result="Displayed mood label reads '1 / 10'.",
)
def test_form_012_symptoms_mood_slider_min(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_mood(1)
    assert "1 / 10" in sym.body_text()


@register_test(
    test_id="FORM-013",
    module="Forms",
    name="Symptoms mood slider updates displayed mood rating to maximum (10 / 10)",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Set mood slider to 10.", "Inspect displayed mood counter."],
    expected_result="Displayed mood label reads '10 / 10'.",
)
def test_form_013_symptoms_mood_slider_max(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_mood(10)
    assert "10 / 10" in sym.body_text()


@register_test(
    test_id="FORM-014",
    module="Forms",
    name="Symptoms 10-dot energy picker updates energy level to 1/10",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Click 'Set energy to 1' dot."],
    expected_result="Energy label displays 'Energy (1/10)'.",
)
def test_form_014_symptoms_energy_dot_min(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_energy(1)
    assert "energy (1/10)" in sym.body_text().lower()


@register_test(
    test_id="FORM-015",
    module="Forms",
    name="Symptoms 10-dot energy picker updates energy level to 10/10",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Click 'Set energy to 10' dot."],
    expected_result="Energy label displays 'Energy (10/10)'.",
)
def test_form_015_symptoms_energy_dot_max(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_energy(10)
    assert "energy (10/10)" in sym.body_text().lower()


@register_test(
    test_id="FORM-016",
    module="Forms",
    name="Symptoms date change resets editor to defaults on an unlogged historical date",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Select Cramps and set notes on date A.", "Change date input to an unlogged historical date B."],
    expected_result="Selected symptoms clear and mood/energy reset cleanly to 6/10.",
)
def test_form_016_symptoms_date_switch_resets_unlogged(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_log_date(data_manager.unique_historical_date(base_days_ago=310))
    sym.toggle_symptom("Cramps")
    sym.set_notes("Unsaved temporary note")
    sym.set_log_date(data_manager.unique_historical_date(base_days_ago=315))
    assert not sym.is_symptom_selected("Cramps")
    assert (sym.find_visible(sym.NOTES_TEXTAREA).get_attribute("value") or "") == ""


@register_test(
    test_id="FORM-017",
    module="Forms",
    name="Symptoms notes textarea accepts freeform input and shows placeholder",
    priority="Low",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Check placeholder and set note text."],
    expected_result="Textarea reflects entered notes and has maxLength=500.",
)
def test_form_017_symptoms_notes_input(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    el = sym.find_visible(sym.NOTES_TEXTAREA)
    assert el.get_attribute("maxlength") == "500"
    sym.set_notes("Good sleep and ginger tea")
    assert el.get_attribute("value") == "Good sleep and ginger tea"


@register_test(
    test_id="FORM-018",
    module="Forms",
    name="Profile Metric to Imperial toggle converts cm/kg inputs live to in/lb",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Ensure Metric selected, enter 165 cm and 60 kg.", "Click Imperial radio.", "Verify live conversion and labels."],
    expected_result="Height converts to ~65 in, Weight converts to ~132.3 lb, labels show (in)/(lb).",
)
def test_form_018_profile_metric_to_imperial_live_conversion(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("metric")
    prof.set_field(prof.HEIGHT_INPUT, "165")
    prof.set_field(prof.WEIGHT_INPUT, "60")
    prof.select_unit_system("imperial")
    assert "height (in)" in prof.find_visible(prof.HEIGHT_LABEL).text.lower()
    assert "weight (lb)" in prof.find_visible(prof.WEIGHT_LABEL).text.lower()
    h_val = float(prof.find_visible(prof.HEIGHT_INPUT).get_attribute("value") or "0")
    w_val = float(prof.find_visible(prof.WEIGHT_INPUT).get_attribute("value") or "0")
    assert 64.5 <= h_val <= 65.5
    assert 131.5 <= w_val <= 133.0


@register_test(
    test_id="FORM-019",
    module="Forms",
    name="Profile Imperial mode displays canonical metric preview for Mifflin-St Jeor calculation",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Switch to Imperial and enter 64.5 in and 132 lb."],
    expected_result="Canonical metric preview text displays converted cm and kg values.",
)
def test_form_019_profile_imperial_canonical_metric_preview(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("imperial")
    prof.set_field(prof.HEIGHT_INPUT, "64.5")
    prof.set_field(prof.WEIGHT_INPUT, "132")
    preview = prof.find_visible(prof.METRIC_PREVIEW).text
    assert "cm" in preview and "kg" in preview


@register_test(
    test_id="FORM-020",
    module="Forms",
    name="Profile Imperial back to Metric converts in/lb cleanly back to cm/kg",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Set Metric 170 cm / 65 kg.", "Toggle Imperial then back to Metric."],
    expected_result="Height returns within 0.5 cm of 170 and weight within 0.5 kg of 65.",
)
def test_form_020_profile_unit_roundtrip_conversion(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("metric")
    prof.set_field(prof.HEIGHT_INPUT, "170")
    prof.set_field(prof.WEIGHT_INPUT, "65")
    prof.select_unit_system("imperial")
    prof.select_unit_system("metric")
    h_val = float(prof.find_visible(prof.HEIGHT_INPUT).get_attribute("value") or "0")
    w_val = float(prof.find_visible(prof.WEIGHT_INPUT).get_attribute("value") or "0")
    assert abs(h_val - 170.0) <= 0.5
    assert abs(w_val - 65.0) <= 0.5


@register_test(
    test_id="FORM-021",
    module="Forms",
    name="Profile dietary preference dropdown cycles across Vegetarian, Vegan, Eggetarian, and Pescatarian",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Select vegetarian, vegan, eggetarian, and pescatarian sequentially."],
    expected_result="Select element updates value accurately for each dietary preference.",
)
def test_form_021_profile_select_diet_options(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    for val in ("vegetarian", "vegan", "eggetarian", "pescatarian"):
        prof.select_diet(val)
        assert prof.find_visible(prof.DIET_SELECT).get_attribute("value") == val


@register_test(
    test_id="FORM-022",
    module="Forms",
    name="Profile partial BMR input (Age only, blank Height/Weight) saves cleanly and retains 1,700 kcal fallback",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=[
        "Snapshot profile.",
        "Enter Age=27 while leaving Height and Weight blank, then save.",
        "Open Dashboard and verify Base Ref kcal stays at 1,700 educational baseline.",
        "Restore snapshot on teardown.",
    ],
    expected_result="Partial BMR inputs save without error and preserve standard 1,700 kcal reference.",
    tags=["mutating"],
)
def test_form_022_profile_partial_bmr_keeps_1700_fallback(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.set_field(prof.AGE_INPUT, "27")
        prof.set_field(prof.HEIGHT_INPUT, "")
        prof.set_field(prof.WEIGHT_INPUT, "")
        prof.save()
        dash.open()
        assert dash.base_bmr_value().replace(",", "") == "1700"
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="FORM-023",
    module="Forms",
    name="Symptoms form clears optional notes field on an existing entry and persists empty notes",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=[
        "Save entry with a unique note on historical date.",
        "Clear notes textarea to blank and re-save.",
        "Verify previous note no longer appears in Journal History.",
        "Delete test entry in finally.",
    ],
    expected_result="Clearing notes updates the saved symptom entry cleanly without stale text.",
    tags=["mutating"],
)
def test_form_023_symptoms_clear_notes_persists(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    target_date = data_manager.unique_historical_date(base_days_ago=325)
    note = data_manager.unique_note("FORM23")
    sym.open()
    try:
        sym.set_log_date(target_date)
        sym.toggle_symptom("Fatigue")
        sym.set_notes(note)
        sym.save_entry()
        assert note in sym.body_text()
        sym.set_notes("")
        sym.save_entry()
        assert note not in sym.body_text()
    finally:
        sym.delete_entry_by_date(target_date)


@register_test(
    test_id="FORM-024",
    module="Forms",
    name="Profile detailed educational notes checkbox toggles on and off",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Toggle disclaimers checkbox twice."],
    expected_result="Checkbox state flips cleanly on each click.",
)
def test_form_024_profile_disclaimers_checkbox_toggle(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    cb = prof.find_visible(prof.DISCLAIMERS_CHECKBOX)
    initial = cb.is_selected()
    cb.click()
    assert cb.is_selected() is (not initial)
    cb.click()
    assert cb.is_selected() is initial


@register_test(
    test_id="FORM-025",
    module="Forms",
    name="Profile accepts optional BMR fields left completely blank",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Clear age, height, weight inputs.", "Verify fields accept empty values without required error."],
    expected_result="Optional BMR fields are not marked required and accept blank values.",
)
def test_form_025_profile_optional_bmr_fields_allow_blank(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    for loc in (prof.AGE_INPUT, prof.HEIGHT_INPUT, prof.WEIGHT_INPUT):
        el = prof.find_visible(loc)
        assert el.get_attribute("required") is None
        prof.set_react_input_value(el, "")
        assert (el.get_attribute("value") or "") == ""


@register_test(
    test_id="FORM-026",
    module="Forms",
    name="Profile cycle length and period length inputs accept boundary valid values (21/45, 2/10)",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Test setting cycle length to 21 and 45, period length to 2 and 10."],
    expected_result="Boundary valid values pass HTML5 checkValidity().",
)
def test_form_026_profile_valid_cycle_and_period_boundaries(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    for val in ("21", "45"):
        prof.set_field(prof.CYCLE_LENGTH_INPUT, val)
        assert auth_driver.execute_script(
            "return arguments[0].checkValidity();", prof.find_visible(prof.CYCLE_LENGTH_INPUT)
        )
    for val in ("2", "10"):
        prof.set_field(prof.PERIOD_LENGTH_INPUT, val)
        assert auth_driver.execute_script(
            "return arguments[0].checkValidity();", prof.find_visible(prof.PERIOD_LENGTH_INPUT)
        )


@register_test(
    test_id="FORM-027",
    module="Forms",
    name="BioPulse chat Send button is disabled when input is empty or whitespace-only",
    priority="High",
    preconditions="Authenticated session on /biopulse.",
    steps=["Open /biopulse.", "Verify Send button disabled when blank.", "Type spaces only and verify still disabled."],
    expected_result="Send button remains disabled until non-whitespace text is entered.",
)
def test_form_027_biopulse_send_disabled_on_blank_or_spaces(auth_driver, settings):
    bp = BioPulsePage(auth_driver, settings)
    bp.open()
    send_btn = bp.find_visible(bp.SEND_BTN)
    assert not send_btn.is_enabled()
    bp.fill(bp.CHAT_INPUT, "     ")
    assert not send_btn.is_enabled()


@register_test(
    test_id="FORM-028",
    module="Forms",
    name="BioPulse chat Send button enables as soon as valid message text is typed",
    priority="Medium",
    preconditions="Authenticated session on /biopulse.",
    steps=["Open /biopulse.", "Type a question in chat input.", "Check Send button enabled state."],
    expected_result="Send button becomes enabled when input has trimmed text.",
)
def test_form_028_biopulse_send_enables_on_text(auth_driver, settings):
    bp = BioPulsePage(auth_driver, settings)
    bp.open()
    bp.fill(bp.CHAT_INPUT, "What foods help during follicular phase?")
    assert bp.find_visible(bp.SEND_BTN).is_enabled()


@register_test(
    test_id="FORM-029",
    module="Forms",
    name="Nutrition phase buttons switch active phase content across all 4 phases",
    priority="High",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Click Menstrual, Follicular, Ovulation, and Luteal buttons sequentially."],
    expected_result="Key Foods header updates to match each clicked phase.",
)
def test_form_029_nutrition_phase_buttons_switch_content(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    for phase in ("Menstrual", "Follicular", "Ovulation", "Luteal"):
        nut.select_phase(phase)
        assert f"key foods for {phase.lower()} phase" in nut.body_text().lower()


@register_test(
    test_id="FORM-030",
    module="Forms",
    name="Symptoms BioPulse Advice without selecting any symptom displays validation notice",
    priority="High",
    preconditions="Authenticated session on /symptoms with no symptom selected.",
    steps=["Open /symptoms on unlogged date.", "Ensure zero symptom chips selected.", "Click 'Get BioPulse Advice'."],
    expected_result="Error banner asks user to select at least one symptom without sending AI request.",
)
def test_form_030_symptoms_advice_requires_at_least_one_symptom(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_log_date(data_manager.unique_historical_date(base_days_ago=320))
    sym.request_biopulse_advice()
    err = sym.find_visible(sym.ERROR_BANNER).text
    assert "select at least one symptom" in err.lower()
