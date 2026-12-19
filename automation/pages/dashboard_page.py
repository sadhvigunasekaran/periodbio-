"""Dashboard Page Object aligned with frontend/src/pages/DashboardPage.tsx."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage
from utils.waits import wait_until


class DashboardPage(BasePage):
    PAGE_HEADING = (By.XPATH, "//h1[normalize-space()='Your Cycle Overview']")
    LOG_PERIOD_BTN = (By.XPATH, "//main//button[contains(., 'Log Period')]")
    RETRY_BTN = (By.XPATH, "//main//button[contains(., 'Retry')]")
    ERROR_TEXT = (By.XPATH, "//main//p[contains(@class,'text-[#f59cb2]')]")
    HERO_BANNER = (By.CSS_SELECTOR, "main section[class*='pb-phase-']")
    HERO_PHASE_HEADING = (By.CSS_SELECTOR, "main section[class*='pb-phase-'] h2")
    CYCLE_RING_SVG = (By.CSS_SELECTOR, "svg[role='img'][aria-label*='Cycle Day']")
    HORMONE_CHART_HEADING = (By.XPATH, "//h3[normalize-space()='Hormonal Pattern Reference']")
    RECHARTS_WRAPPER = (By.CSS_SELECTOR, "main .recharts-responsive-container")
    CALENDAR_LINK = (By.XPATH, "//main//a[contains(., 'Calendar')]")
    BIOPULSE_CHAT_LINK = (By.XPATH, "//main//a[contains(., 'Open Chat')]")
    NUTRITION_LINK = (By.XPATH, "//main//a[contains(., 'Full Nutrition Guide')]")
    GENERATE_INSIGHT_BTN = (
        By.XPATH,
        "//main//button[contains(., 'Insight') or contains(., 'Generating')]",
    )
    METABOLIC_SECTION = (By.XPATH, "//main//section[contains(., 'Metabolic Speedometer')]")
    MICRONUTRIENT_SECTION = (By.XPATH, "//main//section[contains(., 'Micronutrient Focus')]")
    INSULIN_SECTION = (By.XPATH, "//main//section[contains(., 'Insulin Sensitivity Context')]")
    HEPATIC_SECTION = (By.XPATH, "//main//section[contains(., 'Hepatic Oestrogen Clearance')]")
    EAT_TODAY_SECTION = (By.XPATH, "//main//section[contains(., 'Eat Today')]")
    EAT_TODAY_CARDS = (
        By.XPATH,
        "//main//section[contains(., 'Eat Today')]//div[contains(@class,'pb-card-subtle')]",
    )
    EDUCATIONAL_BADGE = (By.XPATH, "//main//*[normalize-space()='Educational Estimate']")
    DISCLAIMER_PARAGRAPH = (By.CSS_SELECTOR, "main > div > p")

    def open(self) -> None:
        self.open_route("/")
        self.wait_loaded()

    def wait_loaded(self) -> None:
        wait_until(
            self.driver,
            lambda d: len(d.find_elements(*self.PAGE_HEADING)) > 0
            or len(d.find_elements(*self.RETRY_BTN)) > 0,
            timeout=self.timeout,
        )

    def hero_phase_text(self) -> str:
        return self.find_visible(self.HERO_PHASE_HEADING).text.strip()

    def eat_today_count(self) -> int:
        return len(self.find_all(self.EAT_TODAY_CARDS))

    def base_bmr_value(self) -> str:
        el = self.find_visible(
            (By.XPATH, "(//main//section[contains(., 'Metabolic Speedometer')]//div[contains(@class,'text-xl')])[1]")
        )
        return el.text.strip()

    def trigger_daily_insight(self) -> None:
        self.click(self.GENERATE_INSIGHT_BTN)
