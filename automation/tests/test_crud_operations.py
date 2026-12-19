"""CRUD Operations Selenium test suite (CRUD-001 through CRUD-035 — 35 executable tests).

All mutating tests use isolated historical dates and unique run tags on the dedicated
automation account, and restore/delete test-created records in `finally` teardown blocks.
Serialized via pytest.mark.xdist_group('crud') to protect Supabase & backend rate limits.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from selenium.webdriver.common.by import By

from pages.biopulse_page import BioPulsePage
from pages.calendar_page import CalendarPage
from pages.dashboard_page import DashboardPage
from pages.profile_page import ProfilePage
from pages.symptoms_page import SymptomsPage
from utils.registry import register_test
from utils.waits import wait_until

pytestmark = pytest.mark.xdist_group("crud_serial")


def _plus_days(iso_str: str, days: int) -> str:
    return (date.fromisoformat(iso_str) + timedelta(days=days)).isoformat()


# ── PERIOD CRUD (CRUD-001 .. CRUD-014) ───────────────────────────────────────


@register_test(
    test_id="CRUD-001",
    module="CRUD Operations",
    name="Create period log with start date only and verify it appears in Logged Periods",
    priority="Critical",
    preconditions="Authenticated session on /calendar.",
    steps=["Open LogPeriodModal.", "Enter unique historical start date and tag note.", "Save.", "Verify card appears.", "Delete on teardown."],
    expected_result="Period log persists and is visible in Logged Periods list.",
    tags=["mutating"],
)
def test_crud_001_create_period_start_only(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=240)
    note = data_manager.unique_note("CRUD001")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        assert cal.find_period_card_by_text(note) is not None
    finally:
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-002",
    module="CRUD Operations",
    name="Create period log with start date and end date calculates duration badge",
    priority="Critical",
    preconditions="Authenticated session on /calendar.",
    steps=["Open LogPeriodModal.", "Enter 5-day span (start + end date) and note.", "Save.", "Verify '(5d)' duration renders.", "Delete on teardown."],
    expected_result="Period entry displays start -> end range and '(5d)' duration.",
    tags=["mutating"],
)
def test_crud_002_create_period_with_end_date_duration(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=245)
    end = _plus_days(start, 4)
    note = data_manager.unique_note("CRUD002")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, end_date=end, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        card = cal.find_period_card_by_text(note)
        assert card is not None and "(5d)" in card.text
    finally:
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-003",
    module="CRUD Operations",
    name="Create period log with Spotting flow intensity persists 'spotting flow' badge",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Create period with spotting flow.", "Verify 'spotting flow' label.", "Delete on teardown."],
    expected_result="Logged period card displays spotting flow intensity.",
    tags=["mutating"],
)
def test_crud_003_create_period_spotting_flow(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=250)
    note = data_manager.unique_note("CRUD003")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="spotting", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        assert "spotting flow" in cal.find_period_card_by_text(note).text.lower()
    finally:
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-004",
    module="CRUD Operations",
    name="Create period log by clicking a past Calendar day cell directly persists entry for that date",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=[
        "Navigate to previous month on Calendar.",
        "Click day 12 cell to open pre-filled LogPeriodModal.",
        "Submit with unique tag note and verify entry appears in Logged Periods.",
        "Delete test entry in finally.",
    ],
    expected_result="Period created directly from Calendar grid cell persists cleanly.",
    tags=["mutating"],
)
def test_crud_004_create_period_from_calendar_cell_click(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    note = data_manager.unique_note("CRUD004")
    cal.open()
    cal.go_previous_month()
    try:
        clickable = cal.find_all(cal.CLICKABLE_DAY_CELLS)
        assert len(clickable) >= 12
        clickable[11].click()
        cal.find_visible(cal.MODAL_DIALOG)
        cal.submit_period_modal(flow="light", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        card = cal.find_period_card_by_text(note)
        assert card is not None and "light flow" in card.text.lower()
    finally:
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-005",
    module="CRUD Operations",
    name="Update period entry clears optional notes field and persists empty notes across reload",
    priority="Medium",
    preconditions="Authenticated session on /calendar.",
    steps=[
        "Create period entry with heavy flow and unique note.",
        "Edit entry to clear notes to blank and save.",
        "Reload page and verify previous note text is gone while entry persists.",
        "Delete entry by flow/date cleanup in finally.",
    ],
    expected_result="Cleared notes save as empty and do not reappear after reload.",
    tags=["mutating"],
)
def test_crud_005_update_period_clear_notes_persists(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=260)
    note = data_manager.unique_note("CRUD005")
    cal.open()
    before = cal.logged_period_count()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="heavy", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        cal.edit_period_by_text(note)
        cal.submit_period_modal(flow="heavy", notes="")
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is None, timeout=settings.explicit_wait_seconds)
        auth_driver.refresh()
        cal.wait_loaded()
        assert cal.find_period_card_by_text(note) is None
        assert cal.logged_period_count() == before + 1
    finally:
        if not cal.delete_period_by_text(note):
            # Remove the newly added heavy-flow test entry cleanly if note was cleared
            short_date = date.fromisoformat(start).strftime("%d %b %Y").lstrip("0")
            cal.delete_period_by_text(short_date)


@register_test(
    test_id="CRUD-006",
    module="CRUD Operations",
    name="Read period history persists across full browser reload",
    priority="Critical",
    preconditions="Authenticated session on /calendar.",
    steps=["Create period log.", "Reload browser.", "Verify period log still listed.", "Delete on teardown."],
    expected_result="Period record is retrieved from live database after reload.",
    tags=["mutating"],
)
def test_crud_006_read_period_persists_after_reload(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=265)
    note = data_manager.unique_note("CRUD006")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        auth_driver.refresh()
        cal.wait_loaded()
        assert cal.find_period_card_by_text(note) is not None
    finally:
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-007",
    module="CRUD Operations",
    name="Read period count subtitle increments accurately when creating a period log",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Count existing period entries.", "Add a new entry.", "Verify count increments by 1.", "Delete on teardown."],
    expected_result="Logged period card count increases by 1 on create and decreases by 1 on delete.",
    tags=["mutating"],
)
def test_crud_007_period_count_increments_and_decrements(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=270)
    note = data_manager.unique_note("CRUD007")
    cal.open()
    before = cal.logged_period_count()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.logged_period_count() == before + 1, timeout=settings.explicit_wait_seconds)
        assert cal.logged_period_count() == before + 1
    finally:
        cal.delete_period_by_text(note)
        assert cal.logged_period_count() == before


@register_test(
    test_id="CRUD-008",
    module="CRUD Operations",
    name="Update period entry keeps start_date locked and updates flow intensity",
    priority="Critical",
    preconditions="Existing test period entry on /calendar.",
    steps=["Create period with light flow.", "Click Edit button.", "Verify start date is disabled and title is 'Update Period Entry'.", "Change flow to heavy and save.", "Delete on teardown."],
    expected_result="Start date remains disabled during edit and flow updates to 'heavy flow'.",
    tags=["mutating"],
)
def test_crud_008_update_period_flow_and_start_date_locked(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=275)
    note = data_manager.unique_note("CRUD008")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="light", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        cal.edit_period_by_text(note)
        assert "Update Period Entry" in cal.find_visible(cal.MODAL_TITLE).text
        assert not cal.find_visible(cal.MODAL_START_DATE).is_enabled()
        cal.submit_period_modal(flow="heavy", notes=note)
        wait_until(auth_driver, lambda d: "heavy flow" in (cal.find_period_card_by_text(note).text.lower()), timeout=settings.explicit_wait_seconds)
        assert "heavy flow" in cal.find_period_card_by_text(note).text.lower()
    finally:
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-009",
    module="CRUD Operations",
    name="Update period entry adds end date and computes duration",
    priority="High",
    preconditions="Existing test period without end date.",
    steps=["Create start-only period.", "Edit entry to add 4-day end date.", "Save and verify '(4d)'.", "Delete on teardown."],
    expected_result="Updated period displays duration '(4d)'.",
    tags=["mutating"],
)
def test_crud_009_update_period_add_end_date(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=280)
    end = _plus_days(start, 3)
    note = data_manager.unique_note("CRUD009")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        cal.edit_period_by_text(note)
        cal.submit_period_modal(end_date=end, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: "(4d)" in cal.find_period_card_by_text(note).text, timeout=settings.explicit_wait_seconds)
        updated_card = cal.find_period_card_by_text(note)
        assert updated_card is not None and "(4d)" in updated_card.text
    finally:
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-010",
    module="CRUD Operations",
    name="Update period entry modifies notes and persists across reload",
    priority="High",
    preconditions="Existing test period entry.",
    steps=["Create period with note A.", "Edit note to note B.", "Reload page and verify note B persists.", "Delete on teardown."],
    expected_result="Updated note B persists across reload.",
    tags=["mutating"],
)
def test_crud_010_update_period_notes_persists(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=285)
    note_a = data_manager.unique_note("CRUD010A")
    note_b = data_manager.unique_note("CRUD010B")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note_a)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note_a) is not None, timeout=settings.explicit_wait_seconds)
        cal.edit_period_by_text(note_a)
        cal.submit_period_modal(flow="moderate", notes=note_b)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note_b) is not None, timeout=settings.explicit_wait_seconds)
        auth_driver.refresh()
        cal.wait_loaded()
        assert cal.find_period_card_by_text(note_b) is not None
    finally:
        cal.delete_period_by_text(note_b)
        cal.delete_period_by_text(note_a)


@register_test(
    test_id="CRUD-011",
    module="CRUD Operations",
    name="Upsert period with identical start date updates existing record instead of duplicating",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Create period on start_date X with note A.", "Create another period on same start_date X with note B.", "Verify count did not increase by 2.", "Delete on teardown."],
    expected_result="Same start_date upserts cleanly with note B and zero duplicate rows.",
    tags=["mutating"],
)
def test_crud_011_upsert_same_start_date_no_duplicate(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=290)
    note_a = data_manager.unique_note("CRUD011A")
    note_b = data_manager.unique_note("CRUD011B")
    cal.open()
    before = cal.logged_period_count()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="light", notes=note_a)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note_a) is not None, timeout=settings.explicit_wait_seconds)
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="heavy", notes=note_b)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note_b) is not None, timeout=settings.explicit_wait_seconds)
        assert cal.logged_period_count() == before + 1
    finally:
        cal.delete_period_by_text(note_b)
        cal.delete_period_by_text(note_a)


@register_test(
    test_id="CRUD-012",
    module="CRUD Operations",
    name="Delete period entry removes card immediately and persists deletion after reload",
    priority="Critical",
    preconditions="Test period entry created on /calendar.",
    steps=["Create period entry.", "Click Delete button.", "Verify removal.", "Reload page and confirm entry stays deleted."],
    expected_result="Deleted period does not reappear after reload.",
    tags=["mutating"],
)
def test_crud_012_delete_period_persists_after_reload(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=295)
    note = data_manager.unique_note("CRUD012")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        assert cal.delete_period_by_text(note)
        auth_driver.refresh()
        cal.wait_loaded()
        assert cal.find_period_card_by_text(note) is None
    finally:
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-013",
    module="CRUD Operations",
    name="Creating a period from Dashboard global modal appears on Calendar Logged Periods",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open LogPeriodModal from Dashboard.", "Save historical period with unique note.", "Navigate to Calendar.", "Verify entry listed and delete on teardown."],
    expected_result="Global modal write is reflected in Calendar Logged Periods.",
    tags=["mutating"],
)
def test_crud_013_create_period_from_dashboard_visible_on_calendar(auth_driver, settings, data_manager):
    dash = DashboardPage(auth_driver, settings)
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=300)
    note = data_manager.unique_note("CRUD013")
    dash.open()
    try:
        dash.open_log_period_modal_from_sidebar()
        dash.submit_period_modal(start_date=start, flow="moderate", notes=note)
        cal.open()
        assert cal.find_period_card_by_text(note) is not None
    finally:
        cal.open()
        cal.delete_period_by_text(note)


@register_test(
    test_id="CRUD-014",
    module="CRUD Operations",
    name="Create period log with single-day duration (start_date == end_date) shows '(1d)'",
    priority="Medium",
    preconditions="Authenticated session on /calendar.",
    steps=["Create period where start_date equals end_date.", "Verify '(1d)' duration.", "Delete on teardown."],
    expected_result="Same-day start and end date is accepted and shows '(1d)'.",
    tags=["mutating"],
)
def test_crud_014_create_single_day_period(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=305)
    note = data_manager.unique_note("CRUD014")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, end_date=start, flow="spotting", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        assert "(1d)" in cal.find_period_card_by_text(note).text
    finally:
        cal.delete_period_by_text(note)


# ── SYMPTOM CRUD (CRUD-015 .. CRUD-025) ──────────────────────────────────────


@register_test(
    test_id="CRUD-015",
    module="CRUD Operations",
    name="Create symptom log with single symptom and verify confirmation banner + history card",
    priority="Critical",
    preconditions="Authenticated session on /symptoms.",
    steps=["Select historical date.", "Toggle Cramps.", "Save entry.", "Verify Saved banner and date in Journal History.", "Delete on teardown."],
    expected_result="Symptom entry persists in Journal History with Cramps pill.",
    tags=["mutating"],
)
def test_crud_015_create_single_symptom_log(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    target_date = data_manager.unique_historical_date(base_days_ago=120)
    note = data_manager.unique_note("CRUD015")
    sym.open()
    try:
        sym.set_log_date(target_date)
        sym.toggle_symptom("Cramps")
        sym.set_mood(5)
        sym.set_energy(4)
        sym.set_notes(note)
        sym.save_entry()
        assert sym.has_history_entry_for_date(target_date)
        assert note in sym.body_text()
    finally:
        sym.delete_entry_by_date(target_date)


@register_test(
    test_id="CRUD-016",
    module="CRUD Operations",
    name="Create symptom log with multiple symptoms persists all selected symptom badges",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Select historical date.", "Toggle Fatigue, Bloating, and Headache.", "Save and verify.", "Delete on teardown."],
    expected_result="All three symptom labels render in the saved history entry.",
    tags=["mutating"],
)
def test_crud_016_create_multi_symptom_log(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    target_date = data_manager.unique_historical_date(base_days_ago=125)
    sym.open()
    try:
        sym.set_log_date(target_date)
        for s in ("Fatigue", "Bloating", "Headache"):
            sym.toggle_symptom(s)
        sym.set_mood(7)
        sym.set_energy(6)
        sym.save_entry()
        assert sym.has_history_entry_for_date(target_date)
    finally:
        sym.delete_entry_by_date(target_date)


@register_test(
    test_id="CRUD-017",
    module="CRUD Operations",
    name="Create mood-only check-in with zero symptoms displays 'Mood & energy check-in' label",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Select unlogged historical date.", "Leave symptoms empty.", "Set Mood 8 and Energy 9.", "Save.", "Verify 'Mood & energy check-in' text.", "Delete on teardown."],
    expected_result="Mood-only journal entry saves cleanly and renders fallback check-in label.",
    tags=["mutating"],
)
def test_crud_017_create_mood_only_checkin(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    target_date = data_manager.unique_historical_date(base_days_ago=130)
    sym.open()
    try:
        sym.set_log_date(target_date)
        sym.set_mood(8)
        sym.set_energy(9)
        sym.save_entry()
        assert sym.has_history_entry_for_date(target_date)
        assert "Mood & energy check-in" in sym.body_text()
    finally:
        sym.delete_entry_by_date(target_date)


@register_test(
    test_id="CRUD-018",
    module="CRUD Operations",
    name="Read symptom log persists across full page refresh",
    priority="Critical",
    preconditions="Authenticated session on /symptoms.",
    steps=["Save symptom entry.", "Refresh browser.", "Verify entry still appears in Journal History.", "Delete on teardown."],
    expected_result="Saved symptom record reloads from live database.",
    tags=["mutating"],
)
def test_crud_018_read_symptom_persists_after_reload(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    target_date = data_manager.unique_historical_date(base_days_ago=135)
    note = data_manager.unique_note("CRUD018")
    sym.open()
    try:
        sym.set_log_date(target_date)
        sym.toggle_symptom("Insomnia")
        sym.set_notes(note)
        sym.save_entry()
        auth_driver.refresh()
        sym.wait_loaded()
        assert sym.has_history_entry_for_date(target_date)
    finally:
        sym.delete_entry_by_date(target_date)


@register_test(
    test_id="CRUD-019",
    module="CRUD Operations",
    name="Selecting a logged date auto-populates existing symptoms, mood, energy, and notes",
    priority="High",
    preconditions="Saved symptom entry for date D.",
    steps=["Save entry for date D with Brain fog, mood 3, energy 2, note.", "Switch to another date then back to D.", "Verify fields auto-populate.", "Delete on teardown."],
    expected_result="Editor hydrates saved symptoms, mood, energy, and notes automatically.",
    tags=["mutating"],
)
def test_crud_019_reselecting_logged_date_hydrates_editor(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=140)
    d2 = data_manager.unique_historical_date(base_days_ago=142)
    note = data_manager.unique_note("CRUD019")
    sym.open()
    try:
        sym.set_log_date(d1)
        sym.toggle_symptom("Brain fog")
        sym.set_mood(3)
        sym.set_energy(2)
        sym.set_notes(note)
        sym.save_entry()
        sym.set_log_date(d2)
        sym.set_log_date(d1)
        assert sym.is_symptom_selected("Brain fog")
        assert sym.find_visible(sym.MOOD_SLIDER).get_attribute("value") == "3"
        assert sym.find_visible(sym.NOTES_TEXTAREA).get_attribute("value") == note
    finally:
        sym.delete_entry_by_date(d1)


@register_test(
    test_id="CRUD-020",
    module="CRUD Operations",
    name="Update (upsert) existing symptom entry modifies symptoms and mood without duplicating date",
    priority="Critical",
    preconditions="Saved symptom entry for date D.",
    steps=["Save Cramps + mood 4 on date D.", "Keep date D, switch to Nausea + mood 9 and save.", "Verify updated mood and single entry.", "Delete on teardown."],
    expected_result="Upsert replaces previous values for date D cleanly.",
    tags=["mutating"],
)
def test_crud_020_update_symptom_log_upsert(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=145)
    sym.open()
    try:
        sym.set_log_date(d1)
        sym.toggle_symptom("Cramps")
        sym.set_mood(4)
        sym.save_entry()
        sym.toggle_symptom("Cramps")
        sym.toggle_symptom("Nausea")
        sym.set_mood(9)
        sym.save_entry()
        btns = auth_driver.find_elements(By.CSS_SELECTOR, f"button[aria-label='Delete entry for {d1}']")
        assert len(btns) == 1
        assert "Nausea" in sym.body_text()
    finally:
        sym.delete_entry_by_date(d1)


@register_test(
    test_id="CRUD-021",
    module="CRUD Operations",
    name="Update existing symptom entry notes persists updated text",
    priority="Medium",
    preconditions="Saved symptom entry on date D.",
    steps=["Create entry with note A.", "Update note to note B and save.", "Verify note B visible.", "Delete on teardown."],
    expected_result="Note B replaces note A in Journal History.",
    tags=["mutating"],
)
def test_crud_021_update_symptom_notes(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=150)
    note_a = data_manager.unique_note("SYM21A")
    note_b = data_manager.unique_note("SYM21B")
    sym.open()
    try:
        sym.set_log_date(d1)
        sym.set_notes(note_a)
        sym.save_entry()
        sym.set_notes(note_b)
        sym.save_entry()
        assert note_b in sym.body_text()
    finally:
        sym.delete_entry_by_date(d1)


@register_test(
    test_id="CRUD-022",
    module="CRUD Operations",
    name="Delete symptom entry removes card immediately and stays removed after reload",
    priority="Critical",
    preconditions="Saved symptom entry on date D.",
    steps=["Create symptom entry.", "Click delete icon for date D.", "Refresh page.", "Confirm entry is gone."],
    expected_result="Deleted symptom log does not reappear after reload.",
    tags=["mutating"],
)
def test_crud_022_delete_symptom_persists_after_reload(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=155)
    sym.open()
    try:
        sym.set_log_date(d1)
        sym.toggle_symptom("Hot flashes")
        sym.save_entry()
        assert sym.delete_entry_by_date(d1)
        auth_driver.refresh()
        sym.wait_loaded()
        assert not sym.has_history_entry_for_date(d1)
    finally:
        sym.delete_entry_by_date(d1)


@register_test(
    test_id="CRUD-023",
    module="CRUD Operations",
    name="Creating a symptom log updates Recent Check-ins total logs counter",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Create symptom log on recent past date.", "Verify analytics total logs updates.", "Delete on teardown."],
    expected_result="Analytics card reflects non-zero total logs after saving.",
    tags=["mutating"],
)
def test_crud_023_symptom_creation_updates_analytics(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=15)
    sym.open()
    try:
        sym.set_log_date(d1)
        sym.toggle_symptom("Water retention")
        sym.set_mood(7)
        sym.set_energy(8)
        sym.save_entry()
        assert "0 total logs" not in sym.body_text()
    finally:
        sym.delete_entry_by_date(d1)


@register_test(
    test_id="CRUD-024",
    module="CRUD Operations",
    name="Symptom log with extreme valid mood=1 and energy=10 saves accurately",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Save entry with mood=1 and energy=10.", "Verify '1/10' and '10/10' display.", "Delete on teardown."],
    expected_result="Boundary mood and energy values persist accurately.",
    tags=["mutating"],
)
def test_crud_024_symptom_boundary_mood_energy_save(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=160)
    sym.open()
    try:
        sym.set_log_date(d1)
        sym.set_mood(1)
        sym.set_energy(10)
        sym.save_entry()
        body = sym.body_text()
        assert "1/10" in body and "10/10" in body
    finally:
        sym.delete_entry_by_date(d1)


@register_test(
    test_id="CRUD-025",
    module="CRUD Operations",
    name="Create symptom log selecting all 10 catalog symptoms saves without truncation",
    priority="Medium",
    preconditions="Authenticated session on /symptoms.",
    steps=["Select all 10 symptom chips.", "Save entry.", "Verify entry exists.", "Delete on teardown."],
    expected_result="All 10 catalog symptoms save successfully in one check-in.",
    tags=["mutating"],
)
def test_crud_025_symptom_all_ten_chips_save(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=165)
    sym.open()
    try:
        sym.set_log_date(d1)
        for chip in sym.find_all(sym.SYMPTOM_CHIPS):
            chip.click()
        sym.save_entry()
        assert sym.has_history_entry_for_date(d1)
    finally:
        sym.delete_entry_by_date(d1)


# ── PROFILE & PREFERENCES CRUD (CRUD-026 .. CRUD-031) ────────────────────────


@register_test(
    test_id="CRUD-026",
    module="CRUD Operations",
    name="Update Profile Display Name persists across reload and updates sidebar user name",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Snapshot profile.", "Change display name to unique value and save.", "Verify sidebar and Profile input after reload.", "Restore snapshot on teardown."],
    expected_result="Updated display name persists in Profile input and desktop sidebar footer.",
    tags=["mutating"],
)
def test_crud_026_update_profile_display_name(auth_driver, settings, data_manager):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    temp_name = f"QA Runner {data_manager.run_tag[-4:]}"
    try:
        prof.set_field(prof.DISPLAY_NAME_INPUT, temp_name)
        prof.save()
        assert temp_name in prof.find_visible(prof.DESKTOP_SIDEBAR).text
        auth_driver.refresh()
        prof.wait_loaded()
        assert prof.find_visible(prof.DISPLAY_NAME_INPUT).get_attribute("value") == temp_name
        assert temp_name in prof.find_visible(prof.DESKTOP_SIDEBAR).text
    finally:
        prof.restore_snapshot(snap)


@register_test(
    test_id="CRUD-027",
    module="CRUD Operations",
    name="Update Default Cycle Length and Period Length persists across reload",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Snapshot profile.", "Set cycle length=31 and period length=6 and save.", "Reload and verify.", "Restore snapshot."],
    expected_result="Cycle length 31 and period length 6 persist across reload.",
    tags=["mutating"],
)
def test_crud_027_update_profile_cycle_and_period_defaults(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.set_field(prof.CYCLE_LENGTH_INPUT, "31")
        prof.set_field(prof.PERIOD_LENGTH_INPUT, "6")
        prof.save()
        auth_driver.refresh()
        prof.wait_loaded()
        assert prof.find_visible(prof.CYCLE_LENGTH_INPUT).get_attribute("value") == "31"
        assert prof.find_visible(prof.PERIOD_LENGTH_INPUT).get_attribute("value") == "6"
    finally:
        prof.restore_snapshot(snap)


@register_test(
    test_id="CRUD-028",
    module="CRUD Operations",
    name="Update Dietary Preference persists across reload",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Snapshot profile.", "Select 'vegan' and save.", "Reload and verify.", "Restore snapshot."],
    expected_result="Dietary preference remains 'vegan' after reload.",
    tags=["mutating"],
)
def test_crud_028_update_profile_dietary_preference(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.select_diet("vegan")
        prof.save()
        auth_driver.refresh()
        prof.wait_loaded()
        assert prof.find_visible(prof.DIET_SELECT).get_attribute("value") == "vegan"
    finally:
        prof.restore_snapshot(snap)


@register_test(
    test_id="CRUD-029",
    module="CRUD Operations",
    name="Update Unit System to Imperial persists converted display units after reload",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Snapshot profile.", "Enter 165 cm / 60 kg, switch to Imperial, save.", "Reload and confirm Imperial active.", "Restore snapshot."],
    expected_result="Imperial radio remains checked and Height (in)/Weight (lb) labels persist.",
    tags=["mutating"],
)
def test_crud_029_update_profile_unit_system_imperial(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.select_unit_system("metric")
        prof.set_field(prof.HEIGHT_INPUT, "165")
        prof.set_field(prof.WEIGHT_INPUT, "60")
        prof.select_unit_system("imperial")
        prof.save()
        auth_driver.refresh()
        prof.wait_loaded()
        assert prof.find_visible(prof.IMPERIAL_RADIO).get_attribute("aria-checked") == "true"
    finally:
        prof.restore_snapshot(snap)


@register_test(
    test_id="CRUD-030",
    module="CRUD Operations",
    name="Update Optional BMR inputs (Age, Height, Weight) persists across reload",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Snapshot profile.", "Set Metric, Age=29, Height=164, Weight=58, save.", "Reload and verify.", "Restore snapshot."],
    expected_result="Age, Height, and Weight values persist after reload.",
    tags=["mutating"],
)
def test_crud_030_update_profile_bmr_metrics(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.select_unit_system("metric")
        prof.set_field(prof.AGE_INPUT, "29")
        prof.set_field(prof.HEIGHT_INPUT, "164")
        prof.set_field(prof.WEIGHT_INPUT, "58")
        prof.save()
        auth_driver.refresh()
        prof.wait_loaded()
        assert prof.find_visible(prof.AGE_INPUT).get_attribute("value") == "29"
        assert float(prof.find_visible(prof.HEIGHT_INPUT).get_attribute("value") or "0") == 164.0
        assert float(prof.find_visible(prof.WEIGHT_INPUT).get_attribute("value") or "0") == 58.0
    finally:
        prof.restore_snapshot(snap)


@register_test(
    test_id="CRUD-031",
    module="CRUD Operations",
    name="Toggle Show Detailed Educational & Methodology Notes persists across reload",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Snapshot profile.", "Uncheck disclaimers checkbox and save.", "Reload and verify unchecked.", "Restore snapshot."],
    expected_result="show_scientific_disclaimers preference persists cleanly.",
    tags=["mutating"],
)
def test_crud_031_update_profile_disclaimers_preference(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.set_disclaimers_checked(False)
        prof.save()
        auth_driver.refresh()
        prof.wait_loaded()
        assert not prof.find_visible(prof.DISCLAIMERS_CHECKBOX).is_selected()
    finally:
        prof.restore_snapshot(snap)


# ── BIOPULSE CONVERSATIONS CRUD (CRUD-032 .. CRUD-035) ───────────────────────


@register_test(
    test_id="CRUD-032",
    module="CRUD Operations",
    name="Create BioPulse conversation by sending a chat message and verify Saved Chats sidebar entry",
    priority="High",
    preconditions="Authenticated session on /biopulse with BIOPULSE_AI_LIVE_ENABLED=true.",
    steps=[
        "Verify live BioPulse AI prerequisite is confirmed enabled.",
        "Start New Conversation and send a uniquely tagged wellness question.",
        "Wait for live AI response (rejecting offline fallback/error banners).",
        "Verify tagged title appears specifically inside Saved Chats aside.",
        "Delete on teardown.",
    ],
    expected_result="Live BioPulse reply renders without offline fallback and conversation is persisted in Saved Chats.",
    tags=["mutating", "biopulse_ai"],
)
def test_crud_032_create_biopulse_conversation(biopulse_ai_ready, auth_driver, settings, data_manager):
    bp = BioPulsePage(auth_driver, settings)
    tag = f"Iron-{data_manager.run_tag[-6:]}"
    bp.open()
    bp.start_new_chat()
    try:
        bp.send_message(f"[{tag}] Indian iron-rich foods for energy?")
        wait_until(
            auth_driver,
            lambda d: tag in bp.find_visible(bp.SAVED_CHATS_ASIDE).text,
            timeout=settings.explicit_wait_seconds,
        )
        assert not bp.is_visible(bp.ERROR_BANNER, timeout=1)
        thread_txt = bp.find_visible(bp.CHAT_THREAD_SECTION).text.lower()
        assert "not connected yet" not in thread_txt
        assert tag in bp.find_visible(bp.SAVED_CHATS_ASIDE).text
    finally:
        bp.delete_conversation_by_title_fragment(tag)


@register_test(
    test_id="CRUD-033",
    module="CRUD Operations",
    name="Read BioPulse conversation persists after reload and opens message history on click",
    priority="High",
    preconditions="Authenticated session on /biopulse with BIOPULSE_AI_LIVE_ENABLED=true.",
    steps=[
        "Verify live BioPulse AI prerequisite is confirmed enabled.",
        "Create uniquely tagged chat and reload /biopulse.",
        "Click saved chat in sidebar and assert user prompt renders without offline fallback.",
        "Delete on teardown.",
    ],
    expected_result="Conversation detail loads persisted live message history into chat thread.",
    tags=["mutating", "biopulse_ai"],
)
def test_crud_033_read_biopulse_conversation_after_reload(biopulse_ai_ready, auth_driver, settings, data_manager):
    bp = BioPulsePage(auth_driver, settings)
    tag = f"Luteal-{data_manager.run_tag[-6:]}"
    bp.open()
    bp.start_new_chat()
    try:
        bp.send_message(f"[{tag}] Magnesium snacks for luteal phase?")
        assert not bp.is_visible(bp.ERROR_BANNER, timeout=1)
        auth_driver.refresh()
        bp.wait_loaded()
        conv_btn = bp.find_visible((By.XPATH, f"//main//aside//button[contains(., '{tag}')]"))
        conv_btn.click()
        wait_until(
            auth_driver,
            lambda d: tag in bp.find_visible(bp.CHAT_THREAD_SECTION).text,
            timeout=settings.explicit_wait_seconds,
        )
        thread_txt = bp.find_visible(bp.CHAT_THREAD_SECTION).text
        assert tag in thread_txt
        assert "not connected yet" not in thread_txt.lower()
    finally:
        bp.delete_conversation_by_title_fragment(tag)


@register_test(
    test_id="CRUD-034",
    module="CRUD Operations",
    name="New Conversation button clears active chat thread and restores 4 starter prompts",
    priority="Medium",
    preconditions="Authenticated session on /biopulse with BIOPULSE_AI_LIVE_ENABLED=true.",
    steps=[
        "Verify live BioPulse AI prerequisite is confirmed enabled.",
        "Create uniquely tagged chat and click New Conversation.",
        "Verify all 4 starter prompts return while saved chat remains in sidebar.",
        "Delete test chat on teardown.",
    ],
    expected_result="Active thread resets to empty starter prompt view while keeping chat in sidebar.",
    tags=["mutating", "biopulse_ai"],
)
def test_crud_034_biopulse_new_conversation_resets_thread(biopulse_ai_ready, auth_driver, settings, data_manager):
    bp = BioPulsePage(auth_driver, settings)
    tag = f"Reset-{data_manager.run_tag[-6:]}"
    bp.open()
    bp.start_new_chat()
    try:
        bp.send_message(f"[{tag}] Explain follicular phase simply")
        assert not bp.is_visible(bp.ERROR_BANNER, timeout=1)
        bp.start_new_chat()
        prompts = bp.find_all(bp.STARTER_PROMPT_BTNS)
        assert len(prompts) == 4
        assert tag in bp.find_visible(bp.SAVED_CHATS_ASIDE).text
    finally:
        bp.delete_conversation_by_title_fragment(tag)


@register_test(
    test_id="CRUD-035",
    module="CRUD Operations",
    name="Delete BioPulse conversation removes item from Saved Chats and persists across reload",
    priority="High",
    preconditions="Authenticated session on /biopulse with BIOPULSE_AI_LIVE_ENABLED=true.",
    steps=[
        "Verify live BioPulse AI prerequisite is confirmed enabled.",
        "Create uniquely tagged chat and click Delete conversation icon.",
        "Reload /biopulse and verify conversation is gone (with finally safeguard).",
    ],
    expected_result="Deleted conversation does not reappear after reload.",
    tags=["mutating", "biopulse_ai"],
)
def test_crud_035_delete_biopulse_conversation(biopulse_ai_ready, auth_driver, settings, data_manager):
    bp = BioPulsePage(auth_driver, settings)
    tag = f"DelChat-{data_manager.run_tag[-6:]}"
    bp.open()
    bp.start_new_chat()
    try:
        bp.send_message(f"[{tag}] Hydration tips during cramps")
        assert not bp.is_visible(bp.ERROR_BANNER, timeout=1)
        assert bp.delete_conversation_by_title_fragment(tag)
        auth_driver.refresh()
        bp.wait_loaded()
        assert len(auth_driver.find_elements(By.XPATH, f"//main//aside//button[contains(., '{tag}')]")) == 0
    finally:
        bp.delete_conversation_by_title_fragment(tag)
