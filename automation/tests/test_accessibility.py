"""Accessibility Selenium test suite (A11Y-001 through A11Y-015 — 15 executable tests)."""

from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from pages.biopulse_page import BioPulsePage
from pages.calendar_page import CalendarPage
from pages.dashboard_page import DashboardPage
from pages.learn_page import LearnPage
from pages.login_page import LoginPage
from pages.profile_page import ProfilePage
from pages.symptoms_page import SymptomsPage
from utils.registry import register_test
from utils.waits import wait_until


@register_test(
    test_id="A11Y-001",
    module="Accessibility",
    name="HTML document declares lang='en' and non-empty descriptive <title>",
    priority="High",
    preconditions="Live BASE_URL accessible.",
    steps=["Open BASE_URL.", "Inspect <html lang> and document.title."],
    expected_result="html[lang='en'] is present and title describes PeriodBio.",
)
def test_a11y_001_document_lang_and_title(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    lang = driver.find_element(By.TAG_NAME, "html").get_attribute("lang")
    assert lang == "en"
    assert "PeriodBio" in page.page_title()


@register_test(
    test_id="A11Y-002",
    module="Accessibility",
    name="AuthPage uses accessible role='tablist', role='tab', and aria-selected semantics",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open BASE_URL.", "Verify tablist aria-label and both tab buttons' role & aria-selected attributes."],
    expected_result="Sign in / Create account switcher implements ARIA tablist pattern.",
)
def test_a11y_002_auth_tablist_aria_semantics(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    tablist = page.find_visible(page.TABLIST)
    tabs = tablist.find_elements(By.CSS_SELECTOR, "button[role='tab']")
    assert len(tabs) == 2
    assert {t.get_attribute("aria-selected") for t in tabs} == {"true", "false"}


@register_test(
    test_id="A11Y-003",
    module="Accessibility",
    name="Authenticated workspace exposes semantic <aside>, <nav>, <main>, and <footer> landmarks",
    priority="High",
    preconditions="Authenticated desktop session.",
    steps=["Open Dashboard.", "Inspect presence of semantic HTML5 landmark regions."],
    expected_result="aside, nav, main, and footer landmarks all exist in DOM.",
)
def test_a11y_003_workspace_semantic_landmarks(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    for tag in ("aside", "nav", "main", "footer"):
        assert len(auth_driver.find_elements(By.TAG_NAME, tag)) >= 1


@register_test(
    test_id="A11Y-004",
    module="Accessibility",
    name="Every authenticated page renders a single clear <h1> heading",
    priority="High",
    preconditions="Authenticated session.",
    steps=["Visit Dashboard, Calendar, Symptoms, Nutrition, BioPulse, Learn, Profile.", "Verify exactly one visible <h1> on each."],
    expected_result="Each view presents a single primary h1 landmark heading.",
)
def test_a11y_004_single_h1_per_authenticated_view(auth_driver, settings):
    from pages.nutrition_page import NutritionPage

    pages = [
        ("/", DashboardPage(auth_driver, settings)),
        ("/calendar", CalendarPage(auth_driver, settings)),
        ("/symptoms", SymptomsPage(auth_driver, settings)),
        ("/nutrition", NutritionPage(auth_driver, settings)),
        ("/biopulse", BioPulsePage(auth_driver, settings)),
        ("/learn", LearnPage(auth_driver, settings)),
        ("/profile", ProfilePage(auth_driver, settings)),
    ]
    for route, page_obj in pages:
        page_obj.open()
        h1s = [el for el in auth_driver.find_elements(By.TAG_NAME, "h1") if el.is_displayed()]
        assert len(h1s) == 1, f"Expected 1 visible h1 on {route}, got {len(h1s)}"


@register_test(
    test_id="A11Y-005",
    module="Accessibility",
    name="LogPeriodModal implements role='dialog', aria-modal='true', and aria-labelledby",
    priority="High",
    preconditions="Authenticated session with LogPeriodModal open.",
    steps=["Open LogPeriodModal.", "Inspect ARIA dialog attributes and close button aria-label."],
    expected_result="Dialog has aria-modal='true', aria-labelledby='log-period-title', and labelled close button.",
)
def test_a11y_005_log_period_modal_dialog_aria(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    dash.open_log_period_modal_from_sidebar()
    try:
        dlg = dash.find_visible(dash.MODAL_DIALOG)
        assert dlg.get_attribute("aria-labelledby") == "log-period-title"
        assert dash.find_visible(dash.MODAL_CLOSE_BTN).get_attribute("aria-label") == "Close modal"
    finally:
        dash.close_log_period_modal()


@register_test(
    test_id="A11Y-006",
    module="Accessibility",
    name="CycleRing SVG provides role='img' and descriptive aria-label",
    priority="Medium",
    preconditions="Authenticated session on Dashboard.",
    steps=["Open Dashboard.", "Inspect CycleRing SVG ARIA attributes."],
    expected_result="CycleRing SVG exposes accessible name describing current cycle day.",
)
def test_a11y_006_cycle_ring_svg_accessible_label(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    svg = dash.find_visible(dash.CYCLE_RING_SVG)
    label = svg.get_attribute("aria-label") or ""
    assert "Cycle Day" in label


@register_test(
    test_id="A11Y-007",
    module="Accessibility",
    name="Calendar navigation icon buttons expose accessible aria-label attributes",
    priority="Medium",
    preconditions="Authenticated session on /calendar.",
    steps=["Open /calendar.", "Verify Previous month and Next month button aria-labels."],
    expected_result="Icon-only chevron buttons are screen-reader labelled.",
)
def test_a11y_007_calendar_icon_buttons_aria_labels(auth_driver, settings):
    cal = CalendarPage(auth_driver, settings)
    cal.open()
    assert cal.find_visible(cal.PREV_MONTH_BTN).get_attribute("aria-label") == "Previous month"
    assert cal.find_visible(cal.NEXT_MONTH_BTN).get_attribute("aria-label") == "Next month"


@register_test(
    test_id="A11Y-008",
    module="Accessibility",
    name="Symptoms mood slider and all 10 energy dots have explicit aria-label attributes",
    priority="High",
    preconditions="Authenticated session on /symptoms.",
    steps=["Open /symptoms.", "Verify mood slider aria-label and all 10 energy dot aria-labels."],
    expected_result="All mood/energy inputs have meaningful accessible names.",
)
def test_a11y_008_symptoms_slider_and_energy_aria_labels(auth_driver, settings):
    sym = SymptomsPage(auth_driver, settings)
    sym.open()
    assert "Mood rating" in (sym.find_visible(sym.MOOD_SLIDER).get_attribute("aria-label") or "")
    for val in range(1, 11):
        assert sym.is_visible((By.CSS_SELECTOR, f"button[aria-label='Set energy to {val}']"))


@register_test(
    test_id="A11Y-009",
    module="Accessibility",
    name="Profile unit switcher implements ARIA radiogroup, radio, and aria-checked semantics",
    priority="High",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Inspect unit radiogroup and Metric/Imperial radio buttons."],
    expected_result="Radiogroup has aria-label and exactly one radio has aria-checked='true'.",
)
def test_a11y_009_profile_unit_radiogroup_aria(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    group = prof.find_visible(prof.UNIT_RADIOGROUP)
    radios = group.find_elements(By.CSS_SELECTOR, "button[role='radio']")
    assert len(radios) == 2
    assert {r.get_attribute("aria-checked") for r in radios} == {"true", "false"}


@register_test(
    test_id="A11Y-010",
    module="Accessibility",
    name="BioPulse Send button has explicit aria-label='Send message'",
    priority="Medium",
    preconditions="Authenticated session on /biopulse.",
    steps=["Open /biopulse.", "Inspect Send button aria-label."],
    expected_result="Send button provides accessible name 'Send message'.",
)
def test_a11y_010_biopulse_send_button_aria_label(auth_driver, settings):
    bp = BioPulsePage(auth_driver, settings)
    bp.open()
    assert bp.find_visible(bp.SEND_BTN).get_attribute("aria-label") == "Send message"


@register_test(
    test_id="A11Y-011",
    module="Accessibility",
    name="AuthPage supports full keyboard Tab traversal across tabs, inputs, and submit button",
    priority="High",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=["Open AuthPage.", "Focus email input, send Tab twice, verify focus reaches submit control."],
    expected_result="Keyboard focus progresses sequentially across interactive form controls.",
)
def test_a11y_011_auth_keyboard_tab_traversal(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    email_el = page.find_visible(page.EMAIL_INPUT)
    email_el.click()
    email_el.send_keys(Keys.TAB)
    active_after_1 = driver.switch_to.active_element
    assert active_after_1.get_attribute("type") == "password"
    active_after_1.send_keys(Keys.TAB)
    active_after_2 = driver.switch_to.active_element
    assert active_after_2.tag_name.lower() == "button"


@register_test(
    test_id="A11Y-012",
    module="Accessibility",
    name="Focused form inputs exhibit visible focus styling change after keyboard focus",
    priority="Medium",
    preconditions="Unauthenticated browser session on AuthPage.",
    steps=[
        "Open AuthPage and ensure email input is unfocused; capture computed focus-relevant styles (before).",
        "Move keyboard focus onto email input using Tab.",
        "Capture computed styles (after) and assert a real visual indicator change (box-shadow, outline, or border-color shift).",
    ],
    expected_result="Keyboard focus triggers a measurable visual focus indicator change compared to unfocused state.",
)
def test_a11y_012_visible_focus_styling_on_inputs(driver, settings):
    page = LoginPage(driver, settings)
    page.open()
    el = page.find_visible(page.EMAIL_INPUT)
    driver.execute_script("arguments[0].blur(); document.body.focus();", el)

    style_js = """
        const cs = getComputedStyle(arguments[0]);
        return {
            outlineStyle: cs.outlineStyle,
            outlineWidth: cs.outlineWidth,
            outlineColor: cs.outlineColor,
            boxShadow: cs.boxShadow,
            borderColor: cs.borderColor,
        };
    """
    before = driver.execute_script(style_js, el)

    # Move keyboard focus onto the email input via Tab from the preceding tab control
    register_tab = page.find_visible(page.REGISTER_TAB)
    driver.execute_script("arguments[0].focus();", register_tab)
    for _ in range(5):
        if driver.switch_to.active_element == el:
            break
        driver.switch_to.active_element.send_keys(Keys.TAB)
    assert driver.switch_to.active_element == el, "Keyboard Tab navigation did not focus the email input."

    def _has_focus_indicator_change(drv) -> bool:
        after = drv.execute_script(style_js, el)
        shadow_changed = after["boxShadow"] != "none" and after["boxShadow"] != before["boxShadow"]
        outline_changed = (
            after["outlineStyle"] not in ("none", "")
            and after["outlineWidth"] != "0px"
            and (
                after["outlineStyle"] != before["outlineStyle"]
                or after["outlineWidth"] != before["outlineWidth"]
                or after["outlineColor"] != before["outlineColor"]
            )
        )
        border_changed = after["borderColor"] != before["borderColor"]
        return shadow_changed or outline_changed or border_changed

    wait_until(driver, _has_focus_indicator_change, timeout=3)
    assert _has_focus_indicator_change(driver), (
        f"No measurable focus indicator change detected after keyboard focus (before={before})."
    )


@register_test(
    test_id="A11Y-013",
    module="Accessibility",
    name="Learn page uses semantic <article> elements for each of the 4 cycle phases",
    priority="Low",
    preconditions="Authenticated session on /learn.",
    steps=["Open /learn.", "Verify 4 semantic <article> elements each containing an <h2> heading."],
    expected_result="Each cycle phase card is wrapped in semantic <article> with <h2>.",
)
def test_a11y_013_learn_semantic_articles(auth_driver, settings):
    learn = LearnPage(auth_driver, settings)
    learn.open()
    articles = learn.find_all(learn.PHASE_ARTICLES)
    assert len(articles) == 4
    for art in articles:
        assert len(art.find_elements(By.TAG_NAME, "h2")) == 1


@register_test(
    test_id="A11Y-014",
    module="Accessibility",
    name="Mobile header hamburger toggle exposes aria-label='Open menu'",
    priority="Medium",
    preconditions="Authenticated session resized to mobile viewport (390x844).",
    steps=["Resize to 390x844.", "Verify hamburger menu button has aria-label='Open menu'.", "Restore desktop viewport."],
    expected_result="Mobile menu icon button is screen-reader accessible.",
)
def test_a11y_014_mobile_menu_button_aria_label(auth_driver, settings):
    dash = DashboardPage(auth_driver, settings)
    dash.open()
    try:
        dash.set_viewport(*settings.mobile_viewport)
        btn = dash.find_visible(dash.MOBILE_MENU_BTN)
        assert btn.get_attribute("aria-label") == "Open menu"
    finally:
        dash.set_viewport(*settings.desktop_viewport)


@register_test(
    test_id="A11Y-015",
    module="Accessibility",
    name="All visible <form> labels exist alongside AuthPage and Profile inputs",
    priority="Medium",
    preconditions="Authenticated session on /profile.",
    steps=["Open /profile.", "Verify visible <label> count covers Display Name, Cycle Length, Period Length, Diet, Age, Height, Weight."],
    expected_result="At least 7 form labels are rendered cleanly on Profile.",
)
def test_a11y_015_profile_form_labels_present(auth_driver, settings):
    prof = ProfilePage(auth_driver, settings)
    prof.open()
    labels = [el for el in auth_driver.find_elements(By.CSS_SELECTOR, "main form label") if el.is_displayed()]
    assert len(labels) >= 7
