"""Chrome WebDriver factory with headless CI support, console logging, and crash recovery."""

from __future__ import annotations

import logging
from typing import Any

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options

from config.environment import detect_chrome_binary
from config.settings import AutomationSettings

logger = logging.getLogger("periodbio.automation.driver")


def build_chrome_options(
    settings: AutomationSettings,
    viewport: tuple[int, int] | None = None,
) -> Options:
    """Build CI-safe headless Chrome options with browser log capture enabled."""
    width, height = viewport or settings.desktop_viewport
    options = Options()
    chrome_bin = detect_chrome_binary()
    if chrome_bin:
        options.binary_location = chrome_bin

    if settings.headless:
        options.add_argument("--headless=new")

    options.add_argument(f"--window-size={width},{height}")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-notifications")
    options.add_argument("--disable-background-networking")
    options.add_argument("--mute-audio")
    options.add_argument("--remote-allow-origins=*")
    options.add_argument("--lang=en-US")

    # Enable Chrome browser console & performance logs where supported
    options.set_capability("goog:loggingPrefs", {"browser": "ALL", "performance": "ALL"})
    return options


def create_driver(
    settings: AutomationSettings,
    viewport: tuple[int, int] | None = None,
) -> webdriver.Chrome:
    """Instantiate Chrome WebDriver using Selenium Manager (no committed binaries)."""
    options = build_chrome_options(settings, viewport=viewport)
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(settings.page_load_timeout_seconds)
    driver.implicitly_wait(0)  # Strictly use explicit waits everywhere
    width, height = viewport or settings.desktop_viewport
    try:
        driver.set_window_size(width, height)
    except WebDriverException:
        pass
    return driver


def is_driver_alive(driver: webdriver.Chrome | None) -> bool:
    """Check whether the WebDriver browser session is still responsive."""
    if driver is None:
        return False
    try:
        _ = driver.window_handles
        return True
    except Exception:
        return False


def safe_quit(driver: webdriver.Chrome | None) -> None:
    """Safely and idempotently terminate a WebDriver instance without double-close errors."""
    if driver is None:
        return
    if getattr(driver, "_pb_quit_called", False):
        return
    try:
        setattr(driver, "_pb_quit_called", True)
    except Exception:
        pass
    try:
        driver.quit()
    except Exception as exc:
        logger.debug("Ignoring exception during driver.quit(): %s", exc)


def collect_browser_console_logs(driver: webdriver.Chrome | None) -> list[dict[str, Any]]:
    """Capture browser console entries where supported by ChromeDriver."""
    if driver is None:
        return []
    try:
        raw_logs = driver.get_log("browser")
    except Exception:
        return []
    entries: list[dict[str, Any]] = []
    for item in raw_logs or []:
        entries.append(
            {
                "level": str(item.get("level", "INFO")),
                "source": str(item.get("source", "")),
                "message": str(item.get("message", "")),
                "timestamp": item.get("timestamp", 0),
            }
        )
    return entries


def set_viewport(driver: webdriver.Chrome, width: int, height: int) -> None:
    """Resize viewport reliably in both headless and headed Chrome via CDP + window API."""
    try:
        driver.execute_cdp_cmd(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": width,
                "height": height,
                "deviceScaleFactor": 1,
                "mobile": width <= 500,
            },
        )
    except Exception:
        pass
    try:
        driver.set_window_size(width, height)
    except WebDriverException:
        pass
