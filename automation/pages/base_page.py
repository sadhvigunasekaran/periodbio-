"""Base Page Object implementing BASE_URL navigation, explicit waits, and shared shell controls."""

from __future__ import annotations

from typing import Any

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement

from config.settings import AutomationSettings
from utils.driver_factory import set_viewport
from utils.waits import (
    Locator,
    is_visible_quickly,
    wait_all_present,
    wait_clickable,
    wait_for_document_ready,
    wait_for_react_mount,
    wait_invisible,
    wait_present,
    wait_until,
    wait_visible,
)


class BasePage:
    """Shared behavior across every PeriodBio Page Object."""

    # Global AppLayout shell locators (verified against frontend/src/components/AppLayout.tsx)
    DESKTOP_SIDEBAR = (By.CSS_SELECTOR, "aside")
    SIDEBAR_LOG_PERIOD_BTN = (By.XPATH, "//aside//button[contains(., 'Log Period')]")
    SIDEBAR_SIGN_OUT_BTN = (By.XPATH, "//aside//button[contains(., 'Sign out')]")
    MOBILE_HEADER = (By.CSS_SELECTOR, "header")
    MOBILE_MENU_BTN = (By.CSS_SELECTOR, "button[aria-label='Open menu']")
    MOBILE_LOG_BTN = (By.XPATH, "//header//button[contains(., 'Log')]")
    MOBILE_BOTTOM_NAV = (By.CSS_SELECTOR, "nav.fixed.bottom-0")
    MAIN_REGION = (By.CSS_SELECTOR, "main")
    FOOTER_REGION = (By.CSS_SELECTOR, "footer")

    # LogPeriodModal locators (verified against frontend/src/components/LogPeriodModal.tsx)
    MODAL_DIALOG = (By.CSS_SELECTOR, "div[role='dialog'][aria-modal='true']")
    MODAL_TITLE = (By.ID, "log-period-title")
    MODAL_CLOSE_BTN = (By.CSS_SELECTOR, "button[aria-label='Close modal']")
    MODAL_CANCEL_BTN = (By.XPATH, "//div[@role='dialog']//button[normalize-space()='Cancel']")
    MODAL_SUBMIT_BTN = (By.CSS_SELECTOR, "div[role='dialog'] button[type='submit']")
    MODAL_START_DATE = (By.XPATH, "(//div[@role='dialog']//input[@type='date'])[1]")
    MODAL_END_DATE = (By.XPATH, "(//div[@role='dialog']//input[@type='date'])[2]")
    MODAL_NOTES = (By.CSS_SELECTOR, "div[role='dialog'] textarea")
    MODAL_UPDATE_CYCLE_CHECKBOX = (By.CSS_SELECTOR, "div[role='dialog'] input[type='checkbox']")
    MODAL_CYCLE_LENGTH_INPUT = (By.CSS_SELECTOR, "div[role='dialog'] input[type='number']")
    MODAL_ERROR_BANNER = (
        By.XPATH,
        "//div[@role='dialog']//div[contains(@class,'text-[#f59cb2]')]",
    )

    def __init__(self, driver: WebDriver, settings: AutomationSettings) -> None:
        self.driver = driver
        self.settings = settings
        self.timeout = settings.explicit_wait_seconds

    def open_route(self, route: str = "/") -> None:
        """Navigate strictly using configured live BASE_URL."""
        target = self.settings.route_url(route)
        self.driver.get(target)
        wait_for_document_ready(self.driver, timeout=self.timeout)
        wait_for_react_mount(self.driver, timeout=self.timeout)

    def find_visible(self, locator: Locator, timeout: int | None = None) -> WebElement:
        return wait_visible(self.driver, locator, timeout=timeout or self.timeout)

    def find_present(self, locator: Locator, timeout: int | None = None) -> WebElement:
        return wait_present(self.driver, locator, timeout=timeout or self.timeout)

    def find_all(self, locator: Locator, timeout: int | None = None) -> list[WebElement]:
        return wait_all_present(self.driver, locator, timeout=timeout or self.timeout)

    def click(self, locator: Locator, timeout: int | None = None) -> WebElement:
        el = wait_clickable(self.driver, locator, timeout=timeout or self.timeout)
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
        el.click()
        return el

    def fill(self, locator: Locator, value: str, *, clear_first: bool = True) -> WebElement:
        el = self.find_visible(locator)
        if clear_first:
            el.send_keys(Keys.CONTROL + "a")
            el.send_keys(Keys.BACKSPACE)
            if el.get_attribute("value"):
                self.set_react_input_value(el, "")
        if value:
            el.send_keys(value)
        return el

    def set_react_input_value(self, element: WebElement, value: str) -> None:
        """Reliably set controlled React input/date/range values using native value setter."""
        self.driver.execute_script(
            """
            const el = arguments[0];
            const val = arguments[1];
            const proto = el.tagName === 'TEXTAREA'
              ? window.HTMLTextAreaElement.prototype
              : window.HTMLInputElement.prototype;
            const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
            setter.call(el, val);
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
            """,
            element,
            value,
        )

    def set_date_input(self, locator: Locator, iso_date: str) -> WebElement:
        el = self.find_visible(locator)
        self.set_react_input_value(el, iso_date)
        return el

    def is_visible(self, locator: Locator, timeout: int = 3) -> bool:
        return is_visible_quickly(self.driver, locator, timeout=timeout)

    def wait_hidden(self, locator: Locator, timeout: int | None = None) -> bool:
        return wait_invisible(self.driver, locator, timeout=timeout or self.timeout)

    def body_text(self) -> str:
        return str(self.driver.execute_script("return document.body.innerText || '';") or "")

    def current_url(self) -> str:
        return self.driver.current_url

    def page_title(self) -> str:
        return self.driver.title

    def set_viewport(self, width: int, height: int) -> None:
        set_viewport(self.driver, width, height)

    def has_horizontal_overflow(self, tolerance_px: int = 2) -> bool:
        return bool(
            self.driver.execute_script(
                "return (document.documentElement.scrollWidth - document.documentElement.clientWidth) > arguments[0];",
                tolerance_px,
            )
        )

    def navigation_timing(self) -> dict[str, Any]:
        """Collect Navigation Timing Level 2 metrics from the live browser."""
        return dict(
            self.driver.execute_script(
                """
                const nav = performance.getEntriesByType('navigation')[0];
                if (!nav) return {};
                return {
                  dom_content_loaded_ms: Math.round(nav.domContentLoadedEventEnd),
                  load_event_ms: Math.round(nav.loadEventEnd),
                  response_end_ms: Math.round(nav.responseEnd),
                  transfer_size: nav.transferSize || 0,
                  resource_count: performance.getEntriesByType('resource').length
                };
                """
            )
            or {}
        )

    def navigate_sidebar(self, label: str) -> None:
        """Click one of the 7 desktop sidebar links (Today, Calendar, Symptoms, Nutrition, BioPulse AI, Learn, Profile)."""
        loc = (By.XPATH, f"//aside//nav//a[normalize-space()='{label}']")
        self.click(loc)

    def open_log_period_modal_from_sidebar(self) -> None:
        self.click(self.SIDEBAR_LOG_PERIOD_BTN)
        self.find_visible(self.MODAL_DIALOG)

    def close_log_period_modal(self) -> None:
        if self.is_visible(self.MODAL_DIALOG, timeout=2):
            self.click(self.MODAL_CLOSE_BTN)
            self.wait_hidden(self.MODAL_DIALOG)

    def select_modal_flow(self, flow_label: str) -> None:
        loc = (
            By.XPATH,
            f"//div[@role='dialog']//button[normalize-space()='{flow_label.capitalize()}']",
        )
        self.click(loc)

    def submit_period_modal(
        self,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        flow: str = "moderate",
        notes: str | None = None,
        cycle_length_override: int | None = None,
        expect_close: bool = True,
    ) -> None:
        self.find_visible(self.MODAL_DIALOG)
        if start_date is not None:
            el = self.find_visible(self.MODAL_START_DATE)
            if el.is_enabled():
                self.set_react_input_value(el, start_date)
        if end_date is not None:
            self.set_date_input(self.MODAL_END_DATE, end_date)
        self.select_modal_flow(flow)
        if cycle_length_override is not None and self.is_visible(
            self.MODAL_UPDATE_CYCLE_CHECKBOX, timeout=2
        ):
            cb = self.find_visible(self.MODAL_UPDATE_CYCLE_CHECKBOX)
            if not cb.is_selected():
                cb.click()
            num_el = self.find_visible(self.MODAL_CYCLE_LENGTH_INPUT)
            self.set_react_input_value(num_el, str(cycle_length_override))
        if notes is not None:
            notes_el = self.find_visible(self.MODAL_NOTES)
            self.set_react_input_value(notes_el, notes)
        self.click(self.MODAL_SUBMIT_BTN)
        if expect_close:
            self.wait_hidden(self.MODAL_DIALOG)

    def sign_out(self) -> None:
        """Sign out via desktop sidebar or mobile drawer and wait for AuthPage."""
        if self.is_visible(self.SIDEBAR_SIGN_OUT_BTN, timeout=2):
            self.click(self.SIDEBAR_SIGN_OUT_BTN)
        else:
            self.click(self.MOBILE_MENU_BTN)
            self.click((By.XPATH, "//button[contains(., 'Sign out')]"))
        wait_until(
            self.driver,
            lambda d: len(d.find_elements(By.CSS_SELECTOR, "div[role='tablist'][aria-label='Authentication mode']")) > 0,
            timeout=self.timeout,
        )

    def is_authenticated_shell_visible(self, timeout: int = 5) -> bool:
        return self.is_visible(self.MAIN_REGION, timeout=timeout) and (
            self.is_visible(self.DESKTOP_SIDEBAR, timeout=1)
            or self.is_visible(self.MOBILE_HEADER, timeout=1)
        )
