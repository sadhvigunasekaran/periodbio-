"""Symptoms Page Object aligned with frontend/src/pages/SymptomsPage.tsx."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage
from utils.waits import wait_until


class SymptomsPage(BasePage):
    PAGE_HEADING = (By.XPATH, "//h1[normalize-space()='Symptom & Mood Journal']")
    LOG_DATE_INPUT = (By.CSS_SELECTOR, "main form input[type='date']")
    SYMPTOM_CHIPS = (By.XPATH, "//main//form//div[contains(@class,'grid-cols-2')]//button[@type='button']")
    MOOD_SLIDER = (By.CSS_SELECTOR, "input[type='range'][aria-label='Mood rating from 1 to 10']")
    NOTES_TEXTAREA = (By.CSS_SELECTOR, "main form textarea")
    SAVE_BTN = (By.CSS_SELECTOR, "main form button[type='submit']")
    GET_ADVICE_BTN = (By.XPATH, "//main//form//button[contains(., 'BioPulse Advice') or contains(., 'Asking BioPulse')]")
    SAVED_BANNER = (By.XPATH, "//main//div[contains(., 'Saved journal entry')]")
    ERROR_BANNER = (By.XPATH, "//main//div[contains(@class,'text-[#f59cb2]')]")
    JOURNAL_HISTORY_HEADING = (By.XPATH, "//h3[normalize-space()='Journal History']")
    TREND_HEADING = (By.XPATH, "//h3[normalize-space()='Recent Check-ins']")
    FREQUENCY_HEADING = (By.XPATH, "//h3[normalize-space()='Symptom Frequency by Phase']")
    FREQUENCY_SECTION = (By.XPATH, "//h3[normalize-space()='Symptom Frequency by Phase']/ancestor::section[1]")
    TREND_SECTION = (By.XPATH, "//h3[normalize-space()='Recent Check-ins']/ancestor::section[1]")
    HISTORY_CARDS = (
        By.XPATH,
        "//h3[normalize-space()='Journal History']/ancestor::section[1]//div[contains(@class,'pb-card-subtle')]",
    )
    ADVICE_PANEL = (By.XPATH, "//main//form//*[contains(., 'BioPulse Symptom Context')]")

    def open(self) -> None:
        self.open_route("/symptoms")
        self.wait_loaded()

    def wait_loaded(self) -> None:
        self.find_visible(self.PAGE_HEADING)
        self.find_visible(self.LOG_DATE_INPUT)

    def set_log_date(self, iso_date: str) -> None:
        self.set_date_input(self.LOG_DATE_INPUT, iso_date)

    def symptom_chip_locator(self, symptom_name: str):
        return (
            By.XPATH,
            f"//main//form//button[@type='button' and .//span[normalize-space()='{symptom_name}']]",
        )

    def toggle_symptom(self, symptom_name: str) -> None:
        self.click(self.symptom_chip_locator(symptom_name))

    def is_symptom_selected(self, symptom_name: str) -> bool:
        el = self.find_visible(self.symptom_chip_locator(symptom_name))
        cls = el.get_attribute("class") or ""
        return "border-[var(--pb-rose)]" in cls or "pb-rose-soft" in cls

    def set_mood(self, value: int) -> None:
        el = self.find_visible(self.MOOD_SLIDER)
        self.set_react_input_value(el, str(value))

    def set_energy(self, value: int) -> None:
        self.click((By.CSS_SELECTOR, f"button[aria-label='Set energy to {value}']"))

    def set_notes(self, text: str) -> None:
        el = self.find_visible(self.NOTES_TEXTAREA)
        self.set_react_input_value(el, text)

    def save_entry(self, *, expect_banner: bool = True) -> None:
        self.click(self.SAVE_BTN)
        if expect_banner:
            self.find_visible(self.SAVED_BANNER)

    def request_biopulse_advice(self) -> None:
        self.click(self.GET_ADVICE_BTN)

    def delete_entry_by_date(self, iso_date: str) -> bool:
        loc = (By.CSS_SELECTOR, f"button[aria-label='Delete entry for {iso_date}']")
        btns = self.driver.find_elements(*loc)
        if not btns:
            return False
        btns[0].click()
        wait_until(self.driver, lambda d: len(d.find_elements(*loc)) == 0, timeout=self.timeout)
        return True

    def has_history_entry_for_date(self, iso_date: str) -> bool:
        return len(self.driver.find_elements(By.CSS_SELECTOR, f"button[aria-label='Delete entry for {iso_date}']")) > 0
