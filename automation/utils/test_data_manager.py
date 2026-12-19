"""Safe test data generation, run-unique markers, and post-test cleanup management.

Safety rules:
- Never modifies real user accounts or resets production data.
- Generates unique notes/dates per execution run so test-created records are
  unambiguously identifiable and cleanly removable.
- Marks tests BLOCKED whenever dedicated test credentials are not configured.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from config.settings import AUTOMATION_ROOT, AutomationSettings

DATA_DIR = AUTOMATION_ROOT / "data"


class BlockedTestError(RuntimeError):
    """Raised when a test cannot execute safely due to missing live URL or isolated test account."""


def load_json_dataset(filename: str) -> dict[str, Any]:
    """Load a static non-secret test dataset from automation/data/."""
    path: Path = DATA_DIR / filename
    return json.loads(path.read_text(encoding="utf-8"))


class TestDataManager:
    """Produces isolated per-run test records and tracks created IDs for teardown cleanup."""

    def __init__(self, settings: AutomationSettings) -> None:
        self.settings = settings
        self.run_tag = f"AUTO_{settings.run_id[-8:]}_{uuid.uuid4().hex[:6]}"
        self._date_offset_counter = 0
        self.created_period_dates: list[str] = []
        self.created_symptom_dates: list[str] = []
        self.created_conversation_markers: list[str] = []

    def require_live_environment(self) -> str:
        """Ensure BASE_URL is a valid live deployment URL or raise BlockedTestError."""
        if not self.settings.is_live_url_valid:
            raise BlockedTestError(
                self.settings.base_url_error
                or "Live BASE_URL is not configured; execution is BLOCKED."
            )
        return self.settings.base_url

    def require_primary_credentials(self) -> tuple[str, str]:
        """Return dedicated primary test account credentials or raise BlockedTestError."""
        self.require_live_environment()
        if not self.settings.has_primary_credentials:
            raise BlockedTestError(
                "Dedicated automation credentials (TEST_USER_EMAIL / TEST_USER_PASSWORD) are not configured."
            )
        return self.settings.test_user_email, self.settings.test_user_password

    def require_secondary_credentials(self) -> tuple[str, str]:
        """Return dedicated secondary test account credentials or raise BlockedTestError."""
        self.require_live_environment()
        if not self.settings.has_secondary_credentials:
            raise BlockedTestError(
                "Secondary automation account (TEST_USER_SECONDARY_EMAIL / TEST_USER_SECONDARY_PASSWORD) "
                "is not configured; cross-user isolation test is BLOCKED."
            )
        return self.settings.secondary_user_email, self.settings.secondary_user_password

    def require_biopulse_ai_enabled(self) -> None:
        """Ensure the operator explicitly confirmed live BioPulse AI is enabled or raise BlockedTestError."""
        self.require_live_environment()
        if not self.settings.biopulse_ai_live_enabled:
            raise BlockedTestError(
                "Live BioPulse AI testing is not confirmed enabled. "
                "Set BIOPULSE_AI_LIVE_ENABLED=true once the live backend is configured for AI testing "
                "(offline fallback responses are not accepted as live AI passes)."
            )

    def unique_note(self, prefix: str = "PeriodBio E2E") -> str:
        """Create a short unique note tagged for this automation run (<=500 chars)."""
        return f"{prefix} [{self.run_tag}-{uuid.uuid4().hex[:4]}]"

    def unique_historical_date(self, base_days_ago: int = 180) -> str:
        """Return a unique, non-future ISO date (YYYY-MM-DD) safely in the past."""
        self._date_offset_counter += 1
        target = date.today() - timedelta(days=base_days_ago + self._date_offset_counter)
        return target.isoformat()

    def recent_past_date(self, days_ago: int = 7) -> str:
        """Return a deterministic past date N days before today."""
        return (date.today() - timedelta(days=max(1, days_ago))).isoformat()

    def future_date(self, days_ahead: int = 5) -> str:
        """Return a future date string for negative date validation tests."""
        return (date.today() + timedelta(days=max(1, days_ahead))).isoformat()

    def register_created_period(self, start_date: str) -> None:
        if start_date not in self.created_period_dates:
            self.created_period_dates.append(start_date)

    def register_created_symptom(self, log_date: str) -> None:
        if log_date not in self.created_symptom_dates:
            self.created_symptom_dates.append(log_date)

    def register_created_conversation(self, marker: str) -> None:
        if marker not in self.created_conversation_markers:
            self.created_conversation_markers.append(marker)
