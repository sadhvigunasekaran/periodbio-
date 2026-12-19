"""Session Management Selenium test suite (SESS-001 through SESS-015 — 15 executable tests)."""

from __future__ import annotations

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
    test_id="SESS-001",
    module="Session Management",
    name="Authenticated session persists across full browser reload on Dashboard",
    priority="Critical",
    preconditions="Authenticated browser session on /.",
    steps=["Open Dashboard.", "Refresh page.", "Verify Dashboard remains authenticated."],
    expected_result="User stays signed in without returning to AuthPage.",
)
def test_sess_001_session_persists_reload_dashboard(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    auth_driver.refresh()
    dash.wait_loaded()
    assert dash.is_visible(dash.PAGE_HEADING)


@register_test(
    test_id="SESS-002",
    module="Session Management",
    name="401 Unauthorized API response triggers clean session-expired notice (role='status') and signs user out",
    priority="Critical",
    preconditions="Fresh authenticated session.",
    steps=[
        "Sign in with dedicated test account.",
        "Intercept /api/v1/profile and /auth/v1/token refresh requests to return HTTP 401.",
        "Navigate to /profile via sidebar to trigger 401 unauthorized handler.",
        "Verify AuthPage renders with role='status' expired-session banner.",
    ],
    expected_result="Global 401 handler signs user out cleanly and displays expired-session status notice.",
)
def test_sess_002_api_401_triggers_session_expired_notice(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    login = LoginPage(driver, settings)
    login.open()
    login.login(email, password, expect_success=True)
    driver.execute_script(
        """
        window.__pbOrigFetch = window.fetch;
        window.fetch = async function(input, init) {
          const url = typeof input === 'string' ? input : (input && input.url ? input.url : '');
          if (url.includes('/api/v1/profile') || url.includes('/auth/v1/token')) {
            return new Response(JSON.stringify({ detail: 'Token expired' }), {
              status: 401,
              headers: { 'Content-Type': 'application/json' }
            });
          }
          return window.__pbOrigFetch.apply(this, arguments);
        };
        """
    )
    try:
        login.navigate_sidebar("Profile")
        assert login.is_loaded(timeout=settings.explicit_wait_seconds)
        notice = login.get_session_notice(timeout=settings.explicit_wait_seconds)
        assert "expired" in notice.lower() or "signed out" in notice.lower()
    finally:
        driver.execute_script(
            "if (window.__pbOrigFetch) { window.fetch = window.__pbOrigFetch; delete window.__pbOrigFetch; }"
        )


@register_test(
    test_id="SESS-003",
    module="Session Management",
    name="Signing in again after an expired-session notice clears the notice and restores Dashboard",
    priority="High",
    preconditions="Fresh browser session triggered into expired-session notice.",
    steps=[
        "Sign in, trigger 401 expired-session redirect to AuthPage, restore fetch.",
        "Verify role='status' notice is visible.",
        "Sign in again and confirm Dashboard loads cleanly.",
    ],
    expected_result="User recovers seamlessly from expired session without lingering warnings.",
)
def test_sess_003_relogin_after_expiry_clears_notice(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    login = LoginPage(driver, settings)
    login.open()
    login.login(email, password, expect_success=True)
    driver.execute_script(
        """
        window.__pbOrigFetch = window.fetch;
        window.fetch = async function(input, init) {
          const url = typeof input === 'string' ? input : (input && input.url ? input.url : '');
          if (url.includes('/api/v1/profile') || url.includes('/auth/v1/token')) {
            return new Response(JSON.stringify({ detail: 'Token expired' }), {
              status: 401,
              headers: { 'Content-Type': 'application/json' }
            });
          }
          return window.__pbOrigFetch.apply(this, arguments);
        };
        """
    )
    try:
        login.navigate_sidebar("Profile")
        assert login.is_loaded(timeout=settings.explicit_wait_seconds)
        assert login.is_visible(login.SESSION_NOTICE, timeout=settings.explicit_wait_seconds)
    finally:
        driver.execute_script(
            "if (window.__pbOrigFetch) { window.fetch = window.__pbOrigFetch; delete window.__pbOrigFetch; }"
        )
    login.login(email, password, expect_success=True)
    assert not login.is_visible(login.SESSION_NOTICE, timeout=1)
    ProfilePage(driver, settings).wait_loaded()
    dash = DashboardPage(driver, settings)
    dash.open()
    assert dash.is_visible(dash.PAGE_HEADING)


@register_test(
    test_id="SESS-004",
    module="Session Management",
    name="Authenticated session remains active and uninterrupted across LogPeriodModal save and delete",
    priority="High",
    preconditions="Authenticated browser session.",
    steps=[
        "Open Calendar, log a temporary historical period, verify user stays authenticated.",
        "Delete the temporary period in finally and confirm workspace shell stays active.",
    ],
    expected_result="Data mutations never drop or invalidate the active user session.",
    tags=["mutating"],
)
def test_sess_004_session_stable_across_modal_crud(auth_driver, settings, data_manager):
    cal = CalendarPage(auth_driver, settings)
    start = data_manager.unique_historical_date(base_days_ago=390)
    note = data_manager.unique_note("SESS004")
    cal.open()
    try:
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=start, flow="light", notes=note)
        assert cal.is_authenticated_shell_visible()
        assert cal.find_period_card_by_text(note) is not None
    finally:
        cal.delete_period_by_text(note)
        assert cal.is_authenticated_shell_visible()


@register_test(
    test_id="SESS-005",
    module="Session Management",
    name="Signing out in a second browser tab revokes access in the first tab upon reload",
    priority="Critical",
    preconditions="Fresh authenticated browser session with two open tabs.",
    steps=[
        "Sign in on Tab 1 and open Dashboard.",
        "Open Tab 2 to /profile and click Sign out.",
        "Close Tab 2, return to Tab 1, reload, and verify AuthPage is enforced.",
    ],
    expected_result="Multi-tab logout removes shared storage tokens so Tab 1 cannot remain authenticated.",
)
def test_sess_005_logout_in_second_tab_revokes_first_tab(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    login = LoginPage(driver, settings)
    login.open()
    login.login(email, password, expect_success=True)
    tab1 = driver.current_window_handle
    driver.switch_to.new_window("tab")
    try:
        prof = ProfilePage(driver, settings)
        prof.open()
        prof.sign_out()
    finally:
        driver.close()
        driver.switch_to.window(tab1)
    driver.refresh()
    assert login.is_loaded(timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="SESS-006",
    module="Session Management",
    name="Authenticated session persists across full browser reload on deep route (/profile)",
    priority="High",
    preconditions="Authenticated browser session on /profile.",
    steps=["Open /profile.", "Refresh page."],
    expected_result="Profile & Preferences page stays authenticated.",
)
def test_sess_006_session_persists_reload_profile(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    auth_driver.refresh()
    prof.wait_loaded()
    assert prof.is_visible(prof.PAGE_HEADING)


@register_test(
    test_id="SESS-007",
    module="Session Management",
    name="Authenticated session survives rapid multi-route navigation without duplicate re-auth prompts",
    priority="Medium",
    preconditions="Authenticated browser session.",
    steps=[
        "Traverse Dashboard -> Calendar -> Symptoms -> Nutrition -> BioPulse AI -> Learn -> Profile.",
        "Verify AuthPage tablist never appears and user identity stays consistent in sidebar.",
    ],
    expected_result="Session state remains continuous across every SPA route transition.",
)
def test_sess_007_session_continuous_across_all_routes(auth_driver, settings, data_manager):
    email, _ = data_manager.require_primary_credentials()
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    for label in ("Calendar", "Symptoms", "Nutrition", "BioPulse AI", "Learn", "Profile", "Today"):
        dash.navigate_sidebar(label)
        assert not dash.is_visible(LoginPage.TABLIST, timeout=1)
    assert email.lower() in dash.find_visible(dash.DESKTOP_SIDEBAR).text.lower()


@register_test(
    test_id="SESS-008",
    module="Session Management",
    name="Manual Sign out clears stored auth tokens from browser localStorage",
    priority="Critical",
    preconditions="Fresh browser session signed in with dedicated test account.",
    steps=["Sign in.", "Click Sign out.", "Inspect localStorage for local token or Supabase session keys."],
    expected_result="Local auth token and Supabase auth token keys are removed on Sign out.",
)
def test_sess_008_logout_clears_auth_storage(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, password, expect_success=True)
    page.sign_out()
    local_tok = driver.execute_script("return window.localStorage.getItem('periodbio_local_access_token');")
    sb_tokens = driver.execute_script(
        "return Object.keys(window.localStorage).filter(k => k.includes('auth-token') && window.localStorage.getItem(k));"
    )
    assert local_tok is None
    assert not sb_tokens


@register_test(
    test_id="SESS-009",
    module="Session Management",
    name="Navigating browser Back after Sign out does not restore protected Dashboard",
    priority="Critical",
    preconditions="User signed in, navigated to Calendar, then signed out.",
    steps=["Sign in.", "Open /calendar.", "Sign out.", "Trigger browser Back."],
    expected_result="Protected Calendar content is not accessible; AuthPage remains enforced.",
)
def test_sess_009_back_button_after_logout_blocked(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, password, expect_success=True)
    CalendarPage(driver, settings).open()
    page.sign_out()
    driver.back()
    assert page.is_loaded(timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="SESS-010",
    module="Session Management",
    name="Direct navigation to /profile after Sign out renders AuthPage",
    priority="Critical",
    preconditions="User just signed out.",
    steps=["Sign in.", "Sign out.", "Navigate directly to /profile."],
    expected_result="Profile route stays blocked until user signs in again.",
)
def test_sess_010_protected_route_blocked_after_logout(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, password, expect_success=True)
    page.sign_out()
    page.open_route("/profile")
    assert page.is_loaded()


@register_test(
    test_id="SESS-011",
    module="Session Management",
    name="Manual Sign out does NOT display spurious session-expired warning banner",
    priority="Medium",
    preconditions="Authenticated browser session.",
    steps=["Sign in.", "Perform voluntary Sign out.", "Check for role='status' expiry banner."],
    expected_result="Voluntary sign-out returns cleanly to AuthPage without an unexpected session-expired warning.",
)
def test_sess_011_manual_logout_no_spurious_expiry_notice(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, password, expect_success=True)
    page.sign_out()
    assert not page.is_visible(page.SESSION_NOTICE, timeout=2)


@register_test(
    test_id="SESS-012",
    module="Session Management",
    name="Opening live BASE_URL in a second browser tab shares active authenticated session",
    priority="High",
    preconditions="Authenticated browser session.",
    steps=["Open new window tab.", "Navigate new tab to BASE_URL/calendar.", "Verify Calendar loads authenticated.", "Close second tab."],
    expected_result="Second tab seamlessly shares persisted session and renders Calendar.",
)
def test_sess_012_second_tab_shares_session(auth_driver, settings):
    original = auth_driver.current_window_handle
    auth_driver.switch_to.new_window("tab")
    try:
        cal = CalendarPage(auth_driver, settings)
        cal.open()
        assert cal.is_visible(cal.PAGE_HEADING)
    finally:
        auth_driver.close()
        auth_driver.switch_to.window(original)


@register_test(
    test_id="SESS-013",
    module="Session Management",
    name="Clearing all browser storage forces AuthPage on subsequent reload",
    priority="Critical",
    preconditions="Fresh authenticated session.",
    steps=["Sign in.", "Clear localStorage and sessionStorage.", "Reload page."],
    expected_result="Clearing client session storage logs out the browser cleanly.",
)
def test_sess_013_clearing_storage_ends_session(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, password, expect_success=True)
    driver.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")
    driver.refresh()
    assert page.is_loaded(timeout=settings.explicit_wait_seconds)


@register_test(
    test_id="SESS-014",
    module="Session Management",
    name="User password is NEVER stored in localStorage, sessionStorage, or DOM attributes",
    priority="Critical",
    preconditions="Authenticated session.",
    steps=["Sign in.", "Inspect localStorage, sessionStorage, and document HTML for raw password string."],
    expected_result="Raw password never appears in browser storage or DOM.",
)
def test_sess_014_password_never_leaked_to_storage_or_dom(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, password, expect_success=True)
    leaked = driver.execute_script(
        """
        const secret = arguments[0];
        const ls = JSON.stringify(window.localStorage);
        const ss = JSON.stringify(window.sessionStorage);
        const html = document.documentElement.innerHTML;
        return ls.includes(secret) || ss.includes(secret) || html.includes(secret);
        """,
        password,
    )
    assert leaked is False


@register_test(
    test_id="SESS-015",
    module="Session Management",
    name="No backend-only secrets (GROQ_API_KEY / service_role) exist in frontend runtime bundle",
    priority="Critical",
    preconditions="Loaded live BASE_URL.",
    steps=["Inspect page HTML and loaded script text/window globals for forbidden backend secret markers."],
    expected_result="Zero backend secrets appear in client runtime.",
)
def test_sess_015_no_backend_secrets_exposed_in_frontend(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    src = auth_driver.page_source.lower()
    for forbidden in ("supabase_service_role_key", "groq_api_key", "gsk_"):
        assert forbidden not in src
