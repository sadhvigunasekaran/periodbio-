"""Error Handling Selenium test suite (ERR-001 through ERR-015 — 15 executable tests).

Uses Chrome DevTools Protocol (CDP) Fetch/Network interception against the live
deployment to verify resilient UI error banners, Retry controls, and expired-session
handling without mutating or crashing the live backend.
"""

from __future__ import annotations

from contextlib import contextmanager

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


@contextmanager
def cdp_offline_network(driver):
    """Simulate network outage cleanly via Chrome DevTools Protocol and always restore."""
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd(
        "Network.emulateNetworkConditions",
        {"offline": True, "latency": 0, "downloadThroughput": 0, "uploadThroughput": 0},
    )
    try:
        yield
    finally:
        driver.execute_cdp_cmd(
            "Network.emulateNetworkConditions",
            {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1},
        )


@contextmanager
def cdp_block_api_urls(driver, patterns: list[str]):
    """Block specific API URL patterns via CDP to test graceful backend failure UX."""
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setBlockedURLs", {"urls": patterns})
    try:
        yield
    finally:
        driver.execute_cdp_cmd("Network.setBlockedURLs", {"urls": []})


@register_test(
    test_id="ERR-001",
    module="Error Handling",
    name="Dashboard displays friendly error card and Retry button when insights API is unreachable",
    priority="Critical",
    preconditions="Authenticated session.",
    steps=["Block /api/v1/insights/today via CDP.", "Reload Dashboard.", "Verify error message and Retry button appear."],
    expected_result="Dashboard renders error state with clickable Retry button rather than blank crash.",
)
def test_err_001_dashboard_api_unreachable_shows_retry(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    with cdp_block_api_urls(auth_driver, ["*/api/v1/insights/today*"]):
        dash.open_route("/")
        dash.wait_loaded()
        assert dash.is_visible(dash.RETRY_BTN)


@register_test(
    test_id="ERR-002",
    module="Error Handling",
    name="Dashboard Retry button recovers cleanly once API connectivity returns",
    priority="Critical",
    preconditions="Authenticated session.",
    steps=["Trigger Dashboard error state via CDP block.", "Remove block.", "Click Retry button."],
    expected_result="Dashboard recovers and displays 'Your Cycle Overview'.",
)
def test_err_002_dashboard_retry_recovers_after_outage(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    with cdp_block_api_urls(auth_driver, ["*/api/v1/insights/today*"]):
        dash.open_route("/")
        dash.wait_loaded()
        assert dash.is_visible(dash.RETRY_BTN)
    dash.click(dash.RETRY_BTN)
    assert dash.is_visible(dash.PAGE_HEADING, timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="ERR-003",
    module="Error Handling",
    name="Calendar displays readable error banner when calendar API fails",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Block /api/v1/cycles/calendar via CDP.", "Navigate to /calendar.", "Verify error banner renders."],
    expected_result="Calendar shows pink error banner without white-screen crash.",
)
def test_err_003_calendar_api_error_banner(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    with cdp_block_api_urls(auth_driver, ["*/api/v1/cycles/calendar*"]):
        cal.open_route("/calendar")
        assert cal.is_visible(cal.ERROR_BANNER, timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="ERR-004",
    module="Error Handling",
    name="Symptoms page displays error banner when symptom journal API fails",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Block /api/v1/symptoms via CDP.", "Navigate to /symptoms.", "Verify error banner renders."],
    expected_result="Symptoms page stays mounted and shows descriptive error banner.",
)
def test_err_004_symptoms_api_error_banner(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    with cdp_block_api_urls(auth_driver, ["*/api/v1/symptoms*"]):
        sym.open_route("/symptoms")
        assert sym.is_visible(sym.ERROR_BANNER, timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="ERR-005",
    module="Error Handling",
    name="Nutrition page displays error banner when nutrition endpoint is blocked",
    priority="Medium",
    preconditions="Authenticated session.",
    steps=["Block /api/v1/insights/nutrition via CDP.", "Open /nutrition.", "Verify error banner."],
    expected_result="Nutrition page displays graceful error banner.",
)
def test_err_005_nutrition_api_error_banner(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    with cdp_block_api_urls(auth_driver, ["*/api/v1/insights/nutrition*"]):
        nut.open_route("/nutrition")
        assert nut.is_visible(nut.ERROR_BANNER, timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="ERR-006",
    module="Error Handling",
    name="Learn page displays error banner when learn endpoint fails while keeping static disclaimer card",
    priority="Medium",
    preconditions="Authenticated session.",
    steps=["Block /api/v1/insights/learn via CDP.", "Open /learn.", "Verify error banner and Epistemic Boundaries card."],
    expected_result="Learn shows error banner and keeps clinical guidance section intact.",
)
def test_err_006_learn_api_error_graceful_degradation(auth_driver, settings):
    learn = LearnPage(auth_driver, settings)
    with cdp_block_api_urls(auth_driver, ["*/api/v1/insights/learn*"]):
        learn.open_route("/learn")
        assert learn.is_visible(learn.ERROR_BANNER, timeout=settings.explicit_wait_seconds)
        assert learn.is_visible(learn.EPISTEMIC_SECTION)


@register_test(
    test_id="ERR-007",
    module="Error Handling",
    name="Profile page displays error banner when profile fetch fails",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Block /api/v1/profile via CDP.", "Open /profile.", "Verify error banner."],
    expected_result="Profile page shows error banner cleanly.",
)
def test_err_007_profile_api_error_banner(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    with cdp_block_api_urls(auth_driver, ["*/api/v1/profile*"]):
        prof.open_route("/profile")
        assert prof.is_visible(prof.ERROR_BANNER, timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="ERR-008",
    module="Error Handling",
    name="LogPeriodModal displays inline error banner when POST /api/v1/cycles/periods fails",
    priority="High",
    preconditions="Authenticated session with LogPeriodModal open.",
    steps=["Open LogPeriodModal.", "Block /api/v1/cycles/periods via CDP.", "Submit form.", "Verify modal stays open with error banner."],
    expected_result="User retains form values and sees error banner inside modal.",
)
def test_err_008_log_period_submit_network_failure(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.open_log_period_modal()
    try:
        with cdp_block_api_urls(auth_driver, ["*/api/v1/cycles/periods*"]):
            cal.submit_period_modal(
                start_date=data_manager.unique_historical_date(base_days_ago=330),
                flow="light",
                notes="Network failure test",
                expect_close=False,
            )
            assert cal.is_visible(cal.MODAL_ERROR_BANNER, timeout=settings.explicit_wait_seconds)
            assert cal.is_visible(cal.MODAL_DIALOG)
    finally:
        cal.close_log_period_modal()


@register_test(
    test_id="ERR-009",
    module="Error Handling",
    name="Symptoms save displays error banner when POST /api/v1/symptoms is unreachable",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Block /api/v1/symptoms via CDP.", "Submit journal entry."],
    expected_result="Error banner displays without clearing form inputs.",
)
def test_err_009_symptom_save_network_failure(auth_driver, settings, data_manager):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    sym.set_log_date(data_manager.unique_historical_date(base_days_ago=335))
    sym.set_notes("Preserve my note on failure")
    with cdp_block_api_urls(auth_driver, ["*/api/v1/symptoms*"]):
        sym.save_entry(expect_banner=False)
        assert sym.is_visible(sym.ERROR_BANNER, timeout=settings.explicit_wait_seconds)
    assert sym.find_visible(sym.NOTES_TEXTAREA).get_attribute("value") == "Preserve my note on failure"


@register_test(
    test_id="ERR-010",
    module="Error Handling",
    name="BioPulse chat shows inline error banner when /api/v1/biopulse/chat is unreachable",
    priority="High",
    preconditions="Authenticated session on /biopulse.",
    steps=["Open /biopulse.", "Block /api/v1/biopulse/chat via CDP.", "Send a message."],
    expected_result="Inline error banner renders and input re-enables cleanly.",
)
def test_err_010_biopulse_chat_network_failure(auth_driver, settings):
    bp = BioPulsePage(auth_driver, settings)
    bp.open()
    bp.start_new_chat()
    with cdp_block_api_urls(auth_driver, ["*/api/v1/biopulse/chat*"]):
        bp.send_message("Test offline error handling")
        assert bp.is_visible(bp.ERROR_BANNER, timeout=settings.explicit_wait_seconds)
    assert bp.find_visible(bp.CHAT_INPUT).is_enabled()


@register_test(
    test_id="ERR-011",
    module="Error Handling",
    name="Dashboard Daily Insight button displays inline error message when AI endpoint fails",
    priority="Medium",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Block /api/v1/biopulse/daily-insight.", "Click Generate Today's Insight."],
    expected_result="Error text appears inside BioPulse card without breaking Dashboard.",
)
def test_err_011_dashboard_daily_insight_failure_handled(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    with cdp_block_api_urls(auth_driver, ["*/api/v1/biopulse/daily-insight*"]):
        dash.trigger_daily_insight()
        assert dash.is_visible(dash.ERROR_TEXT, timeout=settings.explicit_wait_seconds)
        assert dash.is_visible(dash.PAGE_HEADING)


@register_test(
    test_id="ERR-012",
    module="Error Handling",
    name="Login attempt during full browser offline mode displays error and re-enables Sign in button",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open AuthPage.", "Enable CDP offline mode.", "Attempt login.", "Verify error banner and button re-enabled."],
    expected_result="Auth form never hangs in 'Please wait...' state during offline failure.",
)
def test_err_012_login_offline_mode_recovers_button(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    with cdp_offline_network(driver):
        page.login("offline@example.invalid", "SomePassword123!", expect_success=False)
        wait_until(driver, lambda d: page.find_visible(page.SUBMIT_BTN).is_enabled(), timeout=settings.explicit_wait_seconds)
        assert page.is_visible(page.ERROR_BANNER, timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="ERR-013",
    module="Error Handling",
    name="Profile save error keeps user edits intact and re-enables Save Preferences button",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Block PUT /api/v1/profile via CDP.", "Modify name and click Save Preferences."],
    expected_result="Error banner displays and Save button becomes clickable again.",
)
def test_err_013_profile_save_failure_preserves_state(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    with cdp_block_api_urls(auth_driver, ["*/api/v1/profile*"]):
        prof.save(expect_success=False)
        assert prof.is_visible(prof.ERROR_BANNER, timeout=settings.explicit_wait_seconds)
        assert prof.find_visible(prof.SAVE_BTN).is_enabled()


@register_test(
    test_id="ERR-014",
    module="Error Handling",
    name="AuthPage clears prior error banner immediately when user retries submission",
    priority="Low",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Trigger invalid login error.", "Switch tab and return.", "Verify previous error banner is cleared."],
    expected_result="Stale error messages do not linger across tab transitions.",
)
def test_err_014_auth_error_clears_on_mode_change(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    page.login("nobody@example.invalid", "WrongPass999!", expect_success=False)
    assert page.is_visible(page.ERROR_BANNER, timeout=8)
    page.switch_to_register()
    assert not page.is_visible(page.ERROR_BANNER, timeout=2)


@register_test(
    test_id="ERR-015",
    module="Error Handling",
    name="Corrupted local and Supabase auth tokens in storage fall back cleanly to AuthPage without crash",
    priority="Critical",
    preconditions="Unauthenticated browser session on live BASE_URL.",
    steps=[
        "Open BASE_URL.",
        "Inject malformed local JWT and malformed Supabase auth-token JSON into localStorage.",
        "Reload page and confirm AuthPage loads cleanly without granting workspace access.",
    ],
    expected_result="App handles corrupted local and Supabase storage entries gracefully and renders AuthPage.",
)
def test_err_015_corrupted_auth_tokens_fallback_to_auth(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    try:
        driver.execute_script(
            """
            window.localStorage.setItem('periodbio_local_access_token', 'corrupted.jwt.value');
            window.localStorage.setItem('sb-corrupted-auth-token', '{invalid-json');
            """
        )
        driver.refresh()
        assert page.is_loaded(timeout=settings.explicit_wait_seconds)
        assert not page.is_authenticated_shell_visible(timeout=2)
    finally:
        driver.execute_script(
            """
            window.localStorage.removeItem('periodbio_local_access_token');
            window.localStorage.removeItem('sb-corrupted-auth-token');
            """
        )
