"""Learn Page Object aligned with frontend/src/pages/LearnPage.tsx."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage


class LearnPage(BasePage):
    PAGE_HEADING = (By.XPATH, "//h1[normalize-space()='The Biology Behind Your Cycle']")
    PHASE_ARTICLES = (By.CSS_SELECTOR, "main article")
    EPISTEMIC_SECTION = (By.XPATH, "//main//section[contains(., 'Understanding Estimates vs. Clinical Measurements')]")
    SEEK_CARE_HEADING = (By.XPATH, "//main//h3[contains(., 'When to Seek Care')]")
    ERROR_BANNER = (By.XPATH, "//main//div[contains(@class,'text-[#f59cb2]')]")

    def open(self) -> None:
        self.open_route("/learn")
        self.wait_loaded()

    def wait_loaded(self) -> None:
        self.find_visible(self.PAGE_HEADING)
        self.find_visible(self.EPISTEMIC_SECTION)

    def phase_article_count(self) -> int:
        return len(self.find_all(self.PHASE_ARTICLES))
