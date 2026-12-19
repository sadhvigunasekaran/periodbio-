"""Screenshot capture utilities with unique Test-ID naming and safe directory handling."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from pathlib import Path

from selenium.webdriver.remote.webdriver import WebDriver

from config.settings import AutomationSettings

logger = logging.getLogger("periodbio.automation.screenshots")


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("_")
    return slug[:80] or "capture"


def capture_screenshot(
    driver: WebDriver | None,
    settings: AutomationSettings,
    test_id: str,
    label: str = "failure",
) -> str | None:
    """Save a PNG screenshot under Test Results/Screenshots/ and return its path."""
    if driver is None:
        return None
    settings.screenshots_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")[:-3]
    filename = f"{_safe_slug(test_id)}_{_safe_slug(label)}_{ts}.png"
    target: Path = settings.screenshots_dir / filename
    try:
        # Mask any password input values before capture as defense-in-depth
        try:
            driver.execute_script(
                "document.querySelectorAll('input[type=\"password\"]').forEach(el => { el.value = ''; });"
            )
        except Exception:
            pass
        if driver.save_screenshot(str(target)):
            return str(target)
    except Exception as exc:
        logger.warning("Failed to capture screenshot for %s: %s", test_id, exc)
    return None
