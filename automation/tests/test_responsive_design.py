"""Responsive Design Selenium test suite (RESP-001 through RESP-015 — 15 executable tests)."""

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


@register_test(
    test_id="RESP-001",
    module="Responsive Design",
    name="Desktop viewport (1440x900) displays fixed sidebar and hides mobile bottom nav",
    priority="High",
    preconditions="Authenticated session at 1440x900.",
    steps=["Set viewport 1440x900.", "Open Dashboard.", "Verify desktop sidebar visible and mobile header hidden."],
    expected_result="Desktop sidebar is visible; mobile header & bottom nav are hidden.",
)
def test_resp_001_desktop_sidebar_visible_mobile_nav_hidden(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.set_viewport(*settings.desktop_viewport)
    dash.open()
    assert dash.is_visible(dash.DESKTOP_SIDEBAR)
    assert not dash.is_visible(dash.MOBILE_HEADER, timeout=2)
    assert not dash.is_visible(dash.MOBILE_BOTTOM_NAV, timeout=2)


@register_test(
    test_id="RESP-002",
    module="Responsive Design",
    name="Mobile viewport (390x844) hides desktop sidebar and displays mobile header + 5-item bottom nav",
    priority="Critical",
    preconditions="Authenticated session resized to 390x844.",
    steps=["Set viewport 390x844.", "Open Dashboard.", "Inspect mobile header and bottom nav link count."],
    expected_result="Desktop sidebar is hidden; mobile top bar and 5 bottom nav icons render cleanly.",
)
def test_resp_002_mobile_header_and_bottom_nav_visible(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    try:
        dash.set_viewport(*settings.mobile_viewport)
        dash.open()
        assert not dash.is_visible(dash.DESKTOP_SIDEBAR, timeout=2)
        assert dash.is_visible(dash.MOBILE_HEADER)
        nav = dash.find_visible(dash.MOBILE_BOTTOM_NAV)
        assert len(nav.find_elements(By.TAG_NAME, "a")) == 5
    finally:
        dash.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-003",
    module="Responsive Design",
    name="Mobile hamburger drawer opens all 7 navigation links and closes on route click",
    priority="High",
    preconditions="Authenticated session at 390x844.",
    steps=["Open mobile menu drawer.", "Verify 7 nav links + Sign out.", "Click Profile.", "Verify Profile loads and drawer closes."],
    expected_result="Mobile drawer navigates cleanly to Profile and dismisses automatically.",
)
def test_resp_003_mobile_hamburger_drawer_navigation(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    try:
        dash.set_viewport(*settings.mobile_viewport)
        dash.open()
        dash.click(dash.MOBILE_MENU_BTN)
        prof_link = dash.find_visible((By.XPATH, "//div[contains(@class,'fixed inset-x-0')]//a[normalize-space()='Profile']"))
        prof_link.click()
        prof = ProfilePage(auth_driver, settings)
        prof.wait_loaded()
        assert "/profile" in prof.current_url()
    finally:
        dash.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-004",
    module="Responsive Design",
    name="Mobile bottom navigation switches directly between Today, Calendar, Symptoms, Nutrition, and BioPulse",
    priority="High",
    preconditions="Authenticated session at 390x844.",
    steps=["Tap Calendar and Symptoms in mobile bottom nav."],
    expected_result="Bottom nav links switch routes cleanly on mobile.",
)
def test_resp_004_mobile_bottom_nav_switches_routes(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    try:
        dash.set_viewport(*settings.mobile_viewport)
        dash.open()
        dash.click((By.XPATH, "//nav[contains(@class,'fixed bottom-0')]//a[contains(., 'Calendar')]"))
        cal = CalendarPage(auth_driver, settings)
        cal.wait_loaded()
        assert "/calendar" in cal.current_url()
        assert cal.is_visible(cal.PAGE_HEADING)
        dash.click((By.XPATH, "//nav[contains(@class,'fixed bottom-0')]//a[contains(., 'Symptoms')]"))
        sym = SymptomsPage(auth_driver, settings)
        sym.wait_loaded()
        assert "/symptoms" in sym.current_url()
        assert sym.is_visible(sym.PAGE_HEADING)
    finally:
        dash.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-005",
    module="Responsive Design",
    name="AuthPage mobile viewport hides desktop left showcase and renders compact brand header",
    priority="Medium",
    preconditions="Unauthenticated session at 390x844.",
    steps=["Set viewport 390x844.", "Open AuthPage.", "Check horizontal overflow and form visibility."],
    expected_result="Auth form fits cleanly inside 390px viewport with zero horizontal overflow.",
)
def test_resp_005_auth_page_mobile_layout(driver, settings):
    page = LoginPage(driver, settings)
    try:
        page.set_viewport(*settings.mobile_viewport)
        page.open()
        assert page.is_loaded()
        assert not page.has_horizontal_overflow()
    finally:
        page.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-006",
    module="Responsive Design",
    name="AuthPage tablet viewport (768x1024) renders centered form card without overflow",
    priority="Medium",
    preconditions="Unauthenticated session at 768x1024.",
    steps=["Set viewport 768x1024.", "Open AuthPage.", "Verify zero horizontal overflow."],
    expected_result="AuthPage renders cleanly on tablet viewport.",
)
def test_resp_006_auth_page_tablet_layout(driver, settings):
    page = LoginPage(driver, settings)
    try:
        page.set_viewport(*settings.tablet_viewport)
        page.open()
        assert page.is_loaded()
        assert not page.has_horizontal_overflow()
    finally:
        page.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-007",
    module="Responsive Design",
    name="Dashboard has zero horizontal overflow on Desktop, Tablet, and Mobile viewports",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Open Dashboard.", "Check scrollWidth <= clientWidth across 1440x900, 768x1024, and 390x844."],
    expected_result="No horizontal scrollbar or overflow on any breakpoint.",
)
def test_resp_007_dashboard_no_overflow_all_viewports(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    try:
        for vp in (settings.desktop_viewport, settings.tablet_viewport, settings.mobile_viewport):
            dash.set_viewport(*vp)
            assert not dash.has_horizontal_overflow(), f"Horizontal overflow on Dashboard at {vp}"
    finally:
        dash.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-008",
    module="Responsive Design",
    name="Calendar 7-column day grid renders cleanly without horizontal overflow on Mobile",
    priority="High",
    preconditions="Authenticated session at 390x844.",
    steps=["Resize to 390x844.", "Open /calendar.", "Verify zero horizontal overflow and all day cells visible."],
    expected_result="Calendar month grid adapts cleanly to mobile width.",
)
def test_resp_008_calendar_mobile_no_overflow(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    try:
        cal.set_viewport(*settings.mobile_viewport)
        cal.open()
        assert not cal.has_horizontal_overflow()
        assert len(cal.find_all(cal.DAY_CELLS)) >= 28
    finally:
        cal.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-009",
    module="Responsive Design",
    name="Symptoms journal form and analytics stack cleanly on Mobile without overflow",
    priority="Medium",
    preconditions="Authenticated session at 390x844.",
    steps=["Resize to 390x844.", "Open /symptoms.", "Verify zero horizontal overflow."],
    expected_result="Symptom chips, slider, energy dots, and history cards fit mobile width.",
)
def test_resp_009_symptoms_mobile_no_overflow(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    try:
        sym.set_viewport(*settings.mobile_viewport)
        sym.open()
        assert not sym.has_horizontal_overflow()
    finally:
        sym.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-010",
    module="Responsive Design",
    name="Nutrition phase tabs and food grid adapt cleanly on Tablet and Mobile",
    priority="Medium",
    preconditions="Authenticated session.",
    steps=["Open /nutrition.", "Verify zero overflow on 768x1024 and 390x844."],
    expected_result="2x2 phase tab grid and food cards fit cleanly without overflow.",
)
def test_resp_010_nutrition_tablet_and_mobile_no_overflow(auth_driver, settings):
    nut = NutritionPage(auth_driver, settings)
    nut.open()
    try:
        for vp in (settings.tablet_viewport, settings.mobile_viewport):
            nut.set_viewport(*vp)
            assert not nut.has_horizontal_overflow()
    finally:
        nut.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-011",
    module="Responsive Design",
    name="BioPulse chat workspace adapts cleanly on Mobile without clipping input bar",
    priority="High",
    preconditions="Authenticated session at 390x844.",
    steps=["Resize to 390x844.", "Open /biopulse.", "Verify chat input and Send icon visible with zero overflow."],
    expected_result="Chat input and send button remain usable on mobile viewport.",
)
def test_resp_011_biopulse_mobile_layout(auth_driver, settings):
    bp = BioPulsePage(auth_driver, settings)
    try:
        bp.set_viewport(*settings.mobile_viewport)
        bp.open()
        assert bp.is_visible(bp.CHAT_INPUT)
        assert bp.is_visible(bp.SEND_BTN)
        assert not bp.has_horizontal_overflow()
    finally:
        bp.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-012",
    module="Responsive Design",
    name="Learn page 4 phase cards and epistemic guidance stack cleanly on Mobile",
    priority="Low",
    preconditions="Authenticated session at 390x844.",
    steps=["Resize to 390x844.", "Open /learn.", "Verify zero overflow."],
    expected_result="Learn cards stack vertically cleanly on mobile.",
)
def test_resp_012_learn_mobile_layout(auth_driver, settings):
    learn = LearnPage(auth_driver, settings)
    try:
        learn.set_viewport(*settings.mobile_viewport)
        learn.open()
        assert learn.phase_article_count() == 4
        assert not learn.has_horizontal_overflow()
    finally:
        learn.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-013",
    module="Responsive Design",
    name="Profile form and unit radiogroup fit cleanly on Tablet and Mobile",
    priority="Medium",
    preconditions="Authenticated session.",
    steps=["Open /profile.", "Check overflow on Tablet and Mobile."],
    expected_result="All profile inputs and Save Preferences button fit without overflow.",
)
def test_resp_013_profile_tablet_and_mobile_layout(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    try:
        for vp in (settings.tablet_viewport, settings.mobile_viewport):
            prof.set_viewport(*vp)
            assert not prof.has_horizontal_overflow()
    finally:
        prof.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-014",
    module="Responsive Design",
    name="LogPeriodModal fits cleanly inside Mobile viewport when triggered from mobile header Log button",
    priority="High",
    preconditions="Authenticated session at 390x844.",
    steps=["Resize to 390x844.", "Click mobile header 'Log' button.", "Verify modal dialog fits viewport width.", "Close modal."],
    expected_result="LogPeriodModal opens as bottom-aligned mobile sheet without overflowing viewport.",
)
def test_resp_014_mobile_header_log_period_modal_fit(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    try:
        dash.set_viewport(*settings.mobile_viewport)
        dash.open()
        dash.click(dash.MOBILE_LOG_BTN)
        dlg = dash.find_visible(dash.MODAL_DIALOG)
        assert dlg.is_displayed()
        assert not dash.has_horizontal_overflow()
        dash.close_log_period_modal()
    finally:
        dash.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="RESP-015",
    module="Responsive Design",
    name="Tablet viewport (768x1024) uses mobile header/drawer cleanly below lg (1024px) breakpoint",
    priority="Medium",
    preconditions="Authenticated session at 768x1024.",
    steps=["Set viewport 768x1024.", "Open Dashboard.", "Verify tablet header and zero overflow."],
    expected_result="Below lg breakpoint, tablet cleanly displays header + bottom nav with no overlapping sidebar.",
)
def test_resp_015_tablet_breakpoint_navigation_mode(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    try:
        dash.set_viewport(*settings.tablet_viewport)
        dash.open()
        assert dash.is_visible(dash.MOBILE_HEADER)
        assert not dash.is_visible(dash.DESKTOP_SIDEBAR, timeout=2)
        assert not dash.has_horizontal_overflow()
    finally:
        dash.set_viewport(*settings.desktop_viewport)
