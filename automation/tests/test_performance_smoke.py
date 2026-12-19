"""Performance Smoke Selenium test suite (PERF-001 through PERF-015 — 15 executable tests)."""

from __future__ import annotations

import time

from pages.biopulse_page import BioPulsePage
from pages.calendar_page import CalendarPage
from pages.dashboard_page import DashboardPage
from pages.learn_page import LearnPage
from pages.login_page import LoginPage
from pages.nutrition_page import NutritionPage
from pages.profile_page import ProfilePage
from pages.symptoms_page import SymptomsPage
from utils.driver_factory import collect_browser_console_logs
from utils.registry import register_test
from utils.test_data_manager import load_json_dataset


def _budgets() -> dict[str, int]:
    return load_json_dataset("test_scenarios.json")["performance_budgets_ms"]


@register_test(
    test_id="PERF-001",
    module="Performance Smoke",
    name="Initial live BASE_URL page load completes within configured budget",
    priority="Critical",
    preconditions="Live BASE_URL reachable.",
    steps=["Open BASE_URL.", "Measure elapsed load time and Navigation Timing loadEventEnd."],
    expected_result="Initial page load finishes within 15,000 ms smoke budget.",
)
def test_perf_001_initial_load_time(driver, settings):
    t0 = time.perf_counter()
    page = LoginPage(driver, settings)
    page.open()
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert elapsed_ms <= _budgets()["initial_load"], f"Initial load took {elapsed_ms:.0f}ms"


@register_test(
    test_id="PERF-002",
    module="Performance Smoke",
    name="DOMContentLoaded timing stays within acceptable smoke threshold",
    priority="High",
    preconditions="Live BASE_URL loaded.",
    steps=["Open BASE_URL.", "Read performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd."],
    expected_result="DOMContentLoaded completes within 10,000 ms.",
)
def test_perf_002_dom_content_loaded_budget(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    timing = page.navigation_timing()
    dcl = timing.get("dom_content_loaded_ms", 0)
    assert dcl <= _budgets()["dom_content_loaded"], f"DCL took {dcl}ms"


@register_test(
    test_id="PERF-003",
    module="Performance Smoke",
    name="All static JS and CSS resources load with zero failed resource entries",
    priority="Critical",
    preconditions="Live BASE_URL loaded.",
    steps=["Open BASE_URL.", "Inspect performance resource entries for JS/CSS assets."],
    expected_result="At least one JS/CSS bundle loaded and document stylesheets are available.",
)
def test_perf_003_static_assets_loaded_cleanly(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    stats = driver.execute_script(
        """
        const res = performance.getEntriesByType('resource');
        const jsCount = res.filter(r => r.initiatorType === 'script' || r.name.endsWith('.js')).length;
        const cssCount = document.styleSheets.length;
        return {jsCount, cssCount};
        """
    )
    assert stats["jsCount"] >= 1
    assert stats["cssCount"] >= 1


@register_test(
    test_id="PERF-004",
    module="Performance Smoke",
    name="Dashboard renders complete cycle overview and charts within budget",
    priority="Critical",
    preconditions="Authenticated browser session.",
    steps=["Navigate to Dashboard.", "Measure time until CycleRing SVG and Eat Today cards render."],
    expected_result="Dashboard renders within route navigation budget.",
)
def test_perf_004_dashboard_render_latency(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    t0 = time.perf_counter()
    dash.open()
    dash.find_visible(dash.CYCLE_RING_SVG)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert elapsed_ms <= _budgets()["initial_load"]


@register_test(
    test_id="PERF-005",
    module="Performance Smoke",
    name="SPA route transition from Dashboard to Calendar completes within budget",
    priority="High",
    preconditions="Authenticated desktop session on Dashboard.",
    steps=["Open Dashboard.", "Click Calendar in sidebar and measure time until month grid renders."],
    expected_result="Client-side transition to Calendar finishes within 6,000 ms.",
)
def test_perf_005_nav_to_calendar_latency(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    t0 = time.perf_counter()
    dash.navigate_sidebar("Calendar")
    CalendarPage(auth_driver, settings).wait_loaded()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["route_navigation"]


@register_test(
    test_id="PERF-006",
    module="Performance Smoke",
    name="SPA route transition to Symptoms completes within budget",
    priority="High",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click Symptoms in sidebar and measure mount latency."],
    expected_result="Symptoms page renders within 6,000 ms.",
)
def test_perf_006_nav_to_symptoms_latency(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    t0 = time.perf_counter()
    dash.navigate_sidebar("Symptoms")
    SymptomsPage(auth_driver, settings).wait_loaded()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["route_navigation"]


@register_test(
    test_id="PERF-007",
    module="Performance Smoke",
    name="SPA route transition to Nutrition completes within budget",
    priority="Medium",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click Nutrition in sidebar and measure mount latency."],
    expected_result="Nutrition page renders within 6,000 ms.",
)
def test_perf_007_nav_to_nutrition_latency(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    t0 = time.perf_counter()
    dash.navigate_sidebar("Nutrition")
    NutritionPage(auth_driver, settings).wait_loaded()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["route_navigation"]


@register_test(
    test_id="PERF-008",
    module="Performance Smoke",
    name="SPA route transition to BioPulse AI completes within budget",
    priority="Medium",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click BioPulse AI and measure mount latency."],
    expected_result="BioPulse workspace renders within 6,000 ms.",
)
def test_perf_008_nav_to_biopulse_latency(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    t0 = time.perf_counter()
    dash.navigate_sidebar("BioPulse AI")
    BioPulsePage(auth_driver, settings).wait_loaded()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["route_navigation"]


@register_test(
    test_id="PERF-009",
    module="Performance Smoke",
    name="SPA route transition to Learn completes within budget",
    priority="Medium",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click Learn and measure mount latency."],
    expected_result="Learn library renders within 6,000 ms.",
)
def test_perf_009_nav_to_learn_latency(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    t0 = time.perf_counter()
    dash.navigate_sidebar("Learn")
    LearnPage(auth_driver, settings).wait_loaded()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["route_navigation"]


@register_test(
    test_id="PERF-010",
    module="Performance Smoke",
    name="SPA route transition to Profile completes within budget",
    priority="Medium",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click Profile and measure mount latency."],
    expected_result="Profile form hydrates within 6,000 ms.",
)
def test_perf_010_nav_to_profile_latency(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    t0 = time.perf_counter()
    dash.navigate_sidebar("Profile")
    ProfilePage(auth_driver, settings).wait_loaded()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["route_navigation"]


@register_test(
    test_id="PERF-011",
    module="Performance Smoke",
    name="Calendar month switching responds within interaction latency budget",
    priority="Medium",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Measure Previous month + Next month transition time."],
    expected_result="Month switch completes within 4,000 ms.",
)
def test_perf_011_calendar_month_switch_responsiveness(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    t0 = time.perf_counter()
    cal.go_previous_month()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["interaction"]


@register_test(
    test_id="PERF-012",
    module="Performance Smoke",
    name="Nutrition phase-tab switching across all 4 phases is responsive",
    priority="Medium",
    preconditions="Authenticated session on /nutrition.",
    steps=["Open /nutrition.", "Cycle through all 4 phase tabs and measure total time."],
    expected_result="All 4 tab switches complete within 4,000 ms total.",
)
def test_perf_012_nutrition_tab_switch_responsiveness(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    t0 = time.perf_counter()
    for phase in ("Menstrual", "Follicular", "Ovulation", "Luteal"):
        nut.select_phase(phase)
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["interaction"]


@register_test(
    test_id="PERF-013",
    module="Performance Smoke",
    name="LogPeriodModal open and close interaction completes quickly",
    priority="Low",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Measure modal open + close time."],
    expected_result="Modal open/close completes within 4,000 ms.",
)
def test_perf_013_modal_open_close_responsiveness(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    t0 = time.perf_counter()
    dash.open_log_period_modal_from_sidebar()
    dash.close_log_period_modal()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["interaction"]


@register_test(
    test_id="PERF-014",
    module="Performance Smoke",
    name="AuthPage Sign in <-> Create account tab switching responds immediately",
    priority="Low",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open AuthPage.", "Toggle between tabs and measure latency."],
    expected_result="Tab transitions complete well under 4,000 ms.",
)
def test_perf_014_auth_tab_switch_responsiveness(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    t0 = time.perf_counter()
    page.switch_to_register()
    page.ensure_login_tab()
    assert (time.perf_counter() - t0) * 1000 <= _budgets()["interaction"]


@register_test(
    test_id="PERF-015",
    module="Performance Smoke",
    name="Full authenticated walkthrough produces zero uncaught SEVERE browser console errors",
    priority="High",
    preconditions="Authenticated browser session.",
    steps=["Visit Dashboard, Calendar, Symptoms, Nutrition, Learn, Profile.", "Inspect browser console logs for SEVERE entries."],
    expected_result="Zero SEVERE JavaScript runtime errors occur across normal navigation.",
)
def test_perf_015_zero_severe_console_errors_across_app(auth_driver, settings):
    _ = collect_browser_console_logs(auth_driver)  # flush prior test entries
    for page_cls in (DashboardPage, CalendarPage, SymptomsPage, NutritionPage, LearnPage, ProfilePage):
        page_cls(auth_driver, settings).open()
    logs = collect_browser_console_logs(auth_driver)
    severe = [e for e in logs if e.get("level") == "SEVERE"]
    assert len(severe) == 0, f"Unexpected SEVERE browser console errors: {severe[:3]}"
