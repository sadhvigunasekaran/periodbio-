"""Navigation Selenium test suite (NAV-001 through NAV-020 — 20 executable tests)."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.biopulse_page import BioPulsePage
from pages.calendar_page import CalendarPage
from pages.dashboard_page import DashboardPage
from pages.learn_page import LearnPage
from pages.nutrition_page import NutritionPage
from pages.profile_page import ProfilePage
from pages.symptoms_page import SymptomsPage
from utils.registry import register_test


@register_test(
    test_id="NAV-001",
    module="Navigation",
    name="Sidebar Today link navigates to Dashboard",
    priority="Critical",
    preconditions="Authenticated desktop session.",
    steps=["Open /calendar.", "Click 'Today' in desktop sidebar.", "Verify Dashboard heading."],
    expected_result="Route updates to / and 'Your Cycle Overview' renders.",
)
def test_nav_001_sidebar_today_link(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.navigate_sidebar("Today")
    dash = DashboardPage(auth_driver, settings)
    dash.wait_loaded()
    assert dash.is_visible(dash.PAGE_HEADING)


@register_test(
    test_id="NAV-002",
    module="Navigation",
    name="Sidebar Calendar link navigates to Cycle Calendar",
    priority="Critical",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click 'Calendar' in sidebar."],
    expected_result="URL ends with /calendar and Cycle Calendar heading renders.",
)
def test_nav_002_sidebar_calendar_link(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.navigate_sidebar("Calendar")
    cal = CalendarPage(auth_driver, settings)
    cal.wait_loaded()
    assert "/calendar" in cal.current_url()


@register_test(
    test_id="NAV-003",
    module="Navigation",
    name="Sidebar Symptoms link navigates to Symptom & Mood Journal",
    priority="Critical",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click 'Symptoms' in sidebar."],
    expected_result="URL ends with /symptoms and Symptom & Mood Journal renders.",
)
def test_nav_003_sidebar_symptoms_link(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.navigate_sidebar("Symptoms")
    page = SymptomsPage(auth_driver, settings)
    page.wait_loaded()
    assert "/symptoms" in page.current_url()


@register_test(
    test_id="NAV-004",
    module="Navigation",
    name="Sidebar Nutrition link navigates to Personalised Nutrition",
    priority="Critical",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click 'Nutrition' in sidebar."],
    expected_result="URL ends with /nutrition and Personalised Nutrition renders.",
)
def test_nav_004_sidebar_nutrition_link(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.navigate_sidebar("Nutrition")
    page = NutritionPage(auth_driver, settings)
    page.wait_loaded()
    assert "/nutrition" in page.current_url()


@register_test(
    test_id="NAV-005",
    module="Navigation",
    name="Sidebar BioPulse AI link navigates to BioPulse chat page",
    priority="Critical",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click 'BioPulse AI' in sidebar."],
    expected_result="URL ends with /biopulse and BioPulse AI renders.",
)
def test_nav_005_sidebar_biopulse_link(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.navigate_sidebar("BioPulse AI")
    page = BioPulsePage(auth_driver, settings)
    page.wait_loaded()
    assert "/biopulse" in page.current_url()


@register_test(
    test_id="NAV-006",
    module="Navigation",
    name="Sidebar Learn link navigates to Learn physiology library",
    priority="High",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click 'Learn' in sidebar."],
    expected_result="URL ends with /learn and Learn page renders.",
)
def test_nav_006_sidebar_learn_link(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.navigate_sidebar("Learn")
    page = LearnPage(auth_driver, settings)
    page.wait_loaded()
    assert "/learn" in page.current_url()


@register_test(
    test_id="NAV-007",
    module="Navigation",
    name="Sidebar Profile link navigates to Profile & Preferences",
    priority="High",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Click 'Profile' in sidebar."],
    expected_result="URL ends with /profile and Profile page renders.",
)
def test_nav_007_sidebar_profile_link(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.navigate_sidebar("Profile")
    page = ProfilePage(auth_driver, settings)
    page.wait_loaded()
    assert "/profile" in page.current_url()


@register_test(
    test_id="NAV-008",
    module="Navigation",
    name="Desktop sidebar lists all 7 primary navigation items in exact order",
    priority="High",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Read all sidebar <nav> link labels."],
    expected_result="Sidebar contains Today, Calendar, Symptoms, Nutrition, BioPulse AI, Learn, Profile.",
)
def test_nav_008_sidebar_contains_all_seven_links(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    links = [el.text.strip() for el in dash.find_all((By.CSS_SELECTOR, "aside nav a"))]
    assert links == ["Today", "Calendar", "Symptoms", "Nutrition", "BioPulse AI", "Learn", "Profile"]


@register_test(
    test_id="NAV-009",
    module="Navigation",
    name="Active sidebar link receives aria-current='page' highlight",
    priority="Medium",
    preconditions="Authenticated desktop session.",
    steps=["Navigate to /symptoms.", "Inspect aria-current on Symptoms vs Today link."],
    expected_result="Symptoms link has aria-current='page' while Today does not.",
)
def test_nav_009_active_navlink_aria_current(auth_driver, settings):
    page = SymptomsPage(auth_driver, settings)
    page.open()
    sym_link = page.find_visible((By.XPATH, "//aside//nav//a[normalize-space()='Symptoms']"))
    today_link = page.find_visible((By.XPATH, "//aside//nav//a[normalize-space()='Today']"))
    assert sym_link.get_attribute("aria-current") == "page"
    assert today_link.get_attribute("aria-current") != "page"


@register_test(
    test_id="NAV-010",
    module="Navigation",
    name="Dashboard Cycle Rhythm 'Calendar' CTA navigates to /calendar",
    priority="Medium",
    preconditions="Authenticated desktop session on Dashboard.",
    steps=["Open Dashboard.", "Click 'Calendar' link inside Cycle Rhythm card."],
    expected_result="User navigates to Cycle Calendar page.",
)
def test_nav_010_dashboard_calendar_cta(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.click(dash.CALENDAR_LINK)
    cal = CalendarPage(auth_driver, settings)
    cal.wait_loaded()
    assert "/calendar" in cal.current_url()


@register_test(
    test_id="NAV-011",
    module="Navigation",
    name="Dashboard BioPulse card 'Open Chat' button navigates to /biopulse",
    priority="Medium",
    preconditions="Authenticated desktop session on Dashboard.",
    steps=["Open Dashboard.", "Click 'Open Chat' link."],
    expected_result="User navigates to BioPulse AI page.",
)
def test_nav_011_dashboard_biopulse_cta(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.click(dash.BIOPULSE_CHAT_LINK)
    bp = BioPulsePage(auth_driver, settings)
    bp.wait_loaded()
    assert "/biopulse" in bp.current_url()


@register_test(
    test_id="NAV-012",
    module="Navigation",
    name="Dashboard Eat Today 'Full Nutrition Guide' link navigates to /nutrition",
    priority="Medium",
    preconditions="Authenticated desktop session on Dashboard.",
    steps=["Open Dashboard.", "Click 'Full Nutrition Guide' link."],
    expected_result="User navigates to Personalised Nutrition page.",
)
def test_nav_012_dashboard_nutrition_cta(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.click(dash.NUTRITION_LINK)
    nut = NutritionPage(auth_driver, settings)
    nut.wait_loaded()
    assert "/nutrition" in nut.current_url()


@register_test(
    test_id="NAV-013",
    module="Navigation",
    name="Nutrition page Diet badge links directly to /profile",
    priority="Medium",
    preconditions="Authenticated desktop session on Nutrition page.",
    steps=["Open /nutrition.", "Click 'Diet: ...' link button."],
    expected_result="User navigates to Profile & Preferences page.",
)
def test_nav_013_nutrition_diet_link_to_profile(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    nut.click(nut.DIET_LINK)
    prof = ProfilePage(auth_driver, settings)
    prof.wait_loaded()
    assert "/profile" in prof.current_url()


@register_test(
    test_id="NAV-014",
    module="Navigation",
    name="Browser Back and Forward navigation preserves route history",
    priority="High",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Navigate to Calendar then Symptoms.", "Click browser Back, then Forward."],
    expected_result="Back returns to Calendar; Forward returns to Symptoms.",
)
def test_nav_014_browser_back_and_forward(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.navigate_sidebar("Calendar")
    CalendarPage(auth_driver, settings).wait_loaded()
    dash.navigate_sidebar("Symptoms")
    SymptomsPage(auth_driver, settings).wait_loaded()

    auth_driver.back()
    CalendarPage(auth_driver, settings).wait_loaded()
    assert "/calendar" in auth_driver.current_url

    auth_driver.forward()
    SymptomsPage(auth_driver, settings).wait_loaded()
    assert "/symptoms" in auth_driver.current_url


@register_test(
    test_id="NAV-015",
    module="Navigation",
    name="Authenticated unknown route redirects safely back to Dashboard (/)",
    priority="High",
    preconditions="Authenticated browser session.",
    steps=["Open BASE_URL/does-not-exist-route.", "Verify redirect to Dashboard."],
    expected_result="Wildcard route redirects cleanly to '/' showing Your Cycle Overview.",
)
def test_nav_015_unknown_route_redirects_to_dashboard(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open_route("/does-not-exist-route")
    dash.wait_loaded()
    assert dash.is_visible(dash.PAGE_HEADING)


@register_test(
    test_id="NAV-016",
    module="Navigation",
    name="Global sidebar Log Period button opens LogPeriodModal from Calendar view",
    priority="Medium",
    preconditions="Authenticated desktop session on /calendar.",
    steps=["Open /calendar.", "Click sidebar 'Log Period' button.", "Close modal."],
    expected_result="LogPeriodModal dialog opens cleanly and closes on X button.",
)
def test_nav_016_global_log_period_modal_from_calendar(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    cal.open_log_period_modal_from_sidebar()
    assert cal.is_visible(cal.MODAL_DIALOG)
    cal.close_log_period_modal()


@register_test(
    test_id="NAV-017",
    module="Navigation",
    name="Global sidebar Log Period button opens LogPeriodModal from Learn view",
    priority="Low",
    preconditions="Authenticated desktop session on /learn.",
    steps=["Open /learn.", "Click sidebar 'Log Period' button.", "Close modal."],
    expected_result="LogPeriodModal opens from Learn view without losing page context.",
)
def test_nav_017_global_log_period_modal_from_learn(auth_driver, settings):
    learn = LearnPage(auth_driver, settings)
    learn.open()
    learn.open_log_period_modal_from_sidebar()
    assert learn.is_visible(learn.MODAL_DIALOG)
    learn.close_log_period_modal()


@register_test(
    test_id="NAV-018",
    module="Navigation",
    name="Calendar previous month, next month, and Today controls navigate months accurately",
    priority="High",
    preconditions="Authenticated session on /calendar.",
    steps=["Record current month label.", "Click Previous month.", "Click Next month.", "Click Today."],
    expected_result="Month label changes backwards, forwards, and returns to current month on Today.",
)
def test_nav_018_calendar_month_navigation(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    initial = cal.current_month_label()
    prev_label = cal.go_previous_month()
    assert prev_label != initial
    back_label = cal.go_next_month()
    assert back_label == initial
    cal.go_next_month()
    assert cal.click_today() == initial


@register_test(
    test_id="NAV-019",
    module="Navigation",
    name="Direct deep-link load on /nutrition renders Personalised Nutrition cleanly",
    priority="Medium",
    preconditions="Authenticated browser session.",
    steps=["Navigate directly via URL to BASE_URL/nutrition."],
    expected_result="Nutrition page mounts and loads all 4 phase tabs.",
)
def test_nav_019_direct_deeplink_nutrition(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    assert len(nut.find_all(nut.PHASE_TABS)) == 4


@register_test(
    test_id="NAV-020",
    module="Navigation",
    name="Full sequential traversal across all 7 routes completes without error banners",
    priority="Critical",
    preconditions="Authenticated desktop session.",
    steps=["Visit Today -> Calendar -> Symptoms -> Nutrition -> BioPulse AI -> Learn -> Profile via sidebar."],
    expected_result="Every route renders its expected page heading without fatal UI errors.",
)
def test_nav_020_full_seven_route_sidebar_sweep(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    route_checks = [
        ("Calendar", CalendarPage.PAGE_HEADING),
        ("Symptoms", SymptomsPage.PAGE_HEADING),
        ("Nutrition", NutritionPage.PAGE_HEADING),
        ("BioPulse AI", BioPulsePage.PAGE_HEADING),
        ("Learn", LearnPage.PAGE_HEADING),
        ("Profile", ProfilePage.PAGE_HEADING),
        ("Today", DashboardPage.PAGE_HEADING),
    ]
    for label, heading_loc in route_checks:
        dash.navigate_sidebar(label)
        assert dash.is_visible(heading_loc, timeout=settings.explicit_wait_seconds)
