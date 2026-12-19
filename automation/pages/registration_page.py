"""Registration Page Object aligned with frontend/src/pages/AuthPage.tsx (Create-Account tab)."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.login_page import LoginPage


class RegistrationPage(LoginPage):
    FULL_NAME_INPUT = (By.CSS_SELECTOR, "form input[type='text']")
    LAST_PERIOD_DATE_INPUT = (By.CSS_SELECTOR, "form input[type='date']")
    CYCLE_LENGTH_INPUT = (By.CSS_SELECTOR, "form input[type='number']")

    def open_register_mode(self) -> None:
        self.open()
        self.switch_to_register()

    def fill_registration_form(
        self,
        *,
        full_name: str,
        email: str,
        password: str,
        last_period_date: str | None = None,
        cycle_length: int | str | None = None,
    ) -> None:
        self.switch_to_register()
        self.fill(self.FULL_NAME_INPUT, full_name)
        self.fill(self.EMAIL_INPUT, email)
        self.fill(self.PASSWORD_INPUT, password)
        if last_period_date is not None:
            self.set_date_input(self.LAST_PERIOD_DATE_INPUT, last_period_date)
        if cycle_length is not None:
            el = self.find_visible(self.CYCLE_LENGTH_INPUT)
            self.set_react_input_value(el, str(cycle_length))

    def name_validation_message(self) -> str:
        el = self.find_visible(self.FULL_NAME_INPUT)
        return str(self.driver.execute_script("return arguments[0].validationMessage || '';", el))

    def cycle_length_validation_message(self) -> str:
        el = self.find_visible(self.CYCLE_LENGTH_INPUT)
        return str(self.driver.execute_script("return arguments[0].validationMessage || '';", el))

    def last_period_max_attribute(self) -> str:
        return self.find_visible(self.LAST_PERIOD_DATE_INPUT).get_attribute("max") or ""
