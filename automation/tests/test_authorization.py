"""Authorization & Access Control Selenium test suite (AUTHZ-001 through AUTHZ-020 — 20 tests)."""

from __future__ import annotations

import requests

from pages.calendar_page import CalendarPage
from pages.login_page import LoginPage
from utils.registry import register_test


@register_test(
    test_id="AUTHZ-001",
    module="Authorization",
    name="Unauthenticated access to / renders AuthPage instead of Dashboard",
    priority="Critical",
    preconditions="Unauthenticated browser session.",
    steps=["Navigate to BASE_URL/.", "Verify Authentication tablist is shown and sidebar is absent."],
    expected_result="Dashboard is protected and AuthPage is displayed.",
)
def test_authz_001_unauthenticated_root_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/")
    assert page.is_loaded()
    assert not page.is_authenticated_shell_visible(timeout=2)


@register_test(
    test_id="AUTHZ-002",
    module="Authorization",
    name="Unauthenticated access to /calendar renders AuthPage",
    priority="Critical",
    preconditions="Unauthenticated browser session.",
    steps=["Navigate directly to BASE_URL/calendar.", "Verify AuthPage is rendered."],
    expected_result="Calendar route cannot be viewed without authentication.",
)
def test_authz_002_unauthenticated_calendar_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/calendar")
    assert page.is_loaded()


@register_test(
    test_id="AUTHZ-003",
    module="Authorization",
    name="Unauthenticated access to /symptoms renders AuthPage",
    priority="Critical",
    preconditions="Unauthenticated browser session.",
    steps=["Navigate directly to BASE_URL/symptoms.", "Verify AuthPage is rendered."],
    expected_result="Symptoms journal is protected behind authentication.",
)
def test_authz_003_unauthenticated_symptoms_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/symptoms")
    assert page.is_loaded()


@register_test(
    test_id="AUTHZ-004",
    module="Authorization",
    name="Unauthenticated access to /nutrition renders AuthPage",
    priority="High",
    preconditions="Unauthenticated browser session.",
    steps=["Navigate directly to BASE_URL/nutrition.", "Verify AuthPage is rendered."],
    expected_result="Nutrition guide route is protected behind authentication.",
)
def test_authz_004_unauthenticated_nutrition_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/nutrition")
    assert page.is_loaded()


@register_test(
    test_id="AUTHZ-005",
    module="Authorization",
    name="Unauthenticated access to /biopulse renders AuthPage",
    priority="Critical",
    preconditions="Unauthenticated browser session.",
    steps=["Navigate directly to BASE_URL/biopulse.", "Verify AuthPage is rendered."],
    expected_result="BioPulse AI route is protected behind authentication.",
)
def test_authz_005_unauthenticated_biopulse_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/biopulse")
    assert page.is_loaded()


@register_test(
    test_id="AUTHZ-006",
    module="Authorization",
    name="Unauthenticated access to /learn renders AuthPage in workspace shell",
    priority="Medium",
    preconditions="Unauthenticated browser session.",
    steps=["Navigate directly to BASE_URL/learn.", "Verify AuthPage gate is active."],
    expected_result="AuthenticatedWorkspace renders AuthPage when user is null.",
)
def test_authz_006_unauthenticated_learn_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/learn")
    assert page.is_loaded()


@register_test(
    test_id="AUTHZ-007",
    module="Authorization",
    name="Unauthenticated access to /profile renders AuthPage",
    priority="Critical",
    preconditions="Unauthenticated browser session.",
    steps=["Navigate directly to BASE_URL/profile.", "Verify AuthPage is rendered."],
    expected_result="Profile & Preferences route cannot be viewed without authentication.",
)
def test_authz_007_unauthenticated_profile_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/profile")
    assert page.is_loaded()


@register_test(
    test_id="AUTHZ-008",
    module="Authorization",
    name="Unauthenticated access to arbitrary unknown route renders AuthPage",
    priority="Medium",
    preconditions="Unauthenticated browser session.",
    steps=["Navigate to BASE_URL/nonexistent-admin-route.", "Verify AuthPage is displayed."],
    expected_result="Unknown routes do not expose any workspace UI to unauthenticated visitors.",
)
def test_authz_008_unauthenticated_unknown_route_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/nonexistent-admin-route")
    assert page.is_loaded()


@register_test(
    test_id="AUTHZ-009",
    module="Authorization",
    name="Tampered auth token in browser storage cannot access protected Profile workspace after reload",
    priority="Critical",
    preconditions="Fresh browser session authenticated then token corrupted.",
    steps=[
        "Sign in with dedicated test account.",
        "Overwrite localStorage auth tokens with forged JWT.",
        "Reload /profile and verify user is forced back to AuthPage.",
    ],
    expected_result="Forged token is rejected and protected Profile UI is blocked.",
)
def test_authz_009_tampered_token_forced_to_auth_page(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    login = LoginPage(driver, settings)
    login.open()
    login.login(email, password, expect_success=True)
    driver.execute_script(
        """
        window.localStorage.setItem('periodbio_local_access_token', 'forged.invalid.token');
        Object.keys(window.localStorage)
          .filter(k => k.includes('auth-token'))
          .forEach(k => window.localStorage.setItem(k, JSON.stringify({access_token: 'forged.invalid.token'})));
        """
    )
    login.open_route("/profile")
    assert login.is_loaded(timeout=settings.explicit_wait_seconds)
    assert not login.is_authenticated_shell_visible(timeout=2)


@register_test(
    test_id="AUTHZ-010",
    module="Authorization",
    name="Unauthenticated /calendar request leaks zero user email or period history into DOM",
    priority="Critical",
    preconditions="Unauthenticated browser session.",
    steps=["Open /calendar directly.", "Inspect rendered DOM text for period cards or user workspace controls."],
    expected_result="Zero Logged Periods cards, Sign out buttons, or private user records exist in DOM.",
)
def test_authz_010_unauthenticated_calendar_dom_has_zero_private_data(driver, settings, data_manager):
    page = LoginPage(driver, settings)
    page.open_route("/calendar")
    assert page.is_loaded()
    dom_text = page.body_text()
    assert "Logged Periods" not in dom_text
    assert "Sign out" not in dom_text
    if settings.test_user_email:
        assert settings.test_user_email.lower() not in dom_text.lower()


@register_test(
    test_id="AUTHZ-011",
    module="Authorization",
    name="Unauthenticated /profile request leaks zero biometric or preference fields into DOM",
    priority="Critical",
    preconditions="Unauthenticated browser session.",
    steps=["Open /profile directly.", "Verify Profile form inputs and dietary preference dropdown are absent."],
    expected_result="No profile inputs, dietary selects, or BMR settings exist in DOM while unauthenticated.",
)
def test_authz_011_unauthenticated_profile_dom_has_zero_private_data(driver, settings):
    page = LoginPage(driver, settings)
    page.open_route("/profile")
    assert page.is_loaded()
    dom_text = page.body_text()
    assert "Profile & Preferences" not in dom_text
    assert "Optional BMR Estimation Inputs" not in dom_text


def _browser_unauth_fetch_status(driver, api_base: str, path: str) -> int:
    """Perform an unauthenticated browser fetch() from the live app origin to verify real CORS + 401."""
    return int(
        driver.execute_async_script(
            """
            const url = arguments[0];
            const done = arguments[arguments.length - 1];
            fetch(url, { method: 'GET', headers: { 'Content-Type': 'application/json' } })
              .then(r => done(r.status))
              .catch(() => done(-1));
            """,
            f"{api_base}{path}",
        )
    )


@register_test(
    test_id="AUTHZ-012",
    module="Authorization",
    name="Browser fetch from live origin to /api/v1/cycles/status without Bearer token returns HTTP 401",
    priority="Critical",
    preconditions="Live BASE_URL and API_BASE_URL configured.",
    steps=["Open live BASE_URL in Chrome.", "Execute unauthenticated fetch() to /api/v1/cycles/status.", "Verify HTTP 401."],
    expected_result="Live browser cross-origin request without token is denied with HTTP 401.",
)
def test_authz_012_browser_fetch_cycles_status_requires_auth(driver, settings, verified_api_base_url):
    LoginPage(driver, settings).open()
    status_code = _browser_unauth_fetch_status(driver, verified_api_base_url, "/api/v1/cycles/status")
    assert status_code == 401


@register_test(
    test_id="AUTHZ-013",
    module="Authorization",
    name="Browser fetch from live origin to /api/v1/insights/today without Bearer token returns HTTP 401",
    priority="Critical",
    preconditions="Live BASE_URL and API_BASE_URL configured.",
    steps=["Open live BASE_URL in Chrome.", "Execute unauthenticated fetch() to /api/v1/insights/today.", "Verify HTTP 401."],
    expected_result="Daily insights endpoint enforces Bearer auth on browser requests (HTTP 401).",
)
def test_authz_013_browser_fetch_today_insights_requires_auth(driver, settings, verified_api_base_url):
    LoginPage(driver, settings).open()
    status_code = _browser_unauth_fetch_status(driver, verified_api_base_url, "/api/v1/insights/today")
    assert status_code == 401


@register_test(
    test_id="AUTHZ-014",
    module="Authorization",
    name="Browser fetch from live origin to /api/v1/symptoms/analytics without Bearer token returns HTTP 401",
    priority="High",
    preconditions="Live BASE_URL and API_BASE_URL configured.",
    steps=["Open live BASE_URL in Chrome.", "Execute unauthenticated fetch() to /api/v1/symptoms/analytics.", "Verify HTTP 401."],
    expected_result="Symptom analytics endpoint rejects unauthenticated browser requests with HTTP 401.",
)
def test_authz_014_browser_fetch_symptom_analytics_requires_auth(driver, settings, verified_api_base_url):
    LoginPage(driver, settings).open()
    status_code = _browser_unauth_fetch_status(driver, verified_api_base_url, "/api/v1/symptoms/analytics")
    assert status_code == 401


@register_test(
    test_id="AUTHZ-015",
    module="Authorization",
    name="[API Check] Protected GET /api/v1/profile rejects unauthenticated HTTP request with 401",
    priority="Critical",
    preconditions="Live BASE_URL verified PASSED and live API_BASE_URL configured.",
    steps=["Verify deployment gate passed.", "Send direct HTTP GET /api/v1/profile without Authorization header.", "Verify HTTP 401."],
    expected_result="Backend responds with HTTP 401 Unauthorized.",
    test_type="API (HTTP)",
)
def test_authz_015_api_profile_requires_auth(settings, verified_api_base_url):
    resp = requests.get(f"{verified_api_base_url}/api/v1/profile", timeout=settings.api_timeout_seconds)
    assert resp.status_code == 401


@register_test(
    test_id="AUTHZ-016",
    module="Authorization",
    name="[API Check] Protected GET /api/v1/cycles/periods rejects unauthenticated HTTP request with 401",
    priority="Critical",
    preconditions="Live BASE_URL verified PASSED and live API_BASE_URL configured.",
    steps=["Verify deployment gate passed.", "Send direct HTTP GET /api/v1/cycles/periods without Authorization header.", "Verify HTTP 401."],
    expected_result="Backend responds with HTTP 401 Unauthorized.",
    test_type="API (HTTP)",
)
def test_authz_016_api_periods_requires_auth(settings, verified_api_base_url):
    resp = requests.get(f"{verified_api_base_url}/api/v1/cycles/periods", timeout=settings.api_timeout_seconds)
    assert resp.status_code == 401


@register_test(
    test_id="AUTHZ-017",
    module="Authorization",
    name="[API Check] Protected GET /api/v1/symptoms rejects unauthenticated HTTP request with 401",
    priority="Critical",
    preconditions="Live BASE_URL verified PASSED and live API_BASE_URL configured.",
    steps=["Verify deployment gate passed.", "Send direct HTTP GET /api/v1/symptoms without Authorization header.", "Verify HTTP 401."],
    expected_result="Backend responds with HTTP 401 Unauthorized.",
    test_type="API (HTTP)",
)
def test_authz_017_api_symptoms_requires_auth(settings, verified_api_base_url):
    resp = requests.get(f"{verified_api_base_url}/api/v1/symptoms", timeout=settings.api_timeout_seconds)
    assert resp.status_code == 401


@register_test(
    test_id="AUTHZ-018",
    module="Authorization",
    name="[API Check] Protected GET /api/v1/biopulse/conversations rejects forged Bearer token with 401",
    priority="Critical",
    preconditions="Live BASE_URL verified PASSED and live API_BASE_URL configured.",
    steps=["Verify deployment gate passed.", "Send direct HTTP GET /api/v1/biopulse/conversations with invalid JWT.", "Verify HTTP 401."],
    expected_result="Forged JWT is rejected with HTTP 401.",
    test_type="API (HTTP)",
)
def test_authz_018_api_biopulse_rejects_forged_jwt(settings, verified_api_base_url):
    resp = requests.get(
        f"{verified_api_base_url}/api/v1/biopulse/conversations",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        timeout=settings.api_timeout_seconds,
    )
    assert resp.status_code == 401


@register_test(
    test_id="AUTHZ-019",
    module="Authorization",
    name="[API Check] Public GET /health responds 200 without leaking secrets or tokens",
    priority="High",
    preconditions="Live BASE_URL verified PASSED and live API_BASE_URL configured.",
    steps=["Verify deployment gate passed.", "Send direct HTTP GET /health.", "Verify HTTP 200 and zero secret leakage."],
    expected_result="Health endpoint returns status='ok' with zero secret leakage.",
    test_type="API (HTTP)",
)
def test_authz_019_health_endpoint_safe_response(settings, verified_api_base_url):
    resp = requests.get(f"{verified_api_base_url}/health", timeout=settings.api_timeout_seconds)
    assert resp.status_code == 200
    body = resp.text.lower()
    assert resp.json().get("status") == "ok"
    for forbidden in ("service_role", "gsk_", "jwt_secret", "password"):
        assert forbidden not in body


@register_test(
    test_id="AUTHZ-020",
    module="Authorization",
    name="Cross-user isolation: secondary test account cannot view primary user's unique period note",
    priority="Critical",
    preconditions="Primary and secondary dedicated automation accounts configured.",
    steps=[
        "Sign in as User A, create a tagged historical period note, sign out.",
        "Sign in as User B, navigate to Calendar, confirm User A's note is not visible.",
        "Sign back in as User A and delete the test period entry.",
    ],
    expected_result="User B sees zero records belonging to User A (RLS isolation verified).",
    tags=["mutating", "requires_secondary_user"],
)
def test_authz_020_cross_user_data_isolation(driver, settings, data_manager):
    email_a, pwd_a = data_manager.require_primary_credentials()
    email_b, pwd_b = data_manager.require_secondary_credentials()
    marker = data_manager.unique_note("ISOLATION")
    target_date = data_manager.unique_historical_date(base_days_ago=220)

    login = LoginPage(driver, settings)
    cal = CalendarPage(driver, settings)
    login.open()
    login.login(email_a, pwd_a, expect_success=True)
    try:
        cal.open()
        cal.open_log_period_modal()
        cal.submit_period_modal(start_date=target_date, flow="light", notes=marker)
        assert cal.find_period_card_by_text(marker) is not None
        cal.sign_out()

        login.login(email_b, pwd_b, expect_success=True)
        cal.open()
        assert cal.find_period_card_by_text(marker) is None
        cal.sign_out()
    finally:
        if login.is_loaded(timeout=3):
            login.login(email_a, pwd_a, expect_success=True)
        cal.open()
        cal.delete_period_by_text(marker)
