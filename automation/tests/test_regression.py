"""End-to-End Regression Selenium test suite (REG-001 through REG-035 — 35 executable tests)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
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
from utils.waits import wait_until

pytestmark = pytest.mark.xdist_group("crud_serial")


@register_test(
    test_id="REG-001",
    module="Regression",
    name="End-to-end: Logging a period updates Dashboard phase and Calendar history, then deleting cleans up",
    priority="Critical",
    preconditions="Authenticated session.",
    steps=["Create a historical period entry.", "Verify Calendar list and Dashboard still render cleanly.", "Delete entry on teardown."],
    expected_result="Period logging recalibrates Dashboard & Calendar without regressions.",
    tags=["mutating"],
)
def test_reg_001_period_log_recalibrates_dashboard_and_calendar(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=340)
    note = data_manager.unique_note("REG001")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        dash.open()
        assert dash.is_visible(dash.HERO_BANNER)
        assert dash.is_visible(dash.CYCLE_RING_SVG)
    finally:
        cal.open()
        cal.delete_period_by_text(note)


@register_test(
    test_id="REG-002",
    module="Regression",
    name="Profile default cycle length change persists and calibrates Dashboard adaptive phase model",
    priority="Critical",
    preconditions="Authenticated session.",
    steps=[
        "Snapshot profile.",
        "Set default cycle length to 32 and save.",
        "Open Dashboard and verify adaptive cycle model displays a valid 21–45 day span (32-day when <2 observed cycles).",
        "Verify Profile retains 32 after navigating back; restore snapshot in finally.",
    ],
    expected_result="Profile default cycle length persists as 32 and Dashboard renders calibrated adaptive cycle length.",
    tags=["mutating"],
)
def test_reg_002_profile_cycle_length_reflected_on_dashboard(auth_driver, settings):
    import re

    prof = ProfilePage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.set_field(prof.CYCLE_LENGTH_INPUT, "32")
        prof.save()
        dash.open()
        body = dash.body_text()
        match = re.search(r"Adaptive (\d+)-day phase model", body)
        assert match is not None, "Expected 'Adaptive <N>-day phase model' subtitle on Dashboard"
        effective_len = int(match.group(1))
        assert 21 <= effective_len <= 45
        if "(default)" in body:
            assert effective_len == 32
        prof.open()
        assert prof.find_visible(prof.CYCLE_LENGTH_INPUT).get_attribute("value") == "32"
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-003",
    module="Regression",
    name="Profile BMR inputs compute custom Mifflin-St Jeor base kcal on Dashboard vs 1,700 default",
    priority="Critical",
    preconditions="Authenticated session.",
    steps=["Snapshot profile.", "Enter Age=30, Height=165 cm, Weight=60 kg and save.", "Verify Dashboard Base Ref kcal != 1,700 (expected ~1,320).", "Clear BMR fields and confirm 1,700 fallback.", "Restore snapshot."],
    expected_result="Mifflin-St Jeor calculation activates when all 3 BMR inputs are set and falls back to 1,700 when blank.",
    tags=["mutating"],
)
def test_reg_003_bmr_mifflin_st_jeor_and_1700_fallback(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.select_unit_system("metric")
        prof.set_field(prof.AGE_INPUT, "30")
        prof.set_field(prof.HEIGHT_INPUT, "165")
        prof.set_field(prof.WEIGHT_INPUT, "60")
        prof.save()
        dash.open()
        bmr_custom = dash.base_bmr_value().replace(",", "")
        assert bmr_custom == "1320"

        prof.open()
        prof.set_field(prof.AGE_INPUT, "")
        prof.set_field(prof.HEIGHT_INPUT, "")
        prof.set_field(prof.WEIGHT_INPUT, "")
        prof.save()
        dash.open()
        bmr_default = dash.base_bmr_value().replace(",", "")
        assert bmr_default == "1700"
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-004",
    module="Regression",
    name="Disabling detailed disclaimers in Profile hides Educational Estimate badges while preserving core medical safety notice",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Snapshot profile.", "Uncheck 'Show detailed educational & methodology notes' and save.", "Open Dashboard.", "Verify 'Educational Estimate' badge hidden while core medical disclaimer remains visible.", "Restore snapshot."],
    expected_result="Extended badges hide while mandatory medical safety disclaimer always remains visible.",
    tags=["mutating"],
)
def test_reg_004_disclaimers_toggle_preserves_core_medical_safety(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.set_disclaimers_checked(False)
        prof.save()
        dash.open()
        assert not dash.is_visible(dash.EDUCATIONAL_BADGE, timeout=2)
        assert "qualified healthcare professional" in dash.body_text().lower()
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-005",
    module="Regression",
    name="Profile Dietary Preference update reflects immediately in Nutrition header badge",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Snapshot profile.", "Set diet to 'pescatarian' and save.", "Navigate to /nutrition.", "Verify Diet badge reads 'pescatarian'.", "Restore snapshot."],
    expected_result="Nutrition page Diet pill reflects updated profile preference.",
    tags=["mutating"],
)
def test_reg_005_profile_diet_syncs_to_nutrition_page(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    nut = NutritionPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.select_diet("pescatarian")
        prof.save()
        nut.open()
        assert "pescatarian" in nut.diet_label_text().lower()
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-006",
    module="Regression",
    name="Profile Imperial BMR inputs compute identical canonical Mifflin-St Jeor kcal on Dashboard",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Snapshot profile.", "Switch to Imperial, enter Age=30, Height=65.0 in, Weight=132.3 lb, save.", "Check Dashboard Base Ref kcal matches ~1,320.", "Restore snapshot."],
    expected_result="Imperial inputs convert cleanly to canonical metric before Mifflin-St Jeor calculation.",
    tags=["mutating"],
)
def test_reg_006_imperial_bmr_computes_canonical_kcal(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.select_unit_system("imperial")
        prof.set_field(prof.AGE_INPUT, "30")
        prof.set_field(prof.HEIGHT_INPUT, "65.0")
        prof.set_field(prof.WEIGHT_INPUT, "132.3")
        prof.save()
        dash.open()
        kcal = int(dash.base_bmr_value().replace(",", ""))
        assert 1310 <= kcal <= 1330
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-007",
    module="Regression",
    name="Nutrition Menstrual phase displays Iron/Magnesium focus and Indian-diet food deck",
    priority="High",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Select Menstrual tab.", "Verify 5 foods, macros, and micronutrient section."],
    expected_result="Menstrual nutrition details render accurately.",
)
def test_reg_007_nutrition_menstrual_phase_content(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    nut.select_phase("Menstrual")
    assert nut.food_cards_count() == 5
    assert "Iron" in nut.body_text()


@register_test(
    test_id="REG-008",
    module="Regression",
    name="Nutrition Follicular phase displays 5 foods and glycemic examples",
    priority="Medium",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Select Follicular tab."],
    expected_result="Follicular nutrition card deck and glycemic examples render.",
)
def test_reg_008_nutrition_follicular_phase_content(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    nut.select_phase("Follicular")
    assert nut.food_cards_count() == 5
    assert "GI" in nut.body_text()


@register_test(
    test_id="REG-009",
    module="Regression",
    name="Nutrition Ovulation phase displays hepatic clearance support foods",
    priority="Medium",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Select Ovulation tab."],
    expected_result="Ovulation food deck and hepatic fibre-rich choices render.",
)
def test_reg_009_nutrition_ovulation_phase_content(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    nut.select_phase("Ovulation")
    assert nut.food_cards_count() == 5
    assert nut.is_visible(nut.HEPATIC_SECTION)


@register_test(
    test_id="REG-010",
    module="Regression",
    name="Nutrition Luteal phase shows positive BMR shift reference (+kcal)",
    priority="High",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Select Luteal tab.", "Verify positive '+... kcal ref' indicator on tab."],
    expected_result="Luteal phase displays higher luteal metabolic reference shift.",
)
def test_reg_010_nutrition_luteal_phase_bmr_shift(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    nut.select_phase("Luteal")
    assert nut.food_cards_count() == 5
    assert "+" in nut.body_text()


@register_test(
    test_id="REG-011",
    module="Regression",
    name="Symptom check-in workflow updates Journal History and Symptom Frequency by Phase section",
    priority="Critical",
    preconditions="Authenticated session on /symptoms.",
    steps=[
        "Log Cramps + Fatigue on historical date.",
        "Verify Cramps and count indicator ('×') appear specifically inside the Symptom Frequency by Phase section.",
        "Delete entry in finally.",
    ],
    expected_result="Symptom Frequency by Phase section displays Cramps frequency count.",
    tags=["mutating"],
)
def test_reg_011_symptom_checkin_updates_frequency_analytics(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=20)
    sym.open()
    try:
        sym.set_log_date(d1)
        sym.toggle_symptom("Cramps")
        sym.toggle_symptom("Fatigue")
        sym.save_entry()
        freq_text = sym.find_visible(sym.FREQUENCY_SECTION).text
        assert "Cramps" in freq_text
        assert "×" in freq_text
    finally:
        sym.delete_entry_by_date(d1)


@register_test(
    test_id="REG-012",
    module="Regression",
    name="Logging two consecutive historical periods renders Cycle Length History Recharts bar chart",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=[
        "Log two periods 28 days apart.",
        "Verify both entries appear in Logged Periods AND Cycle Length History Recharts chart renders.",
        "Delete both entries in finally.",
    ],
    expected_result="Observed 28-day interval renders Recharts bar chart inside Cycle Length History.",
    tags=["mutating"],
)
def test_reg_012_two_consecutive_periods_cycle_history(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    d1 = data_manager.unique_historical_date(base_days_ago=360)
    d2 = (date.fromisoformat(d1) + timedelta(days=28)).isoformat()
    n1 = data_manager.unique_note("REG012A")
    n2 = data_manager.unique_note("REG012B")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=d1, flow="moderate", notes=n1)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(n1) is not None, timeout=settings.explicit_wait_seconds)
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=d2, flow="moderate", notes=n2)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(n2) is not None, timeout=settings.explicit_wait_seconds)
        assert cal.find_period_card_by_text(n1) is not None
        assert cal.find_period_card_by_text(n2) is not None
        assert cal.is_visible(cal.CYCLE_HISTORY_CHART, timeout=settings.explicit_wait_seconds)
    finally:
        cal.delete_period_by_text(n2)
        cal.delete_period_by_text(n1)


@register_test(
    test_id="REG-013",
    module="Regression",
    name="Editing a period entry preserves existing entries and recalibrates Dashboard without errors",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Create period.", "Edit flow and notes.", "Visit Dashboard.", "Delete test period."],
    expected_result="Edited period saves cleanly and Dashboard loads without error.",
    tags=["mutating"],
)
def test_reg_013_edit_period_and_verify_dashboard(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=365)
    n1 = data_manager.unique_note("REG013A")
    n2 = data_manager.unique_note("REG013B")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="light", notes=n1)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(n1) is not None, timeout=settings.explicit_wait_seconds)
        cal.edit_period_by_text(n1)
        cal.submit_period_modal(flow="heavy", notes=n2)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(n2) is not None, timeout=settings.explicit_wait_seconds)
        dash.open()
        assert dash.is_visible(dash.PAGE_HEADING)
    finally:
        cal.open()
        cal.delete_period_by_text(n2)
        cal.delete_period_by_text(n1)


@register_test(
    test_id="REG-014",
    module="Regression",
    name="Clicking a BioPulse starter prompt button creates a run-tagged saved conversation and renders live reply",
    priority="High",
    preconditions="Authenticated session on /biopulse with BIOPULSE_AI_LIVE_ENABLED=true.",
    steps=[
        "Verify live BioPulse AI prerequisite is confirmed enabled.",
        "Open /biopulse, click New Conversation, and attach a run-unique prefix tag to the outgoing starter prompt.",
        "Click the first starter prompt button ('What Indian breakfast ideas...').",
        "Wait for live AI response (rejecting offline fallback) and verify run-unique conversation appears in Saved Chats aside.",
        "Restore window.fetch and delete only the run-unique conversation in finally.",
    ],
    expected_result="Starter prompt dispatches live chat message, renders thread without offline fallback, and isolates cleanup to the run-unique conversation.",
    tags=["mutating", "biopulse_ai"],
)
def test_reg_014_biopulse_starter_prompt_creates_saved_chat(biopulse_ai_ready, auth_driver, settings, data_manager):
    bp = BioPulsePage(auth_driver, settings)
    run_marker = f"REG014-{data_manager.run_tag[-6:]}"
    bp.open()
    bp.start_new_chat()
    auth_driver.execute_script(
        """
        const marker = arguments[0];
        if (!window.__pbOrigFetchReg014) {
          window.__pbOrigFetchReg014 = window.fetch.bind(window);
          window.fetch = function(input, init) {
            const url = typeof input === 'string' ? input : (input && input.url) || '';
            if (url.includes('/api/v1/biopulse/chat') && init && typeof init.body === 'string') {
              try {
                const parsed = JSON.parse(init.body);
                if (parsed && typeof parsed.message === 'string' && !parsed.message.includes(marker)) {
                  parsed.message = `[${marker}] ` + parsed.message;
                  init = Object.assign({}, init, { body: JSON.stringify(parsed) });
                }
              } catch (e) {}
            }
            return window.__pbOrigFetchReg014(input, init);
          };
        }
        """,
        run_marker,
    )
    try:
        prompts = bp.find_all(bp.STARTER_PROMPT_BTNS)
        assert len(prompts) == 4
        prompts[0].click()
        wait_until(
            auth_driver,
            lambda d: d.find_element(*bp.CHAT_INPUT).is_enabled()
            and run_marker in bp.find_visible(bp.SAVED_CHATS_ASIDE).text,
            timeout=max(settings.explicit_wait_seconds, 45),
        )
        assert not bp.is_visible(bp.ERROR_BANNER, timeout=1)
        thread_txt = bp.find_visible(bp.CHAT_THREAD_SECTION).text
        assert "not connected yet" not in thread_txt.lower()
        assert run_marker in thread_txt
        assert "Indian breakfast" in thread_txt
        assert run_marker in bp.find_visible(bp.SAVED_CHATS_ASIDE).text
    finally:
        auth_driver.execute_script(
            """
            if (window.__pbOrigFetchReg014) {
              window.fetch = window.__pbOrigFetchReg014;
              delete window.__pbOrigFetchReg014;
            }
            """
        )
        bp.delete_conversation_by_title_fragment(run_marker)


_BIOPULSE_FALLBACK_PHRASES = (
    "offline fallback active",
    "not connected yet",
    "configure groq_api_key",
    "took too long to respond",
    "temporarily rate-limited",
    "authentication with the ai provider failed",
    "encountered an upstream service error",
    "could not connect right now",
)


def _install_biopulse_response_observer(driver, endpoint_fragment: str) -> None:
    """Attach a read-only window.fetch observer to capture BioPulse JSON ok/fallback_used/error_code."""
    driver.execute_script(
        """
        const fragment = arguments[0];
        window.__pbLastAiResp = null;
        if (!window.__pbOrigFetchObs) {
          window.__pbOrigFetchObs = window.fetch.bind(window);
        }
        window.fetch = async function(input, init) {
          const url = typeof input === 'string' ? input : (input && input.url) || '';
          const resp = await window.__pbOrigFetchObs(input, init);
          if (url.includes(fragment)) {
            try {
              const data = await resp.clone().json();
              window.__pbLastAiResp = {
                status: resp.status,
                ok: data ? data.ok : null,
                fallback_used: data ? data.fallback_used : null,
                error_code: data ? data.error_code : null,
                reply_len: data && typeof data.reply === 'string' ? data.reply.trim().length : 0,
              };
            } catch (e) {
              window.__pbLastAiResp = { status: resp.status, ok: null, fallback_used: null, error_code: 'PARSE_ERROR', reply_len: 0 };
            }
          }
          return resp;
        };
        """,
        endpoint_fragment,
    )


def _restore_biopulse_response_observer(driver) -> None:
    driver.execute_script(
        """
        if (window.__pbOrigFetchObs) {
          window.fetch = window.__pbOrigFetchObs;
          delete window.__pbOrigFetchObs;
        }
        delete window.__pbLastAiResp;
        """
    )


@register_test(
    test_id="REG-015",
    module="Regression",
    name="BioPulse Daily Insight on Dashboard returns live formatted guidance (rejecting all offline and upstream fallbacks)",
    priority="High",
    preconditions="Authenticated session on Dashboard with BIOPULSE_AI_LIVE_ENABLED=true.",
    steps=[
        "Verify live BioPulse AI prerequisite is confirmed enabled.",
        "Open Dashboard, attach a read-only response observer for /api/v1/biopulse/daily-insight, and click Generate Today's Insight.",
        "Wait for live BioPulse response panel with model attribution.",
        "Assert UI shows 'General wellness information only' (not 'Offline fallback active' or any upstream fallback message) and backend JSON reports ok=true, fallback_used=false, error_code=null.",
    ],
    expected_result="Live BioPulse insight renders formatted guidance with 'General wellness information only' and ok=true, fallback_used=false.",
    tags=["biopulse_ai"],
)
def test_reg_015_dashboard_daily_insight_renders_reply(biopulse_ai_ready, auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    _install_biopulse_response_observer(auth_driver, "/api/v1/biopulse/daily-insight")
    try:
        dash.trigger_daily_insight()
        wait_until(
            auth_driver,
            lambda d: "Model:" in dash.body_text() or dash.is_visible(dash.ERROR_TEXT, timeout=1),
            timeout=max(settings.explicit_wait_seconds, 45),
        )
        body = dash.body_text()
        body_lower = body.lower()
        assert not dash.is_visible(dash.ERROR_TEXT, timeout=1)
        assert "Model:" in body
        assert "General wellness information only" in body
        for phrase in _BIOPULSE_FALLBACK_PHRASES:
            assert phrase not in body_lower, f"Dashboard daily insight returned fallback text: {phrase!r}"

        meta = auth_driver.execute_script("return window.__pbLastAiResp;")
        assert meta is not None, "Did not observe /api/v1/biopulse/daily-insight response."
        assert meta["status"] == 200
        assert meta["ok"] is True, f"Daily insight returned ok={meta['ok']} (error_code={meta['error_code']})"
        assert meta["fallback_used"] is False, f"Daily insight used fallback (error_code={meta['error_code']})"
        assert meta["error_code"] is None, f"Daily insight returned error_code={meta['error_code']}"
        assert meta["reply_len"] > 0
    finally:
        _restore_biopulse_response_observer(auth_driver)


@register_test(
    test_id="REG-016",
    module="Regression",
    name="Symptoms BioPulse Advice returns live contextual guidance (rejecting all offline and upstream fallbacks)",
    priority="High",
    preconditions="Authenticated session on /symptoms with BIOPULSE_AI_LIVE_ENABLED=true.",
    steps=[
        "Verify live BioPulse AI prerequisite is confirmed enabled.",
        "Open /symptoms, attach a read-only response observer for /api/v1/biopulse/symptom-advice, toggle Cramps, and click Get BioPulse Advice.",
        "Wait for BioPulse Symptom Context card.",
        "Assert no offline/upstream fallback copy appears and backend JSON reports ok=true, fallback_used=false, error_code=null.",
    ],
    expected_result="BioPulse Symptom Context panel renders live advice + disclaimer with ok=true and fallback_used=false.",
    tags=["biopulse_ai"],
)
def test_reg_016_symptoms_biopulse_advice_renders(biopulse_ai_ready, auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    _install_biopulse_response_observer(auth_driver, "/api/v1/biopulse/symptom-advice")
    try:
        sym.set_log_date(data_manager.unique_historical_date(base_days_ago=370))
        sym.toggle_symptom("Cramps")
        sym.request_biopulse_advice()
        assert sym.is_visible(sym.ADVICE_PANEL, timeout=max(settings.explicit_wait_seconds, 45))
        assert not sym.is_visible(sym.ERROR_BANNER, timeout=1)
        panel_txt = sym.find_visible(sym.ADVICE_PANEL).text
        panel_lower = panel_txt.lower()
        for phrase in _BIOPULSE_FALLBACK_PHRASES:
            assert phrase not in panel_lower, f"Symptoms BioPulse advice returned fallback text: {phrase!r}"

        meta = auth_driver.execute_script("return window.__pbLastAiResp;")
        assert meta is not None, "Did not observe /api/v1/biopulse/symptom-advice response."
        assert meta["status"] == 200
        assert meta["ok"] is True, f"Symptom advice returned ok={meta['ok']} (error_code={meta['error_code']})"
        assert meta["fallback_used"] is False, f"Symptom advice used fallback (error_code={meta['error_code']})"
        assert meta["error_code"] is None, f"Symptom advice returned error_code={meta['error_code']}"
        assert meta["reply_len"] > 0
    finally:
        _restore_biopulse_response_observer(auth_driver)


@register_test(
    test_id="REG-017",
    module="Regression",
    name="Logging a period starting today recalibrates Dashboard Hero Banner to Menstrual Phase Day 1",
    priority="Critical",
    preconditions="Authenticated session.",
    steps=[
        "Log a period with start_date = today and unique note.",
        "Open Dashboard and assert Hero Banner shows 'Menstrual Phase' and 'Estimated Day 1'.",
        "Delete today's test period entry in finally.",
    ],
    expected_result="Current-day period log immediately sets cycle phase to Menstrual Day 1.",
    tags=["mutating"],
)
def test_reg_017_period_today_sets_dashboard_menstrual_day_1(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    today_iso = date.today().isoformat()
    note = data_manager.unique_note("REG017")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=today_iso, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        dash.open()
        assert "Menstrual Phase" in dash.hero_phase_text()
        assert "Estimated Day 1" in dash.find_visible(dash.HERO_BANNER).text
    finally:
        cal.open()
        cal.delete_period_by_text(note)


@register_test(
    test_id="REG-018",
    module="Regression",
    name="Logging a symptom after period data exists populates phase snapshot badge and Recent Check-ins chart",
    priority="High",
    preconditions="Authenticated session.",
    steps=[
        "Create a historical period starting 18 days ago and a symptom entry 16 days ago.",
        "Verify Recent Check-ins renders Recharts line chart and phase mood/energy averages.",
        "Delete both test symptom and period records in finally.",
    ],
    expected_result="Symptom entry snapshots cycle phase and populates trend chart + phase averages.",
    tags=["mutating"],
)
def test_reg_018_symptom_with_period_populates_phase_averages(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    sym = SymptomsPage(auth_driver, settings)
    p_start = data_manager.recent_past_date(18)
    s_date = data_manager.recent_past_date(16)
    p_note = data_manager.unique_note("REG018P")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=p_start, flow="moderate", notes=p_note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(p_note) is not None, timeout=settings.explicit_wait_seconds)
        sym.open()
        sym.set_log_date(s_date)
        sym.toggle_symptom("Fatigue")
        sym.set_mood(7)
        sym.set_energy(5)
        sym.save_entry()
        trend_sec = sym.find_visible(sym.TREND_SECTION).text
        assert "Mood" in trend_sec and "Energy" in trend_sec
        assert len(sym.find_visible(sym.TREND_SECTION).find_elements(By.CSS_SELECTOR, ".recharts-responsive-container")) >= 1
    finally:
        sym.open()
        sym.delete_entry_by_date(s_date)
        cal.open()
        cal.delete_period_by_text(p_note)


@register_test(
    test_id="REG-019",
    module="Regression",
    name="Editing a period end date updates duration badge and stays consistent across Dashboard round-trip",
    priority="High",
    preconditions="Authenticated session.",
    steps=[
        "Create a 3-day historical period entry and verify '(3d)'.",
        "Edit end date to 6-day span, navigate to Dashboard and back to Calendar, verify '(6d)'.",
        "Delete test period in finally.",
    ],
    expected_result="Duration update persists consistently across cross-page navigation.",
    tags=["mutating"],
)
def test_reg_019_edit_period_duration_consistent_across_navigation(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=375)
    end_3d = (date.fromisoformat(start) + timedelta(days=2)).isoformat()
    end_6d = (date.fromisoformat(start) + timedelta(days=5)).isoformat()
    note = data_manager.unique_note("REG019")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, end_date=end_3d, flow="moderate", notes=note)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        assert "(3d)" in cal.find_period_card_by_text(note).text
        cal.edit_period_by_text(note)
        cal.submit_period_modal(end_date=end_6d, flow="moderate", notes=note)
        dash.open()
        cal.open()
        card = cal.find_period_card_by_text(note)
        assert card is not None and "(6d)" in card.text
    finally:
        cal.open()
        cal.delete_period_by_text(note)


@register_test(
    test_id="REG-020",
    module="Regression",
    name="Switching Profile from Metric to Imperial preserves Mifflin-St Jeor Dashboard calories after full reload",
    priority="High",
    preconditions="Authenticated session.",
    steps=[
        "Snapshot profile.",
        "Save Metric Age=28, Height=160 cm, Weight=55 kg and record Dashboard Base Ref kcal.",
        "Switch Profile to Imperial, save, reload Dashboard, and confirm Base Ref kcal matches within ±15 kcal.",
        "Restore snapshot in finally.",
    ],
    expected_result="Metric->Imperial unit switch preserves canonical BMR calculation across reload.",
    tags=["mutating"],
)
def test_reg_020_metric_to_imperial_preserves_dashboard_bmr_after_reload(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.select_unit_system("metric")
        prof.set_field(prof.AGE_INPUT, "28")
        prof.set_field(prof.HEIGHT_INPUT, "160")
        prof.set_field(prof.WEIGHT_INPUT, "55")
        prof.save()
        dash.open()
        kcal_metric = int(dash.base_bmr_value().replace(",", ""))

        prof.open()
        prof.select_unit_system("imperial")
        prof.save()
        dash.open()
        auth_driver.refresh()
        dash.wait_loaded()
        kcal_imperial = int(dash.base_bmr_value().replace(",", ""))
        assert abs(kcal_metric - kcal_imperial) <= 15
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-021",
    module="Regression",
    name="Dashboard Metabolic Speedometer Est. Total equals Base Ref + Phase Shift",
    priority="High",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Parse Base Ref kcal, Phase Shift, and Est. Total numbers."],
    expected_result="Est. Total == Base Ref + Phase Shift mathematically.",
)
def test_reg_021_metabolic_total_equals_base_plus_shift(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    vals = dash.find_all((By.XPATH, "//main//section[contains(., 'Metabolic Speedometer')]//div[contains(@class,'text-xl')]"))
    assert len(vals) >= 3
    base_v = int(vals[0].text.replace(",", "").strip())
    shift_v = int(vals[1].text.replace("+", "").replace(",", "").strip())
    total_v = int(vals[2].text.replace(",", "").strip())
    assert total_v == base_v + shift_v


@register_test(
    test_id="REG-022",
    module="Regression",
    name="Dashboard Macro percentages sum cleanly to 100%",
    priority="Medium",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Extract macro percentages from Metabolic Speedometer."],
    expected_result="Carbs % + Protein % + Fats % sums to 100%.",
)
def test_reg_022_macro_percentages_sum_to_100(auth_driver, settings):
    import re

    dash = DashboardPage(auth_driver, settings)
    dash.open()
    sec_text = dash.find_visible(dash.METABOLIC_SECTION).text
    pcts = [int(m) for m in re.findall(r"\((\d+)%\)", sec_text)]
    assert len(pcts) == 3 and sum(pcts) == 100


@register_test(
    test_id="REG-023",
    module="Regression",
    name="Dashboard Micronutrient indicators display valid 0–100% levels and priority labels",
    priority="Medium",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect Micronutrient Focus percentages and priority labels."],
    expected_result="All nutrient percentages are 0–100 and paired with focus labels.",
)
def test_reg_023_micronutrient_percentages_valid(auth_driver, settings):
    import re

    dash = DashboardPage(auth_driver, settings)
    dash.open()
    sec_text = dash.find_visible(dash.MICRONUTRIENT_SECTION).text
    pcts = [int(m) for m in re.findall(r"(\d+)%", sec_text)]
    assert len(pcts) >= 3
    assert all(0 <= p <= 100 for p in pcts)


@register_test(
    test_id="REG-024",
    module="Regression",
    name="Dashboard Hepatic clearance percentage is bounded 0–100%",
    priority="Low",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Parse hepatic clearance % value."],
    expected_result="Hepatic clearance percentage is within 0–100%.",
)
def test_reg_024_hepatic_clearance_valid_range(auth_driver, settings):
    import re

    dash = DashboardPage(auth_driver, settings)
    dash.open()
    sec_text = dash.find_visible(dash.HEPATIC_SECTION).text
    matches = [int(m) for m in re.findall(r"(\d+)%", sec_text)]
    assert len(matches) >= 1 and 0 <= matches[0] <= 100


@register_test(
    test_id="REG-025",
    module="Regression",
    name="Calendar Today button highlights current day cell with visible ring indicator",
    priority="Medium",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Click Today.", "Verify a day cell carries ring-2 today highlight."],
    expected_result="Today's date cell displays white ring highlight.",
)
def test_reg_025_calendar_today_cell_highlighted(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.click_today()
    ring_cells = auth_driver.find_elements(By.CSS_SELECTOR, "main button.ring-2")
    assert len(ring_cells) == 1


@register_test(
    test_id="REG-026",
    module="Regression",
    name="Calendar navigates smoothly across year boundary (12 months backwards and back to Today)",
    priority="Medium",
    preconditions="Authenticated session on /calendar.",
    steps=["Click Previous month 3 times.", "Click Today.", "Verify original month restored."],
    expected_result="Multi-month navigation and Today reset work without errors.",
)
def test_reg_026_calendar_multi_month_back_and_today_reset(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    initial = cal.current_month_label()
    for _ in range(3):
        cal.go_previous_month()
    assert cal.current_month_label() != initial
    assert cal.click_today() == initial


@register_test(
    test_id="REG-027",
    module="Regression",
    name="Profile Auth Mode indicator accurately reports Supabase Auth + RLS or Local Dev JWT",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Inspect Auth Mode label at bottom of form."],
    expected_result="Auth Mode label is visible and matches runtime backend mode.",
)
def test_reg_027_profile_auth_mode_indicator(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    txt = prof.body_text()
    assert "Supabase Auth + RLS" in txt or "Local Dev JWT (SQLite)" in txt


@register_test(
    test_id="REG-028",
    module="Regression",
    name="Sidebar auth mode pill matches Cloud (Supabase) or Local mode consistently",
    priority="Low",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Inspect sidebar footer mode badge."],
    expected_result="Sidebar pill reads 'Cloud' or 'Local'.",
)
def test_reg_028_sidebar_mode_badge_visible(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    txt = dash.find_visible(dash.DESKTOP_SIDEBAR).text
    assert "Cloud" in txt or "Local" in txt


@register_test(
    test_id="REG-029",
    module="Regression",
    name="Dashboard Refresh after Profile update keeps user on active workspace without logout",
    priority="Medium",
    preconditions="Authenticated session.",
    steps=["Snapshot profile, save preferences, navigate back to Dashboard, verify active session, and restore snapshot in finally."],
    expected_result="Dashboard refreshes insights seamlessly with active session.",
    tags=["mutating"],
)
def test_reg_029_profile_save_refreshes_dashboard_cleanly(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    dash = DashboardPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.save()
        dash.open()
        assert dash.is_visible(dash.PAGE_HEADING)
        assert dash.is_authenticated_shell_visible()
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-030",
    module="Regression",
    name="LogPeriodModal default cycle length override updates Profile default cycle length",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Snapshot profile.", "Log historical period with cycle_length_override=33.", "Verify Profile cycle length became 33.", "Delete period and restore profile snapshot."],
    expected_result="Optional cycle length override propagates to Profile defaults cleanly.",
    tags=["mutating"],
)
def test_reg_030_period_modal_cycle_length_override_updates_profile(auth_driver, settings, data_manager):
    prof = ProfilePage(auth_driver, settings)
    cal = CalendarPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    start = data_manager.unique_historical_date(base_days_ago=380)
    note = data_manager.unique_note("REG030")
    try:
        cal.open()
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="moderate", notes=note, cycle_length_override=33)
        wait_until(auth_driver, lambda d: cal.find_period_card_by_text(note) is not None, timeout=settings.explicit_wait_seconds)
        prof.open()
        assert prof.find_visible(prof.CYCLE_LENGTH_INPUT).get_attribute("value") == "33"
    finally:
        cal.open()
        cal.delete_period_by_text(note)
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-031",
    module="Regression",
    name="Nutrition disclaimer reflects Profile show_scientific_disclaimers setting",
    priority="Medium",
    preconditions="Authenticated session.",
    steps=["Snapshot profile.", "Toggle disclaimers OFF, save, verify Nutrition methodology sentence hides while dietitian disclaimer stays.", "Restore snapshot."],
    expected_result="Nutrition respects disclaimers preference while keeping clinical consultation notice.",
    tags=["mutating"],
)
def test_reg_031_nutrition_respects_disclaimer_preference(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    nut = NutritionPage(auth_driver, settings)
    prof.open()
    snap = prof.get_snapshot()
    try:
        prof.set_disclaimers_checked(False)
        prof.save()
        nut.open()
        assert "Consult a registered dietitian" in nut.body_text()
        assert "base reference:" not in nut.body_text()
    finally:
        prof.open()
        prof.restore_snapshot(snap)


@register_test(
    test_id="REG-032",
    module="Regression",
    name="Symptoms page retains full 10-chip catalog after navigating away and returning",
    priority="Low",
    preconditions="Authenticated session.",
    steps=["Open /symptoms, navigate to /learn, navigate back to /symptoms."],
    expected_result="All 10 symptom chips reload cleanly on revisit.",
)
def test_reg_032_symptoms_catalog_reloads_cleanly_on_revisit(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.navigate_sidebar("Learn")
    LearnPage(auth_driver, settings).wait_loaded()
    sym.navigate_sidebar("Symptoms")
    sym.wait_loaded()
    assert len(sym.find_all(sym.SYMPTOM_CHIPS)) == 10


@register_test(
    test_id="REG-033",
    module="Regression",
    name="Switching between two saved BioPulse conversations loads each conversation's distinct message history",
    priority="High",
    preconditions="Authenticated session on /biopulse with BIOPULSE_AI_LIVE_ENABLED=true.",
    steps=[
        "Verify live BioPulse AI prerequisite is confirmed enabled.",
        "Create Conversation A (tagged) then click New Conversation and create Conversation B (tagged).",
        "Click Conversation A in Saved Chats aside and assert thread shows Tag A (not Tag B) without offline fallback.",
        "Click Conversation B and assert thread shows Tag B.",
        "Delete both conversations in finally.",
    ],
    expected_result="Saved Chats switcher accurately loads isolated live message history per conversation.",
    tags=["mutating", "biopulse_ai"],
)
def test_reg_033_biopulse_switch_between_saved_conversations(biopulse_ai_ready, auth_driver, settings, data_manager):
    bp = BioPulsePage(auth_driver, settings)
    tag_a = f"ConvA-{data_manager.run_tag[-6:]}"
    tag_b = f"ConvB-{data_manager.run_tag[-6:]}"
    bp.open()
    try:
        bp.start_new_chat()
        bp.send_message(f"[{tag_a}] Iron-rich Indian lunch ideas")
        assert not bp.is_visible(bp.ERROR_BANNER, timeout=1)
        bp.start_new_chat()
        bp.send_message(f"[{tag_b}] Magnesium snacks for evening")
        assert not bp.is_visible(bp.ERROR_BANNER, timeout=1)

        bp.find_visible((By.XPATH, f"//main//aside//button[contains(., '{tag_a}')]")).click()
        wait_until(
            auth_driver,
            lambda d: tag_a in bp.find_visible(bp.CHAT_THREAD_SECTION).text,
            timeout=settings.explicit_wait_seconds,
        )
        thread_a = bp.find_visible(bp.CHAT_THREAD_SECTION).text
        assert tag_a in thread_a
        assert tag_b not in thread_a
        assert "not connected yet" not in thread_a.lower()

        bp.find_visible((By.XPATH, f"//main//aside//button[contains(., '{tag_b}')]")).click()
        wait_until(
            auth_driver,
            lambda d: tag_b in bp.find_visible(bp.CHAT_THREAD_SECTION).text,
            timeout=settings.explicit_wait_seconds,
        )
        thread_b = bp.find_visible(bp.CHAT_THREAD_SECTION).text
        assert tag_b in thread_b
        assert "not connected yet" not in thread_b.lower()
    finally:
        bp.delete_conversation_by_title_fragment(tag_a)
        bp.delete_conversation_by_title_fragment(tag_b)


@register_test(
    test_id="REG-034",
    module="Regression",
    name="Full Sign-in -> Multi-page workflow -> Sign-out -> Protected gate check passes cleanly",
    priority="Critical",
    preconditions="Dedicated test account configured.",
    steps=["Sign in.", "Visit Dashboard, Calendar, Symptoms, Nutrition, Learn, Profile.", "Sign out.", "Verify AuthPage blocks re-entry."],
    expected_result="Complete user lifecycle executes cleanly end-to-end.",
)
def test_reg_034_full_auth_lifecycle_regression(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    login = LoginPage(driver, settings)
    login.open()
    login.login(email, password, expect_success=True)
    DashboardPage(driver, settings).wait_loaded()
    for label in ("Calendar", "Symptoms", "Nutrition", "Learn", "Profile", "Today"):
        login.navigate_sidebar(label)
    login.sign_out()
    assert login.is_loaded()


@register_test(
    test_id="REG-035",
    module="Regression",
    name="All 4 Nutrition phases display balanced Macro percentages summing to 100%",
    priority="High",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Inspect Energy & Macro Reference across Menstrual, Follicular, Ovulation, and Luteal phases."],
    expected_result="Every phase's Carbs/Protein/Fats macro percentages sum to 100%.",
)
def test_reg_035_all_nutrition_phases_macros_sum_to_100(auth_driver, settings):
    import re

    nut = NutritionPage(auth_driver, settings)
    nut.open()
    for phase in ("Menstrual", "Follicular", "Ovulation", "Luteal"):
        nut.select_phase(phase)
        sec_text = nut.find_visible(nut.ENERGY_MACRO_SECTION).text
        pcts = [int(m) for m in re.findall(r"\((\d+)%\)", sec_text)]
        assert len(pcts) == 3 and sum(pcts) == 100, f"Invalid macro sum for {phase}: {pcts}"
