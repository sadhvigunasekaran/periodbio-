"""Calendar Page Object aligned with frontend/src/pages/CalendarPage.tsx."""

from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from pages.base_page import BasePage
from utils.waits import wait_until


class CalendarPage(BasePage):
    PAGE_HEADING = (By.XPATH, "//h1[normalize-space()='Cycle Calendar']")
    LOG_PERIOD_BTN = (By.XPATH, "//main//button[contains(., 'Log Period')]")
    PREV_MONTH_BTN = (By.CSS_SELECTOR, "button[aria-label='Previous month']")
    NEXT_MONTH_BTN = (By.CSS_SELECTOR, "button[aria-label='Next month']")
    TODAY_BTN = (By.XPATH, "//main//button[normalize-space()='Today']")
    MONTH_LABEL = (By.CSS_SELECTOR, "main section h2.font-editorial")
    DAY_CELLS = (By.XPATH, "//main//section[1]//button[contains(@title,'Click to log') or contains(@title,'Estimated Day')]")
    CLICKABLE_DAY_CELLS = (By.XPATH, "//main//section[1]//button[contains(@title,'Click to log') and not(@disabled)]")
    DISABLED_FUTURE_DAY_CELLS = (By.XPATH, "//main//section[1]//button[@disabled]")
    LOGGED_PERIOD_ITEMS = (
        By.XPATH,
        "//h3[normalize-space()='Logged Periods']/ancestor::section[1]//div[contains(@class,'pb-card-subtle') and .//button[@aria-label='Delete period entry']]",
    )
    EDIT_PERIOD_BTNS = (By.CSS_SELECTOR, "button[aria-label='Edit period entry']")
    DELETE_PERIOD_BTNS = (By.CSS_SELECTOR, "button[aria-label='Delete period entry']")
    CYCLE_HISTORY_HEADING = (By.XPATH, "//h3[normalize-space()='Cycle Length History']")
    CYCLE_HISTORY_CHART = (
        By.XPATH,
        "//h3[normalize-space()='Cycle Length History']/ancestor::section[1]//div[contains(@class,'recharts-responsive-container')]",
    )
    LOGGED_PERIODS_HEADING = (By.XPATH, "//h3[normalize-space()='Logged Periods']")
    ERROR_BANNER = (By.XPATH, "//main//div[contains(@class,'text-[#f59cb2]')]")

    def open(self) -> None:
        self.open_route("/calendar")
        self.wait_loaded()

    def wait_loaded(self) -> None:
        self.find_visible(self.PAGE_HEADING)
        wait_until(
            self.driver,
            lambda d: len(d.find_elements(*self.DAY_CELLS)) >= 28
            or len(d.find_elements(*self.ERROR_BANNER)) > 0,
            timeout=self.timeout,
        )

    def current_month_label(self) -> str:
        return self.find_visible(self.MONTH_LABEL).text.strip()

    def _first_day_cell(self):
        cells = self.driver.find_elements(*self.DAY_CELLS)
        return cells[0] if cells else None

    def _wait_month_grid_refreshed(self, old_first) -> None:
        if old_first is not None:
            wait_until(
                self.driver,
                lambda d: (
                    EC.staleness_of(old_first)(d)
                    and len(d.find_elements(*self.DAY_CELLS)) >= 28
                )
                or len(d.find_elements(*self.ERROR_BANNER)) > 0,
                timeout=self.timeout,
            )
        else:
            wait_until(
                self.driver,
                lambda d: len(d.find_elements(*self.DAY_CELLS)) >= 28
                or len(d.find_elements(*self.ERROR_BANNER)) > 0,
                timeout=self.timeout,
            )

    def go_previous_month(self) -> str:
        before = self.current_month_label()
        old_first = self._first_day_cell()
        self.click(self.PREV_MONTH_BTN)
        wait_until(self.driver, lambda d: self.current_month_label() != before, timeout=self.timeout)
        self._wait_month_grid_refreshed(old_first)
        return self.current_month_label()

    def go_next_month(self) -> str:
        before = self.current_month_label()
        old_first = self._first_day_cell()
        self.click(self.NEXT_MONTH_BTN)
        wait_until(self.driver, lambda d: self.current_month_label() != before, timeout=self.timeout)
        self._wait_month_grid_refreshed(old_first)
        return self.current_month_label()

    def click_today(self) -> str:
        before = self.current_month_label()
        old_first = self._first_day_cell()
        self.click(self.TODAY_BTN)
        if self.current_month_label() != before:
            self._wait_month_grid_refreshed(old_first)
        return self.current_month_label()

    def open_log_period_modal(self) -> None:
        self.click(self.LOG_PERIOD_BTN)
        self.find_visible(self.MODAL_DIALOG)

    def logged_period_count(self) -> int:
        return len(self.driver.find_elements(*self.LOGGED_PERIOD_ITEMS))

    def find_period_card_by_text(self, marker: str):
        xpath = (
            "//h3[normalize-space()='Logged Periods']/ancestor::section[1]"
            f"//div[contains(@class,'pb-card-subtle') and contains(., '{marker}')]"
        )
        items = self.driver.find_elements(By.XPATH, xpath)
        return items[0] if items else None

    def edit_period_by_text(self, marker: str) -> None:
        card = self.find_period_card_by_text(marker)
        if card is None:
            raise AssertionError(f"Period entry containing {marker!r} not found.")
        btn = card.find_element(By.CSS_SELECTOR, "button[aria-label='Edit period entry']")
        btn.click()
        self.find_visible(self.MODAL_DIALOG)

    def delete_period_by_text(self, marker: str) -> bool:
        card = self.find_period_card_by_text(marker)
        if card is None:
            return False
        btn = card.find_element(By.CSS_SELECTOR, "button[aria-label='Delete period entry']")
        btn.click()
        wait_until(self.driver, lambda d: self.find_period_card_by_text(marker) is None, timeout=self.timeout)
        return True
