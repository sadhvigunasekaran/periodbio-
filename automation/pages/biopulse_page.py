"""BioPulse AI Page Object aligned with frontend/src/pages/BioPulsePage.tsx."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage
from utils.waits import wait_until


class BioPulsePage(BasePage):
    PAGE_HEADING = (By.XPATH, "//h1[normalize-space()='BioPulse AI']")
    NEW_CHAT_BTN = (By.XPATH, "//main//button[contains(., 'New Conversation')]")
    SAVED_CHATS_HEADER = (By.XPATH, "//main//*[contains(., 'Saved Chats')]")
    SAVED_CHATS_ASIDE = (By.CSS_SELECTOR, "main aside")
    CHAT_THREAD_SECTION = (By.CSS_SELECTOR, "main section")
    STARTER_PROMPT_BTNS = (
        By.XPATH,
        "//main//h2[normalize-space()='Ask BioPulse Anything']/ancestor::div[2]//button",
    )
    CHAT_INPUT = (By.CSS_SELECTOR, "main form input[type='text']")
    SEND_BTN = (By.CSS_SELECTOR, "main form button[type='submit'][aria-label='Send message']")
    DELETE_CONV_BTNS = (By.CSS_SELECTOR, "main button[aria-label='Delete conversation']")
    MODEL_BADGE = (By.XPATH, "//main//span[contains(., 'gpt-oss') or contains(., 'openai/') or contains(., 'offline')]")
    ERROR_BANNER = (By.XPATH, "//main//div[contains(@class,'text-[#f59cb2]')]")
    DISCLAIMER = (By.XPATH, "//main//p[contains(., 'BioPulse provides general cycle-health information')]")

    def open(self) -> None:
        self.open_route("/biopulse")
        self.wait_loaded()

    def wait_loaded(self) -> None:
        self.find_visible(self.PAGE_HEADING)
        self.find_visible(self.CHAT_INPUT)

    def start_new_chat(self) -> None:
        self.click(self.NEW_CHAT_BTN)

    def send_message(self, text: str, *, wait_for_reply: bool = True) -> None:
        self.fill(self.CHAT_INPUT, text)
        self.click(self.SEND_BTN)
        if wait_for_reply:
            wait_until(
                self.driver,
                lambda d: d.find_element(*self.CHAT_INPUT).is_enabled(),
                timeout=max(self.timeout, 45),
            )

    def saved_conversation_count(self) -> int:
        return len(self.driver.find_elements(*self.DELETE_CONV_BTNS))

    def delete_conversation_by_title_fragment(self, fragment: str) -> bool:
        xpath = (
            f"//main//aside//button[contains(., '{fragment}')]"
            "/following-sibling::button[@aria-label='Delete conversation']"
        )
        btns = self.driver.find_elements(By.XPATH, xpath)
        if not btns:
            return False
        btns[0].click()
        wait_until(
            self.driver,
            lambda d: len(d.find_elements(By.XPATH, xpath)) == 0,
            timeout=self.timeout,
        )
        return True
