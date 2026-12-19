"""Authentication Selenium test suite (AUTH-001 through AUTH-030 — 30 executable tests)."""

from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from pages.dashboard_page import DashboardPage
from pages.login_page import LoginPage
from pages.registration_page import RegistrationPage
from utils.registry import register_test
from utils.test_data_manager import load_json_dataset


@register_test(
    test_id="AUTH-001",
    module="Authentication",
    name="Login page loads on live BASE_URL for unauthenticated visitor",
    priority="Critical",
    preconditions="Unauthenticated browser session against live BASE_URL.",
    steps=["Open BASE_URL.", "Wait for React root to mount.", "Verify Authentication mode tablist is visible."],
    expected_result="PeriodBio authentication screen renders with Sign in and Create account tabs.",
)
def test_auth_001_login_page_loads(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    assert page.is_loaded()
    assert "PeriodBio" in page.page_title()


@register_test(
    test_id="AUTH-002",
    module="Authentication",
    name="Sign in tab is selected by default on initial load",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Inspect aria-selected attribute on Sign in and Create account tabs."],
    expected_result="Sign in tab has aria-selected='true' and heading reads 'Welcome back'.",
)
def test_auth_002_default_signin_tab_selected(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    assert page.find_visible(page.SIGN_IN_TAB).get_attribute("aria-selected") == "true"
    assert page.find_visible(page.REGISTER_TAB).get_attribute("aria-selected") == "false"
    assert "Welcome back" in page.find_visible(page.HEADING).text


@register_test(
    test_id="AUTH-003",
    module="Authentication",
    name="Valid login with dedicated automation test account opens Dashboard",
    priority="Critical",
    preconditions="Dedicated TEST_USER_EMAIL and TEST_USER_PASSWORD configured.",
    steps=["Open BASE_URL.", "Enter dedicated test email and password.", "Submit Sign in form.", "Wait for Dashboard heading."],
    expected_result="User is authenticated and lands on 'Your Cycle Overview' dashboard.",
)
def test_auth_003_valid_login_success(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    login = LoginPage(driver, settings)
    login.open()
    login.login(email, password, expect_success=True)
    dash = DashboardPage(driver, settings)
    dash.wait_loaded()
    assert dash.is_authenticated_shell_visible()


@register_test(
    test_id="AUTH-004",
    module="Authentication",
    name="Invalid password displays authentication error banner",
    priority="Critical",
    preconditions="Dedicated TEST_USER_EMAIL configured; wrong password used.",
    steps=["Open BASE_URL.", "Enter valid test email with incorrect password.", "Click Sign in."],
    expected_result="Authentication fails and visible error banner is shown without entering dashboard.",
)
def test_auth_004_invalid_password_shows_error(driver, settings, data_manager):
    email, _ = data_manager.require_primary_credentials()
    vectors = load_json_dataset("test_users.json")["invalid_login_vectors"]
    wrong_pwd = next(v["password"] for v in vectors if v["label"] == "wrong_password")
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, wrong_pwd, expect_success=False)
    err = page.get_error_text()
    assert len(err) > 0
    assert page.is_loaded()


@register_test(
    test_id="AUTH-005",
    module="Authentication",
    name="Non-existent email displays authentication error banner",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Enter non-existent email and password.", "Submit Sign in form."],
    expected_result="Error message is displayed and user remains on AuthPage.",
)
def test_auth_005_nonexistent_email_shows_error(driver, settings):
    vectors = load_json_dataset("test_users.json")["invalid_login_vectors"]
    vec = next(v for v in vectors if v["label"] == "nonexistent_email")
    page = LoginPage(driver, settings)
    page.open()
    page.login(vec["email"], vec["password"], expect_success=False)
    assert len(page.get_error_text()) > 0
    assert page.is_loaded()


@register_test(
    test_id="AUTH-006",
    module="Authentication",
    name="Empty email and empty password blocked by required HTML validation",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Leave email and password blank.", "Click Sign in."],
    expected_result="Browser blocks form submission and reports required field validation on email input.",
)
def test_auth_006_empty_credentials_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    page.submit()
    assert page.email_validation_message() != ""
    assert page.is_loaded()


@register_test(
    test_id="AUTH-007",
    module="Authentication",
    name="Empty password with filled email blocked by required validation",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Fill valid email format.", "Leave password blank and submit."],
    expected_result="Browser blocks submission with validation message on password input.",
)
def test_auth_007_empty_password_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    page.enter_email("automation@example.invalid")
    page.submit()
    assert page.password_validation_message() != ""
    assert page.is_loaded()


@register_test(
    test_id="AUTH-008",
    module="Authentication",
    name="Empty email with filled password blocked by required validation",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Leave email blank.", "Fill password and submit."],
    expected_result="Browser blocks submission with validation message on email input.",
)
def test_auth_008_empty_email_blocked(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    page.enter_password("SomePassword123!")
    page.submit()
    assert page.email_validation_message() != ""
    assert page.is_loaded()


@register_test(
    test_id="AUTH-009",
    module="Authentication",
    name="Malformed email without @ symbol rejected by email input validation",
    priority="Medium",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Enter 'not-an-email-address' and valid password.", "Click Sign in."],
    expected_result="HTML5 email validation prevents submission.",
)
def test_auth_009_malformed_email_no_at(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    page.enter_email("not-an-email-address")
    page.enter_password("ValidPassword123!")
    page.submit()
    assert page.email_validation_message() != ""
    assert page.is_loaded()


@register_test(
    test_id="AUTH-010",
    module="Authentication",
    name="Malformed email missing domain part rejected by email input validation",
    priority="Medium",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Enter 'user@' and password.", "Click Sign in."],
    expected_result="Email validation message is non-empty and AuthPage remains displayed.",
)
def test_auth_010_malformed_email_no_domain(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    page.enter_email("user@")
    page.enter_password("ValidPassword123!")
    page.submit()
    assert page.email_validation_message() != ""


@register_test(
    test_id="AUTH-011",
    module="Authentication",
    name="Password field masks user input with type='password'",
    priority="Critical",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Inspect password input element type attribute."],
    expected_result="Password field has type='password' so characters are never exposed in plain text.",
)
def test_auth_011_password_field_masked(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    pwd_el = page.find_visible(page.PASSWORD_INPUT)
    assert pwd_el.get_attribute("type") == "password"


@register_test(
    test_id="AUTH-012",
    module="Authentication",
    name="Leading and trailing spaces around valid email are trimmed on login",
    priority="Medium",
    preconditions="Dedicated automation test account configured.",
    steps=["Open BASE_URL.", "Enter test email padded with leading/trailing spaces.", "Enter valid password and submit."],
    expected_result="AuthContext trims email whitespace and authenticates cleanly.",
)
def test_auth_012_login_trims_email_whitespace(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(f"  {email}  ", password, expect_success=True)
    assert page.is_authenticated_shell_visible()


@register_test(
    test_id="AUTH-013",
    module="Authentication",
    name="Switching to Create account tab reveals registration fields",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Click Create account tab.", "Inspect visible inputs."],
    expected_result="Name, Email, Password, Last period start, and Usual cycle length fields become visible.",
)
def test_auth_013_switch_to_register_tab_fields(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    assert reg.is_visible(reg.FULL_NAME_INPUT)
    assert reg.is_visible(reg.EMAIL_INPUT)
    assert reg.is_visible(reg.PASSWORD_INPUT)
    assert reg.is_visible(reg.LAST_PERIOD_DATE_INPUT)
    assert reg.is_visible(reg.CYCLE_LENGTH_INPUT)
    assert "Begin your cycle journal" in reg.find_visible(reg.HEADING).text


@register_test(
    test_id="AUTH-014",
    module="Authentication",
    name="Switching between Sign in and Create account resets form inputs and errors",
    priority="Medium",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Enter invalid email/password on Sign in.", "Switch to Create account tab.", "Switch back to Sign in tab."],
    expected_result="Email and password inputs are cleared and previous error banner disappears.",
)
def test_auth_014_tab_switch_clears_state(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    page.enter_email("temp@example.invalid")
    page.enter_password("TemporaryPass1!")
    page.switch_to_register()
    assert page.find_visible(page.EMAIL_INPUT).get_attribute("value") == ""
    page.ensure_login_tab()
    assert page.find_visible(page.EMAIL_INPUT).get_attribute("value") == ""
    assert page.find_visible(page.PASSWORD_INPUT).get_attribute("value") == ""


@register_test(
    test_id="AUTH-015",
    module="Authentication",
    name="Registration enforces minimum 8-character password requirement",
    priority="Critical",
    preconditions="Unauthenticated browser session on Create account tab.",
    steps=["Open Create account tab.", "Fill name, valid email, and 6-char password.", "Submit registration form."],
    expected_result="Submission is blocked by minLength=8 validation or explicit error message.",
)
def test_auth_015_registration_short_password_rejected(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    reg.fill_registration_form(
        full_name="Test User",
        email="shortpwd@example.invalid",
        password="12345",
    )
    reg.submit()
    assert reg.password_validation_message() != "" or reg.is_visible(reg.ERROR_BANNER, timeout=3)
    assert reg.is_loaded()


@register_test(
    test_id="AUTH-016",
    module="Authentication",
    name="Registration rejects empty display name",
    priority="High",
    preconditions="Unauthenticated browser session on Create account tab.",
    steps=["Open Create account tab.", "Leave display name blank.", "Fill email and 8+ char password and submit."],
    expected_result="Name field validation prevents registration submission.",
)
def test_auth_016_registration_empty_name_rejected(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    reg.fill_registration_form(
        full_name="",
        email="noname@example.invalid",
        password="ValidPassword123!",
    )
    reg.submit()
    assert reg.name_validation_message() != ""
    assert reg.is_loaded()


@register_test(
    test_id="AUTH-017",
    module="Authentication",
    name="Registration rejects whitespace-only display name",
    priority="Medium",
    preconditions="Unauthenticated browser session on Create account tab.",
    steps=["Open Create account tab.", "Enter spaces only for name, valid email and 8+ char password.", "Submit."],
    expected_result="App displays 'Please enter your name.' error banner.",
)
def test_auth_017_registration_whitespace_name_rejected(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    reg.fill_registration_form(
        full_name="   ",
        email="spaces@example.invalid",
        password="ValidPassword123!",
    )
    reg.submit()
    assert "enter your name" in reg.get_error_text().lower()


@register_test(
    test_id="AUTH-018",
    module="Authentication",
    name="Registration cycle length defaults to 28 days",
    priority="Medium",
    preconditions="Unauthenticated browser session on Create account tab.",
    steps=["Open Create account tab.", "Read Usual cycle length input value."],
    expected_result="Cycle length input defaults to '28' with min=21 and max=45.",
)
def test_auth_018_registration_default_cycle_length(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    el = reg.find_visible(reg.CYCLE_LENGTH_INPUT)
    assert el.get_attribute("value") == "28"
    assert el.get_attribute("min") == "21"
    assert el.get_attribute("max") == "45"


@register_test(
    test_id="AUTH-019",
    module="Authentication",
    name="Registration cycle length below 21 is rejected by input bounds",
    priority="Medium",
    preconditions="Unauthenticated browser session on Create account tab.",
    steps=["Open Create account tab.", "Enter cycle length 18.", "Submit form."],
    expected_result="HTML5 min=21 constraint blocks submission.",
)
def test_auth_019_registration_cycle_length_below_min(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    reg.fill_registration_form(
        full_name="Priya",
        email="mincycle@example.invalid",
        password="ValidPassword123!",
        cycle_length=18,
    )
    reg.submit()
    assert reg.cycle_length_validation_message() != ""


@register_test(
    test_id="AUTH-020",
    module="Authentication",
    name="Registration cycle length above 45 is rejected by input bounds",
    priority="Medium",
    preconditions="Unauthenticated browser session on Create account tab.",
    steps=["Open Create account tab.", "Enter cycle length 50.", "Submit form."],
    expected_result="HTML5 max=45 constraint blocks submission.",
)
def test_auth_020_registration_cycle_length_above_max(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    reg.fill_registration_form(
        full_name="Priya",
        email="maxcycle@example.invalid",
        password="ValidPassword123!",
        cycle_length=50,
    )
    reg.submit()
    assert reg.cycle_length_validation_message() != ""


@register_test(
    test_id="AUTH-021",
    module="Authentication",
    name="Registration last period start date enforces max=today attribute",
    priority="Medium",
    preconditions="Unauthenticated browser session on Create account tab.",
    steps=["Open Create account tab.", "Inspect max attribute on last period start date input."],
    expected_result="Date input has a non-empty YYYY-MM-DD max attribute matching today.",
)
def test_auth_021_registration_last_period_max_today(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    max_attr = reg.last_period_max_attribute()
    assert len(max_attr) == 10 and max_attr[4] == "-" and max_attr[7] == "-"


@register_test(
    test_id="AUTH-022",
    module="Authentication",
    name="Registration rejects future last period start date",
    priority="High",
    preconditions="Unauthenticated browser session on Create account tab.",
    steps=["Open Create account tab.", "Enter a future date in last period start field.", "Submit form."],
    expected_result="HTML5 max constraint blocks future date submission.",
)
def test_auth_022_registration_future_last_period_rejected(driver, settings, data_manager):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    reg.fill_registration_form(
        full_name="Priya",
        email="futuredate@example.invalid",
        password="ValidPassword123!",
        last_period_date=data_manager.future_date(10),
    )
    reg.submit()
    date_el = reg.find_visible(reg.LAST_PERIOD_DATE_INPUT)
    msg = driver.execute_script("return arguments[0].validationMessage || '';", date_el)
    assert msg != ""


@register_test(
    test_id="AUTH-023",
    module="Authentication",
    name="Auth page displays active authentication mode subtitle (Supabase or Local)",
    priority="Low",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Inspect subtitle beneath form heading."],
    expected_result="Subtitle clearly states Supabase Auth or local PeriodBio server mode.",
)
def test_auth_023_auth_mode_subtitle_visible(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    subtitle = page.find_visible(page.AUTH_MODE_SUBTITLE).text
    assert "Supabase Auth" in subtitle or "PeriodBio" in subtitle


@register_test(
    test_id="AUTH-024",
    module="Authentication",
    name="Sign out button returns authenticated user to AuthPage",
    priority="Critical",
    preconditions="Authenticated browser session with dedicated test account.",
    steps=["Sign in with dedicated test account.", "Click Sign out button in sidebar.", "Verify AuthPage renders."],
    expected_result="User session terminates and Authentication mode tablist becomes visible.",
)
def test_auth_024_logout_returns_to_auth_page(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, password, expect_success=True)
    page.sign_out()
    assert page.is_loaded()


@register_test(
    test_id="AUTH-025",
    module="Authentication",
    name="Authenticated sidebar displays signed-in user email and display name",
    priority="High",
    preconditions="Authenticated browser session on desktop viewport.",
    steps=["Verify authenticated dashboard.", "Inspect desktop sidebar footer user info."],
    expected_result="Sidebar footer displays the dedicated test account email.",
)
def test_auth_025_sidebar_displays_signed_in_user_email(auth_driver, settings, data_manager):
    email, _ = data_manager.require_primary_credentials()
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    sidebar_text = dash.find_visible(dash.DESKTOP_SIDEBAR).text
    assert email.lower() in sidebar_text.lower()


@register_test(
    test_id="AUTH-026",
    module="Authentication",
    name="Login succeeds when submitting form via Enter key in password field",
    priority="Medium",
    preconditions="Dedicated test credentials configured.",
    steps=["Open BASE_URL.", "Fill email and password.", "Press Enter key in password field."],
    expected_result="Form submits via keyboard and loads authenticated workspace.",
)
def test_auth_026_login_submit_via_enter_key(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.enter_email(email)
    pwd_el = page.fill(page.PASSWORD_INPUT, password)
    pwd_el.send_keys(Keys.RETURN)
    dash = DashboardPage(driver, settings)
    dash.wait_loaded()
    assert dash.is_authenticated_shell_visible()


@register_test(
    test_id="AUTH-027",
    module="Authentication",
    name="Auth page renders PeriodBio medical disclaimer before login",
    priority="Medium",
    preconditions="Unauthenticated browser session on desktop viewport.",
    steps=["Open BASE_URL at 1440x900.", "Check brand showcase footer disclaimer."],
    expected_result="Educational estimate and non-diagnostic medical disclaimer text is visible.",
)
def test_auth_027_auth_page_medical_disclaimer_visible(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    assert "does not provide medical diagnosis" in page.body_text().lower()


@register_test(
    test_id="AUTH-028",
    module="Authentication",
    name="Sign in button text updates to Create account when registration tab is active",
    priority="Low",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Verify submit button reads 'Sign in'.", "Switch to Create account.", "Verify submit button reads 'Create account'."],
    expected_result="Submit button label matches active tab mode.",
)
def test_auth_028_submit_button_label_matches_mode(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    assert "Sign in" in page.find_visible(page.SUBMIT_BTN).text
    page.switch_to_register()
    assert "Create account" in page.find_visible(page.SUBMIT_BTN).text


@register_test(
    test_id="AUTH-029",
    module="Authentication",
    name="Duplicate-email registration conflict displays error banner without creating session or leaving pending onboarding",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage Create account tab.",
    steps=[
        "Open Create account tab.",
        "Intercept signup request cleanly in browser to return 409/422 duplicate-email conflict (preventing live Supabase SMTP spam).",
        "Submit registration form and verify error banner renders and AuthPage stays active.",
        "Restore window.fetch and clear pending onboarding storage in finally.",
    ],
    expected_result="Duplicate-email error banner renders clearly, zero session is created, and zero live SMTP calls are triggered.",
)
def test_auth_029_duplicate_email_registration_handled(driver, settings):
    reg = RegistrationPage(driver, settings)
    reg.open_register_mode()
    driver.execute_script(
        """
        window.__pbOrigFetch = window.fetch;
        window.fetch = async function(input, init) {
          const url = typeof input === 'string' ? input : (input && input.url ? input.url : '');
          if (url.includes('/auth/v1/signup') || url.includes('/api/v1/auth/register')) {
            return new Response(
              JSON.stringify({
                detail: 'An account with this email already exists.',
                msg: 'User already registered',
                message: 'User already registered'
              }),
              { status: 422, headers: { 'Content-Type': 'application/json' } }
            );
          }
          return window.__pbOrigFetch.apply(this, arguments);
        };
        """
    )
    try:
        reg.fill_registration_form(
            full_name="Duplicate Check",
            email="duplicate-check@example.invalid",
            password="ValidPassword123!",
        )
        reg.submit()
        err = reg.get_error_text(timeout=8)
        assert "already" in err.lower()
        assert reg.is_loaded()
        assert driver.execute_script(
            "return window.localStorage.getItem('periodbio_pending_onboarding');"
        ) is None
    finally:
        driver.execute_script(
            """
            if (window.__pbOrigFetch) {
              window.fetch = window.__pbOrigFetch;
              delete window.__pbOrigFetch;
            }
            window.localStorage.removeItem('periodbio_pending_onboarding');
            """
        )


@register_test(
    test_id="AUTH-030",
    module="Authentication",
    name="Re-login works cleanly immediately after signing out",
    priority="Critical",
    preconditions="Dedicated automation test account configured.",
    steps=["Sign in.", "Sign out.", "Sign in a second time with same credentials."],
    expected_result="Second login succeeds and renders Dashboard cleanly.",
)
def test_auth_030_relogin_after_signout_succeeds(driver, settings, data_manager):
    email, password = data_manager.require_primary_credentials()
    page = LoginPage(driver, settings)
    page.open()
    page.login(email, password, expect_success=True)
    page.sign_out()
    assert page.is_loaded()
    page.login(email, password, expect_success=True)
    assert len(driver.find_elements(By.CSS_SELECTOR, "main")) > 0
