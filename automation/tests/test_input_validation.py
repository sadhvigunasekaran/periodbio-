"""Input Validation Selenium test suite (VAL-001 through VAL-025 — 25 executable tests)."""

from __future__ import annotations

from datetime import date, timedelta

from pages.biopulse_page import BioPulsePage
from pages.calendar_page import CalendarPage
from pages.dashboard_page import DashboardPage
from pages.profile_page import ProfilePage
from pages.symptoms_page import SymptomsPage
from utils.registry import register_test


@register_test(
    test_id="VAL-001",
    module="Input Validation",
    name="LogPeriodModal rejects end date earlier than start date",
    priority="Critical",
    preconditions="Authenticated session with LogPeriodModal open.",
    steps=["Set start_date = 10 days ago.", "Set end_date = 15 days ago.", "Submit form."],
    expected_result="Validation blocks save (HTML5 min constraint or 'End date cannot be earlier' banner).",
)
def test_val_001_period_end_date_before_start_date(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.open_log_period_modal()
    try:
        start = data_manager.recent_past_date(10)
        end = data_manager.recent_past_date(15)
        cal.set_date_input(cal.MODAL_START_DATE, start)
        cal.set_date_input(cal.MODAL_END_DATE, end)
        cal.click(cal.MODAL_SUBMIT_BTN)
        end_el = cal.find_visible(cal.MODAL_END_DATE)
        msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", end_el)
        assert msg != "" or cal.is_visible(cal.MODAL_ERROR_BANNER, timeout=3)
        assert cal.is_visible(cal.MODAL_DIALOG)
    finally:
        cal.close_log_period_modal()


@register_test(
    test_id="VAL-002",
    module="Input Validation",
    name="LogPeriodModal rejects future start date via max=today constraint",
    priority="Critical",
    preconditions="LogPeriodModal open.",
    steps=["Enter future start date.", "Submit modal."],
    expected_result="Future start date is rejected and modal remains open.",
)
def test_val_002_period_future_start_date_rejected(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.open_log_period_modal()
    try:
        cal.set_date_input(cal.MODAL_START_DATE, data_manager.future_date(7))
        cal.click(cal.MODAL_SUBMIT_BTN)
        el = cal.find_visible(cal.MODAL_START_DATE)
        msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", el)
        assert msg != "" or cal.is_visible(cal.MODAL_ERROR_BANNER, timeout=3)
        assert cal.is_visible(cal.MODAL_DIALOG)
    finally:
        cal.close_log_period_modal()


@register_test(
    test_id="VAL-003",
    module="Input Validation",
    name="LogPeriodModal rejects future end date via max=today constraint",
    priority="High",
    preconditions="LogPeriodModal open.",
    steps=["Keep valid start date.", "Enter future end date and submit."],
    expected_result="Future end date is rejected by date constraint.",
)
def test_val_003_period_future_end_date_rejected(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.open_log_period_modal()
    try:
        cal.set_date_input(cal.MODAL_END_DATE, data_manager.future_date(4))
        cal.click(cal.MODAL_SUBMIT_BTN)
        el = cal.find_visible(cal.MODAL_END_DATE)
        msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", el)
        assert msg != "" or cal.is_visible(cal.MODAL_ERROR_BANNER, timeout=3)
    finally:
        cal.close_log_period_modal()


@register_test(
    test_id="VAL-004",
    module="Input Validation",
    name="LogPeriodModal rejects empty required start date",
    priority="High",
    preconditions="LogPeriodModal open.",
    steps=["Clear start date input.", "Click Save Period."],
    expected_result="Required constraint blocks submission.",
)
def test_val_004_period_empty_start_date_rejected(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.open_log_period_modal()
    try:
        cal.set_date_input(cal.MODAL_START_DATE, "")
        cal.click(cal.MODAL_SUBMIT_BTN)
        el = cal.find_visible(cal.MODAL_START_DATE)
        assert auth_driver.execute_script("return arguments[0].validationMessage || '';", el) != ""
    finally:
        cal.close_log_period_modal()


@register_test(
    test_id="VAL-005",
    module="Input Validation",
    name="LogPeriodModal cycle length override blocks submission for values below 21",
    priority="Medium",
    preconditions="LogPeriodModal open with cycle length checkbox checked.",
    steps=["Check override checkbox.", "Set value to 19.", "Click Save Period and confirm modal stays open with validation message."],
    expected_result="min=21 constraint blocks submission and keeps modal open.",
)
def test_val_005_modal_cycle_override_below_21(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        dash.click(dash.MODAL_UPDATE_CYCLE_CHECKBOX)
        el = dash.find_visible(dash.MODAL_CYCLE_LENGTH_INPUT)
        dash.set_react_input_value(el, "19")
        dash.click(dash.MODAL_SUBMIT_BTN)
        msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", el)
        assert msg != ""
        assert dash.is_visible(dash.MODAL_DIALOG)
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="VAL-006",
    module="Input Validation",
    name="LogPeriodModal cycle length override blocks submission for values above 45",
    priority="Medium",
    preconditions="LogPeriodModal open with cycle length checkbox checked.",
    steps=["Check override checkbox.", "Set value to 52.", "Click Save Period and confirm modal stays open with validation message."],
    expected_result="max=45 constraint blocks submission and keeps modal open.",
)
def test_val_006_modal_cycle_override_above_45(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        dash.click(dash.MODAL_UPDATE_CYCLE_CHECKBOX)
        el = dash.find_visible(dash.MODAL_CYCLE_LENGTH_INPUT)
        dash.set_react_input_value(el, "52")
        dash.click(dash.MODAL_SUBMIT_BTN)
        msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", el)
        assert msg != ""
        assert dash.is_visible(dash.MODAL_DIALOG)
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="VAL-007",
    module="Input Validation",
    name="LogPeriodModal notes textarea truncates or caps input at 500 characters",
    priority="Medium",
    preconditions="LogPeriodModal open.",
    steps=["Type 520 characters into modal notes via keyboard.", "Measure resulting value length."],
    expected_result="maxLength=500 prevents exceeding 500 characters.",
)
def test_val_007_period_notes_maxlength_500(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        el = dash.find_visible(dash.MODAL_NOTES)
        el.clear()
        el.send_keys("a" * 520)
        assert len(el.get_attribute("value") or "") == 500
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="VAL-008",
    module="Input Validation",
    name="Calendar disables clicking future date cells in the current month",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Navigate to next month where all days are future.", "Verify every day button is disabled."],
    expected_result="All future calendar date buttons have disabled attribute.",
)
def test_val_008_calendar_future_dates_disabled(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.go_next_month()
    disabled = cal.find_all(cal.DISABLED_FUTURE_DAY_CELLS)
    all_days = cal.find_all(cal.DAY_CELLS)
    assert len(disabled) == len(all_days) and len(disabled) >= 28


@register_test(
    test_id="VAL-009",
    module="Input Validation",
    name="Symptoms log date enforces max=today and rejects future dates",
    priority="Critical",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Set log date to future date.", "Attempt to submit."],
    expected_result="Future symptom log date is blocked by max constraint or backend 422.",
)
def test_val_009_symptoms_future_date_rejected(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    future = data_manager.future_date(3)
    sym.set_log_date(future)
    sym.click(sym.SAVE_BTN)
    el = sym.find_visible(sym.LOG_DATE_INPUT)
    msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", el)
    assert msg != "" or sym.is_visible(sym.ERROR_BANNER, timeout=3)
    assert not sym.is_visible(sym.SAVED_BANNER, timeout=1)


@register_test(
    test_id="VAL-010",
    module="Input Validation",
    name="Symptoms notes textarea enforces maxLength=500 on user typing",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Send 520 characters into notes textarea."],
    expected_result="Textarea caps length at exactly 500 characters.",
)
def test_val_010_symptoms_notes_maxlength_500(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    el = sym.find_visible(sym.NOTES_TEXTAREA)
    el.clear()
    el.send_keys("x" * 520)
    assert len(el.get_attribute("value") or "") == 500


@register_test(
    test_id="VAL-011",
    module="Input Validation",
    name="Profile rejects empty required Display Name on submit",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Clear Display Name input.", "Click Save Preferences."],
    expected_result="HTML5 required validation blocks empty display name and prevents save.",
)
def test_val_011_profile_empty_display_name_rejected(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.set_field(prof.DISPLAY_NAME_INPUT, "")
    prof.click(prof.SAVE_BTN)
    el = prof.find_visible(prof.DISPLAY_NAME_INPUT)
    assert auth_driver.execute_script("return arguments[0].validationMessage || '';", el) != ""
    assert not prof.is_visible(prof.STATUS_BANNER, timeout=1)


def _assert_profile_field_blocks_submit(auth_driver, prof: ProfilePage, locator, invalid_values: list[str]) -> None:
    el = prof.find_visible(locator)
    for bad in invalid_values:
        prof.set_field(locator, bad)
        prof.click(prof.SAVE_BTN)
        msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", el)
        assert msg != "", f"Expected validation rejection for value {bad!r}"
        assert not prof.is_visible(prof.STATUS_BANNER, timeout=1)


@register_test(
    test_id="VAL-012",
    module="Input Validation",
    name="Profile blocks submission for Default Cycle Length outside 21–45 days",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Attempt Save Preferences with Default Cycle Length = 20 and 46.", "Verify validation blocks both submits with no saved banner."],
    expected_result="Both out-of-range cycle lengths are rejected on submit.",
)
def test_val_012_profile_cycle_length_out_of_range_blocks_submit(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    _assert_profile_field_blocks_submit(auth_driver, prof, prof.CYCLE_LENGTH_INPUT, ["20", "46"])


@register_test(
    test_id="VAL-013",
    module="Input Validation",
    name="Edit-mode LogPeriodModal rejects end date earlier than locked start date on submit",
    priority="High",
    preconditions="Existing test period entry on /calendar.",
    steps=[
        "Create historical period on date D.",
        "Open Edit modal, set end_date = D - 2 days, submit.",
        "Verify validation message or modal error banner keeps dialog open.",
        "Delete test period in finally.",
    ],
    expected_result="Period edit rejects end_date earlier than start_date without corrupting record.",
    tags=["mutating"],
)
def test_val_013_edit_period_end_before_start_rejected(auth_driver, settings, data_manager):
    from utils.waits import wait_until

    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=350)
    earlier = (date.fromisoformat(start) - timedelta(days=2)).isoformat()
    note = data_manager.unique_note("VAL013")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        cal.edit_period_by_text(note)
        cal.set_date_input(cal.MODAL_END_DATE, earlier)
        cal.click(cal.MODAL_SUBMIT_BTN)
        end_el = cal.find_visible(cal.MODAL_END_DATE)
        msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", end_el)
        assert msg != "" or cal.is_visible(cal.MODAL_ERROR_BANNER, timeout=3)
        assert cal.is_visible(cal.MODAL_DIALOG)
    finally:
        cal.close_log_period_modal()
        cal.delete_period_by_text(note)


@register_test(
    test_id="VAL-014",
    module="Input Validation",
    name="Profile blocks submission for Default Period Length outside 2–10 days",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Attempt Save Preferences with Default Period Length = 1 and 11.", "Verify validation blocks both submits."],
    expected_result="Values outside 2–10 days are rejected on submit without saving.",
)
def test_val_014_profile_period_length_out_of_range_blocks_submit(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    _assert_profile_field_blocks_submit(auth_driver, prof, prof.PERIOD_LENGTH_INPUT, ["1", "11"])


@register_test(
    test_id="VAL-015",
    module="Input Validation",
    name="Edit-mode LogPeriodModal rejects future end date on submit",
    priority="High",
    preconditions="Existing test period entry on /calendar.",
    steps=[
        "Create historical period entry.",
        "Open Edit modal, enter future end date, submit.",
        "Verify validation rejects future end date and keeps modal open.",
        "Delete test period in finally.",
    ],
    expected_result="Future end date is blocked during period update.",
    tags=["mutating"],
)
def test_val_015_edit_period_future_end_date_rejected(auth_driver, settings, data_manager):
    from utils.waits import wait_until

    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=355)
    note = data_manager.unique_note("VAL015")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="light", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        cal.edit_period_by_text(note)
        cal.set_date_input(cal.MODAL_END_DATE, data_manager.future_date(5))
        cal.click(cal.MODAL_SUBMIT_BTN)
        end_el = cal.find_visible(cal.MODAL_END_DATE)
        msg = auth_driver.execute_script("return arguments[0].validationMessage || '';", end_el)
        assert msg != "" or cal.is_visible(cal.MODAL_ERROR_BANNER, timeout=3)
        assert cal.is_visible(cal.MODAL_DIALOG)
    finally:
        cal.close_log_period_modal()
        cal.delete_period_by_text(note)


@register_test(
    test_id="VAL-016",
    module="Input Validation",
    name="Profile blocks submission for Age outside 13–100 years",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Attempt Save Preferences with Age = 12 and 101.", "Verify validation blocks both submits."],
    expected_result="Out-of-range ages are rejected on submit with no saved banner.",
)
def test_val_016_profile_age_out_of_range_blocks_submit(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    _assert_profile_field_blocks_submit(auth_driver, prof, prof.AGE_INPUT, ["12", "101"])


@register_test(
    test_id="VAL-017",
    module="Input Validation",
    name="Profile React validation displays custom height range error banner when HTML5 check is bypassed",
    priority="High",
    preconditions="Authenticated session on /profile in Metric mode.",
    steps=[
        "Set form.noValidate = true to exercise ProfilePage.tsx handleSave JS height guard.",
        "Enter height = 80 cm and submit.",
        "Verify custom error banner mentions '100 and 230 cm' and no save occurs.",
    ],
    expected_result="React handleSave displays explicit height range error banner.",
)
def test_val_017_profile_custom_js_height_error_banner(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("metric")
    auth_driver.execute_script("document.querySelector('main form').noValidate = true;")
    prof.set_field(prof.HEIGHT_INPUT, "80")
    prof.click(prof.SAVE_BTN)
    err = prof.find_visible(prof.ERROR_BANNER).text
    assert "100 and 230 cm" in err
    assert not prof.is_visible(prof.STATUS_BANNER, timeout=1)


@register_test(
    test_id="VAL-018",
    module="Input Validation",
    name="Profile Metric mode blocks submission for Height outside 100–230 cm",
    priority="Medium",
    preconditions="Authenticated session on /profile in Metric mode.",
    steps=["Select Metric.", "Attempt Save Preferences with height = 95 cm and 240 cm."],
    expected_result="Both out-of-range metric heights are rejected on submit.",
)
def test_val_018_profile_height_metric_out_of_range_blocks_submit(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("metric")
    _assert_profile_field_blocks_submit(auth_driver, prof, prof.HEIGHT_INPUT, ["95", "240"])


@register_test(
    test_id="VAL-019",
    module="Input Validation",
    name="Profile React validation displays custom weight range error banner when HTML5 check is bypassed",
    priority="High",
    preconditions="Authenticated session on /profile in Imperial mode.",
    steps=[
        "Select Imperial and set form.noValidate = true to exercise ProfilePage.tsx weight guard.",
        "Enter weight = 40 lb and submit.",
        "Verify custom error banner mentions '66.2 and 551.1 lb' and no save occurs.",
    ],
    expected_result="React handleSave displays explicit Imperial weight range error banner.",
)
def test_val_019_profile_custom_js_weight_error_banner(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("imperial")
    auth_driver.execute_script("document.querySelector('main form').noValidate = true;")
    prof.set_field(prof.WEIGHT_INPUT, "40")
    prof.click(prof.SAVE_BTN)
    err = prof.find_visible(prof.ERROR_BANNER).text
    assert "66.2 and 551.1 lb" in err
    assert not prof.is_visible(prof.STATUS_BANNER, timeout=1)


@register_test(
    test_id="VAL-020",
    module="Input Validation",
    name="Profile Imperial mode blocks submission for Height outside 39.4–90.5 in",
    priority="Medium",
    preconditions="Authenticated session on /profile in Imperial mode.",
    steps=["Select Imperial.", "Attempt Save Preferences with height = 35 in and 95 in."],
    expected_result="Both out-of-range Imperial heights are blocked on submit.",
)
def test_val_020_profile_height_imperial_out_of_range(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("imperial")
    _assert_profile_field_blocks_submit(auth_driver, prof, prof.HEIGHT_INPUT, ["35", "95"])


@register_test(
    test_id="VAL-021",
    module="Input Validation",
    name="Profile Metric mode blocks submission for Weight outside 30–250 kg",
    priority="Medium",
    preconditions="Authenticated session on /profile in Metric mode.",
    steps=["Select Metric.", "Attempt Save Preferences with weight = 25 kg and 260 kg."],
    expected_result="Both out-of-range metric weights are blocked on submit.",
)
def test_val_021_profile_weight_metric_out_of_range(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("metric")
    _assert_profile_field_blocks_submit(auth_driver, prof, prof.WEIGHT_INPUT, ["25", "260"])


@register_test(
    test_id="VAL-022",
    module="Input Validation",
    name="Profile Imperial mode blocks submission for Weight outside 66.2–551.1 lb",
    priority="Medium",
    preconditions="Authenticated session on /profile in Imperial mode.",
    steps=["Select Imperial.", "Attempt Save Preferences with weight = 50 lb and 600 lb."],
    expected_result="Both out-of-range Imperial weights are blocked on submit.",
)
def test_val_022_profile_weight_imperial_out_of_range(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    prof.select_unit_system("imperial")
    _assert_profile_field_blocks_submit(auth_driver, prof, prof.WEIGHT_INPUT, ["50", "600"])


@register_test(
    test_id="VAL-023",
    module="Input Validation",
    name="Profile numeric inputs reject non-numeric alphabet characters",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Send 'abc' to Age input.", "Check resulting value."],
    expected_result="HTML5 type='number' rejects non-numeric text.",
)
def test_val_023_profile_number_inputs_reject_non_numeric(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    el = prof.find_visible(prof.AGE_INPUT)
    el.clear()
    el.send_keys("abc")
    assert (el.get_attribute("value") or "") == ""


@register_test(
    test_id="VAL-024",
    module="Input Validation",
    name="BioPulse chat input enforces maxLength=1500 characters",
    priority="Medium",
    preconditions="Authenticated session on /biopulse.",
    steps=["Open /biopulse.", "Inspect maxLength and send >1500 chars."],
    expected_result="Input enforces maxLength=1500.",
)
def test_val_024_biopulse_chat_maxlength_1500(auth_driver, settings):
    bp = BioPulsePage(auth_driver, settings)
    bp.open()
    el = bp.find_visible(bp.CHAT_INPUT)
    assert el.get_attribute("maxlength") == "1500"


@register_test(
    test_id="VAL-025",
    module="Input Validation",
    name="XSS script payload saved in symptom note renders safely as inert plain text",
    priority="Critical",
    preconditions="Authenticated session on /symptoms.",
    steps=["Save symptom note containing '<img src=x onerror=window.__pbXss=1>'.", "Verify window.__pbXss is undefined.", "Delete test entry."],
    expected_result="React escapes user text cleanly with zero script execution.",
    tags=["mutating"],
)
def test_val_025_xss_payload_rendered_inert_in_symptom_notes(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=170)
    payload = f"<img src=x onerror=window.__pbXss=1> {data_manager.run_tag[-4:]}"
    sym.open()
    try:
        sym.set_log_date(d1)
        sym.set_notes(payload)
        sym.save_entry()
        assert auth_driver.execute_script("return window.__pbXss === undefined;")
    finally:
        sym.delete_entry_by_date(d1)
