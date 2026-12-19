"""Profile Page Object aligned with frontend/src/pages/ProfilePage.tsx."""

from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select

from pages.base_page import BasePage


class ProfilePage(BasePage):
    PAGE_HEADING = (By.XPATH, "//h1[normalize-space()='Profile & Preferences']")
    DISPLAY_NAME_INPUT = (By.CSS_SELECTOR, "main form input[type='text']")
    CYCLE_LENGTH_INPUT = (
        By.XPATH,
        "//label[contains(., 'Default Cycle Length')]/following-sibling::input",
    )
    PERIOD_LENGTH_INPUT = (
        By.XPATH,
        "//label[contains(., 'Default Period Length')]/following-sibling::input",
    )
    DIET_SELECT = (By.CSS_SELECTOR, "main form select")
    UNIT_RADIOGROUP = (By.CSS_SELECTOR, "div[role='radiogroup'][aria-label='Measurement unit system']")
    METRIC_RADIO = (By.XPATH, "//button[@role='radio' and contains(., 'Metric')]")
    IMPERIAL_RADIO = (By.XPATH, "//button[@role='radio' and contains(., 'Imperial')]")
    AGE_INPUT = (By.XPATH, "//label[contains(., 'Age (years)')]/following-sibling::input")
    HEIGHT_INPUT = (By.XPATH, "//label[contains(., 'Height')]/following-sibling::input")
    WEIGHT_INPUT = (By.XPATH, "//label[contains(., 'Weight')]/following-sibling::input")
    HEIGHT_LABEL = (By.XPATH, "//label[contains(., 'Height')]")
    WEIGHT_LABEL = (By.XPATH, "//label[contains(., 'Weight')]")
    METRIC_PREVIEW = (By.XPATH, "//p[contains(., 'Converted to canonical metric')]")
    DISCLAIMERS_CHECKBOX = (By.CSS_SELECTOR, "main form input[type='checkbox']")
    COMING_SOON_CARD = (By.CSS_SELECTOR, "div[aria-disabled='true']")
    SAVE_BTN = (By.CSS_SELECTOR, "main form button[type='submit']")
    STATUS_BANNER = (By.XPATH, "//main//div[contains(., 'Profile and wellness preferences saved')]")
    ERROR_BANNER = (By.XPATH, "//main//div[contains(@class,'text-[#f59cb2]')]")

    def open(self) -> None:
        self.open_route("/profile")
        self.wait_loaded()

    def wait_loaded(self) -> None:
        self.find_visible(self.PAGE_HEADING)
        self.find_visible(self.DISPLAY_NAME_INPUT)

    def get_snapshot(self) -> dict[str, object]:
        """Capture current profile values so mutating tests can restore cleanly on teardown."""
        return {
            "full_name": self.find_visible(self.DISPLAY_NAME_INPUT).get_attribute("value") or "",
            "cycle_length": self.find_visible(self.CYCLE_LENGTH_INPUT).get_attribute("value") or "28",
            "period_length": self.find_visible(self.PERIOD_LENGTH_INPUT).get_attribute("value") or "5",
            "diet": Select(self.find_visible(self.DIET_SELECT)).first_selected_option.get_attribute("value"),
            "unit_system": (
                "imperial"
                if self.find_visible(self.IMPERIAL_RADIO).get_attribute("aria-checked") == "true"
                else "metric"
            ),
            "age": self.find_visible(self.AGE_INPUT).get_attribute("value") or "",
            "height": self.find_visible(self.HEIGHT_INPUT).get_attribute("value") or "",
            "weight": self.find_visible(self.WEIGHT_INPUT).get_attribute("value") or "",
            "show_disclaimers": self.find_visible(self.DISCLAIMERS_CHECKBOX).is_selected(),
        }

    def select_unit_system(self, unit: str) -> None:
        loc = self.IMPERIAL_RADIO if unit == "imperial" else self.METRIC_RADIO
        self.click(loc)

    def select_diet(self, value: str) -> None:
        Select(self.find_visible(self.DIET_SELECT)).select_by_value(value)

    def set_field(self, locator, value: str) -> None:
        el = self.find_visible(locator)
        self.set_react_input_value(el, value)

    def set_disclaimers_checked(self, checked: bool) -> None:
        cb = self.find_visible(self.DISCLAIMERS_CHECKBOX)
        if cb.is_selected() != checked:
            cb.click()

    def save(self, *, expect_success: bool = True) -> None:
        self.click(self.SAVE_BTN)
        if expect_success:
            self.find_visible(self.STATUS_BANNER)

    def restore_snapshot(self, snapshot: dict[str, object]) -> None:
        self.select_unit_system(str(snapshot["unit_system"]))
        self.set_field(self.DISPLAY_NAME_INPUT, str(snapshot["full_name"]))
        self.set_field(self.CYCLE_LENGTH_INPUT, str(snapshot["cycle_length"]))
        self.set_field(self.PERIOD_LENGTH_INPUT, str(snapshot["period_length"]))
        self.select_diet(str(snapshot["diet"]))
        self.set_field(self.AGE_INPUT, str(snapshot["age"]))
        self.set_field(self.HEIGHT_INPUT, str(snapshot["height"]))
        self.set_field(self.WEIGHT_INPUT, str(snapshot["weight"]))
        self.set_disclaimers_checked(bool(snapshot["show_disclaimers"]))
        self.save(expect_success=True)
