"""Explicit wait utilities (zero implicit sleeps, zero brittle timing guesses)."""

from __future__ import annotations

from typing import Callable, TypeVar

from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

T = TypeVar("T")

Locator = tuple[str, str]


def wait_for_document_ready(driver: WebDriver, timeout: int = 15) -> bool:
    """Wait until document.readyState reaches 'complete'."""
    return bool(
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
    )


def wait_for_react_mount(driver: WebDriver, timeout: int = 15) -> bool:
    """Wait until #root exists and has rendered visible React children."""
    return bool(
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script(
                "const r = document.getElementById('root');"
                "return Boolean(r && r.childElementCount > 0 && r.innerText.trim().length > 0);"
            )
        )
    )


def wait_visible(driver: WebDriver, locator: Locator, timeout: int = 15) -> WebElement:
    """Wait for an element to be present and visible."""
    return WebDriverWait(
        driver,
        timeout,
        ignored_exceptions=(StaleElementReferenceException,),
    ).until(EC.visibility_of_element_located(locator))


def wait_present(driver: WebDriver, locator: Locator, timeout: int = 15) -> WebElement:
    """Wait for an element to exist in the DOM."""
    return WebDriverWait(
        driver,
        timeout,
        ignored_exceptions=(StaleElementReferenceException,),
    ).until(EC.presence_of_element_located(locator))


def wait_all_present(driver: WebDriver, locator: Locator, timeout: int = 15) -> list[WebElement]:
    """Wait for at least one matching element to be present in the DOM."""
    return WebDriverWait(driver, timeout).until(EC.presence_of_all_elements_located(locator))


def wait_clickable(driver: WebDriver, locator: Locator, timeout: int = 15) -> WebElement:
    """Wait for an element to be visible and clickable."""
    return WebDriverWait(
        driver,
        timeout,
        ignored_exceptions=(StaleElementReferenceException, ElementClickInterceptedException),
    ).until(EC.element_to_be_clickable(locator))


def wait_invisible(driver: WebDriver, locator: Locator, timeout: int = 15) -> bool:
    """Wait until an element is hidden or detached from DOM."""
    return bool(WebDriverWait(driver, timeout).until(EC.invisibility_of_element_located(locator)))


def wait_url_contains(driver: WebDriver, fragment: str, timeout: int = 15) -> bool:
    """Wait until current URL contains the expected fragment."""
    return bool(WebDriverWait(driver, timeout).until(EC.url_contains(fragment)))


def wait_text_present(driver: WebDriver, locator: Locator, text: str, timeout: int = 15) -> bool:
    """Wait until an element's visible text contains the given substring."""
    return bool(
        WebDriverWait(
            driver,
            timeout,
            ignored_exceptions=(StaleElementReferenceException, NoSuchElementException),
        ).until(EC.text_to_be_present_in_element(locator, text))
    )


def wait_until(driver: WebDriver, predicate: Callable[[WebDriver], T], timeout: int = 15) -> T:
    """Generic explicit wait wrapper."""
    return WebDriverWait(
        driver,
        timeout,
        ignored_exceptions=(StaleElementReferenceException, NoSuchElementException),
    ).until(predicate)


def is_visible_quickly(driver: WebDriver, locator: Locator, timeout: int = 3) -> bool:
    """Non-throwing check for quick visibility assertion."""
    try:
        wait_visible(driver, locator, timeout=timeout)
        return True
    except TimeoutException:
        return False
