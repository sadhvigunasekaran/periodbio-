"""Login Page Object aligned with frontend/src/pages/AuthPage.tsx (Sign-In tab)."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage
from utils.waits import wait_until


class LoginPage(BasePage):
    TABLIST = (By.CSS_SELECTOR, "div[role='tablist'][aria-label='Authentication mode']")
    SIGN_IN_TAB = (By.XPATH, "//button[@role='tab' and normalize-space()='Sign in']")
    REGISTER_TAB = (By.XPATH, "//button[@role='tab' and normalize-space()='Create account']")
    HEADING = (By.CSS_SELECTOR, "section h2.font-editorial")
    AUTH_MODE_SUBTITLE = (
        By.XPATH,
        "//p[contains(., 'Authenticated via Supabase Auth') or contains(., 'Connected to local PeriodBio')]",
    )
    EMAIL_INPUT = (By.CSS_SELECTOR, "form input[type='email']")
    PASSWORD_INPUT = (By.CSS_SELECTOR, "form input[type='password']")
    SUBMIT_BTN = (By.CSS_SELECTOR, "form button[type='submit']")
    ERROR_BANNER = (By.XPATH, "//form/preceding-sibling::div[contains(@class,'text-[#f59cb2]')]")
    INFO_BANNER = (By.XPATH, "//form/preceding-sibling::div[contains(@class,'text-[#9ce092]')]")
    SESSION_NOTICE = (By.CSS_SELECTOR, "div[role='status']")
    BRAND_SHOWCASE_HEADING = (By.XPATH, "//h1[contains(., 'Understand your rhythm')]")
    ADAPTIVE_ENGINE_CARD = (By.XPATH, "//*[contains(., 'Adaptive Cycle Engine')]")
    PRIVATE_ISOLATED_CARD = (By.XPATH, "//*[contains(., 'Private & Isolated')]")

    def open(self) -> None:
        self.open_route("/")

    def is_loaded(self, timeout: int = 10) -> bool:
        return self.is_visible(self.TABLIST, timeout=timeout)

    def ensure_login_tab(self) -> None:
        tab = self.find_visible(self.SIGN_IN_TAB)
        if tab.get_attribute("aria-selected") != "true":
            tab.click()
            wait_until(
                self.driver,
                lambda d: d.find_element(*self.SIGN_IN_TAB).get_attribute("aria-selected") == "true",
                timeout=self.timeout,
            )

    def switch_to_register(self) -> None:
        self.click(self.REGISTER_TAB)
        wait_until(
            self.driver,
            lambda d: d.find_element(*self.REGISTER_TAB).get_attribute("aria-selected") == "true",
            timeout=self.timeout,
        )

    def enter_email(self, email: str) -> None:
        self.fill(self.EMAIL_INPUT, email)

    def enter_password(self, password: str) -> None:
        self.fill(self.PASSWORD_INPUT, password)

    def submit(self) -> None:
        self.click(self.SUBMIT_BTN)

    def login(self, email: str, password: str, *, expect_success: bool = True) -> None:
        self.ensure_login_tab()
        self.enter_email(email)
        self.enter_password(password)
        self.submit()
        if expect_success:
            wait_until(
                self.driver,
                lambda d: len(d.find_elements(*self.TABLIST)) == 0
                and len(d.find_elements(By.CSS_SELECTOR, "main")) > 0,
                timeout=self.timeout,
            )

    def get_error_text(self, timeout: int = 8) -> str:
        return self.find_visible(self.ERROR_BANNER, timeout=timeout).text.strip()

    def get_session_notice(self, timeout: int = 8) -> str:
        return self.find_visible(self.SESSION_NOTICE, timeout=timeout).text.strip()

    def email_validation_message(self) -> str:
        el = self.find_visible(self.EMAIL_INPUT)
        return str(self.driver.execute_script("return arguments[0].validationMessage || '';", el))

    def password_validation_message(self) -> str:
        el = self.find_visible(self.PASSWORD_INPUT)
        return str(self.driver.execute_script("return arguments[0].validationMessage || '';", el))
