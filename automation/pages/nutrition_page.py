"""Nutrition Page Object aligned with frontend/src/pages/NutritionPage.tsx."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage


class NutritionPage(BasePage):
    PAGE_HEADING = (By.XPATH, "//h1[normalize-space()='Personalised Nutrition']")
    DIET_LINK = (By.XPATH, "//main//a[contains(., 'Diet:')]")
    PHASE_TABS = (By.XPATH, "//main//div[contains(@class,'sm:grid-cols-4')]//button[@type='button']")
    KEY_FOODS_SECTION = (By.XPATH, "//main//section[contains(., 'Key Foods for')]")
    FOOD_CARDS = (
        By.XPATH,
        "//main//section[contains(., 'Key Foods for')]//div[contains(@class,'pb-card-subtle')]",
    )
    ENERGY_MACRO_SECTION = (By.XPATH, "//main//section[contains(., 'Energy & Macro Reference')]")
    GLYCEMIC_SECTION = (By.XPATH, "//main//section[contains(., 'Glycemic Balance Examples')]")
    HEPATIC_SECTION = (By.XPATH, "//main//section[contains(., 'Hepatic & Fibre-Rich Choices')]")
    DISCLAIMER_TEXT = (By.XPATH, "//main//p[contains(., 'Consult a registered dietitian')]")
    ERROR_BANNER = (By.XPATH, "//main//div[contains(@class,'text-[#f59cb2]')]")

    def open(self) -> None:
        self.open_route("/nutrition")
        self.wait_loaded()

    def wait_loaded(self) -> None:
        self.find_visible(self.PAGE_HEADING)
        self.find_visible(self.KEY_FOODS_SECTION)

    def select_phase(self, phase_name: str) -> None:
        loc = (
            By.XPATH,
            f"//main//div[contains(@class,'sm:grid-cols-4')]//button[contains(., '{phase_name}')]",
        )
        self.click(loc)
        self.find_visible((By.XPATH, f"//main//*[contains(., 'Key Foods for {phase_name} Phase')]"))

    def diet_label_text(self) -> str:
        return self.find_visible(self.DIET_LINK).text.strip()

    def food_cards_count(self) -> int:
        return len(self.find_all(self.FOOD_CARDS))
