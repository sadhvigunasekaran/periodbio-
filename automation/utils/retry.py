"""Controlled transient browser-error retry helper.

Policy enforced:
- Retries ONLY transient WebDriver / browser-crash / stale-reference exceptions.
- NEVER retries AssertionError or genuine functional/UI failures.
- Records retry attempt counts transparently so flaky recoveries are never hidden.
"""

from __future__ import annotations

import logging
import time
from typing import Callable, TypeVar

from selenium.common.exceptions import (
    InvalidSessionIdException,
    SessionNotCreatedException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)

T = TypeVar("T")
logger = logging.getLogger("periodbio.automation.retry")

TRANSIENT_WEBDRIVER_EXCEPTIONS = (
    StaleElementReferenceException,
    InvalidSessionIdException,
    SessionNotCreatedException,
    TimeoutException,
    WebDriverException,
)


class TransientRetryRecord:
    """Tracks transient browser retry attempts separately from pass/fail status."""

    def __init__(self) -> None:
        self.attempts: int = 0
        self.errors: list[str] = []


def retry_transient_browser_action(
    action: Callable[[], T],
    *,
    max_retries: int = 1,
    backoff_seconds: float = 0.75,
    on_retry: Callable[[int, Exception], None] | None = None,
    record: TransientRetryRecord | None = None,
) -> T:
    """Execute a browser action with limited retries for transient WebDriver errors only.

    AssertionError and non-WebDriver exceptions are raised immediately on first occurrence.
    """
    attempt = 0
    while True:
        try:
            return action()
        except AssertionError:
            # Never retry genuine assertion failures
            raise
        except TRANSIENT_WEBDRIVER_EXCEPTIONS as exc:
            if attempt >= max_retries:
                raise
            attempt += 1
            if record is not None:
                record.attempts += 1
                record.errors.append(f"Attempt {attempt}: {type(exc).__name__}: {exc}")
            logger.warning(
                "Transient WebDriver error (%s), retry %d/%d",
                type(exc).__name__,
                attempt,
                max_retries,
            )
            if on_retry is not None:
                on_retry(attempt, exc)
            time.sleep(backoff_seconds * attempt)
