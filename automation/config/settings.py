"""Centralized, environment-driven settings with strict live-URL enforcement.

Safety guarantees:
- BASE_URL and API_BASE_URL must NEVER point to localhost, 127.0.0.1, ::1,
  0.0.0.0, *.local, or file:// URLs.
- Credentials are read strictly from environment variables (never hardcoded).
- If BASE_URL or credentials are unavailable, execution is marked BLOCKED
  rather than falling back to local or mock servers.
"""

from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

AUTOMATION_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = AUTOMATION_ROOT.parent

# Load optional local .env inside automation/ without overriding real env vars.
load_dotenv(AUTOMATION_ROOT / ".env", override=False)

FORBIDDEN_HOSTS = frozenset(
    {
        "localhost",
        "127.0.0.1",
        "0.0.0.0",
        "::1",
        "[::1]",
        "host.docker.internal",
    }
)

FORBIDDEN_SUFFIXES = (".localhost", ".local", ".internal", ".test", ".invalid")
PROTECTED_LOCAL_PORTS = frozenset({5173, 8000})


class LiveUrlValidationError(ValueError):
    """Raised when a configured URL is missing, malformed, or targets a forbidden local host."""


def validate_live_url(
    raw_url: str,
    *,
    label: str = "BASE_URL",
    allow_empty: bool = False,
    allow_isolated_local: bool = False,
) -> str:
    """Validate that a target URL points to a genuine remote live deployment.

    By default (`allow_isolated_local=False`), rejects localhost, loopback/private IPs,
    non-HTTP(S) schemes, and preview/local suffixes.

    When `allow_isolated_local=True` (explicit ALLOW_ISOLATED_LOCAL_E2E=true opt-in),
    permits ONLY loopback `127.0.0.1` or `localhost` on an explicit non-protected port
    (strictly forbidding protected ports 5173 and 8000).
    """
    cleaned = (raw_url or "").strip()
    if not cleaned:
        if allow_empty:
            return ""
        raise LiveUrlValidationError(
            f"{label} is not configured. Provide a genuine live deployment URL via environment variable {label}."
        )

    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise LiveUrlValidationError(
            f"{label} must use http:// or https:// scheme (received: {cleaned!r})."
        )

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise LiveUrlValidationError(f"{label} is missing a valid hostname (received: {cleaned!r}).")

    if allow_isolated_local and hostname in {"127.0.0.1", "localhost"}:
        port = parsed.port
        if port is None:
            raise LiveUrlValidationError(
                f"{label} must specify an explicit isolated port in isolated local E2E mode (received: {cleaned!r})."
            )
        if port in PROTECTED_LOCAL_PORTS:
            raise LiveUrlValidationError(
                f"{label} targets protected port {port} ({cleaned!r}). "
                "Ports 5173 and 8000 are reserved for existing services and forbidden in isolated local E2E mode."
            )
        return cleaned.rstrip("/")

    if hostname in FORBIDDEN_HOSTS or any(hostname.endswith(sfx) for sfx in FORBIDDEN_SUFFIXES):
        raise LiveUrlValidationError(
            f"{label} targets forbidden local/development host {hostname!r}. "
            "Selenium tests must execute exclusively against an approved live deployment."
        )

    # Reject loopback, private, or link-local IP literals (e.g. 127.x.x.x, 10.x.x.x, 192.168.x.x)
    ip_obj = None
    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if ip_obj.is_loopback or ip_obj.is_private or ip_obj.is_link_local or ip_obj.is_unspecified:
            raise LiveUrlValidationError(
                f"{label} targets non-public IP address {hostname!r}. "
                "Local/private addresses are prohibited for live Selenium runs."
            )
    elif "." not in hostname:
        raise LiveUrlValidationError(
            f"{label} hostname {hostname!r} is not a fully qualified live domain."
        )

    return cleaned.rstrip("/")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, *, minimum: int = 1, maximum: int = 600) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        val = int(raw.strip())
    except ValueError:
        return default
    return max(minimum, min(maximum, val))


@dataclass(frozen=True)
class AutomationSettings:
    """Immutable runtime settings for a single Selenium test execution."""

    raw_base_url: str
    raw_api_base_url: str
    base_url: str
    api_base_url: str
    base_url_error: str | None
    api_url_error: str | None

    test_user_email: str
    test_user_password: str
    secondary_user_email: str
    secondary_user_password: str

    headless: bool
    biopulse_ai_live_enabled: bool
    explicit_wait_seconds: int
    page_load_timeout_seconds: int
    api_timeout_seconds: int
    retry_attempts: int
    workers: int
    critical_failure_threshold_pct: float

    report_root: Path
    history_json_path: Path | None
    run_id: str

    allow_isolated_local_e2e: bool = False
    raw_mock_ai_url: str = ""
    mock_ai_url: str = ""
    mock_ai_url_error: str | None = None

    # Viewport presets
    desktop_viewport: tuple[int, int] = (1440, 900)
    tablet_viewport: tuple[int, int] = (768, 1024)
    mobile_viewport: tuple[int, int] = (390, 844)

    @property
    def execution_mode(self) -> str:
        if self.allow_isolated_local_e2e:
            if self.mock_ai_url:
                return "ISOLATED_LOCAL_SQLITE (MOCK_AI)"
            return "ISOLATED_LOCAL_SQLITE"
        return "LIVE_DEPLOYMENT"

    @property
    def is_live_url_valid(self) -> bool:
        return bool(self.base_url) and self.base_url_error is None

    @property
    def has_primary_credentials(self) -> bool:
        return bool(self.test_user_email and self.test_user_password)

    @property
    def has_secondary_credentials(self) -> bool:
        return bool(self.secondary_user_email and self.secondary_user_password)

    @property
    def html_dir(self) -> Path:
        return self.report_root / "HTML"

    @property
    def excel_dir(self) -> Path:
        return self.report_root / "Excel"

    @property
    def json_dir(self) -> Path:
        return self.report_root / "JSON"

    @property
    def screenshots_dir(self) -> Path:
        return self.report_root / "Screenshots"

    @property
    def logs_dir(self) -> Path:
        return self.report_root / "Logs"

    def route_url(self, route: str = "/") -> str:
        """Build a full URL against BASE_URL without hardcoding hosts."""
        if not self.base_url:
            raise LiveUrlValidationError(self.base_url_error or "BASE_URL is not configured.")
        clean_route = route.lstrip("/")
        if not clean_route:
            return f"{self.base_url}/"
        return f"{self.base_url}/{clean_route}"

    def secret_values(self) -> list[str]:
        """Return sensitive credential strings for automatic log/report redaction."""
        candidates = [
            self.test_user_password,
            self.secondary_user_password,
            os.getenv("SUPABASE_SERVICE_ROLE_KEY", ""),
            os.getenv("GROQ_API_KEY", ""),
            os.getenv("SUPABASE_JWT_SECRET", ""),
        ]
        return [val for val in candidates if val and len(val) >= 4]


def load_settings() -> AutomationSettings:
    """Load settings from environment variables without crashing on missing live URL."""
    allow_isolated_local = _env_bool("ALLOW_ISOLATED_LOCAL_E2E", False)
    raw_base = os.getenv("BASE_URL", "").strip()
    raw_api = os.getenv("API_BASE_URL", "").strip()
    raw_mock_ai = os.getenv("MOCK_AI_URL", "").strip()

    base_url = ""
    base_err: str | None = None
    try:
        base_url = validate_live_url(
            raw_base,
            label="BASE_URL",
            allow_empty=False,
            allow_isolated_local=allow_isolated_local,
        )
    except LiveUrlValidationError as exc:
        base_err = str(exc)

    api_url = ""
    api_err: str | None = None
    if raw_api:
        try:
            api_url = validate_live_url(
                raw_api,
                label="API_BASE_URL",
                allow_empty=True,
                allow_isolated_local=allow_isolated_local,
            )
        except LiveUrlValidationError as exc:
            api_err = str(exc)

    mock_ai_url = ""
    mock_ai_err: str | None = None
    if raw_mock_ai:
        if not allow_isolated_local:
            mock_ai_err = "MOCK_AI_URL is only permitted when ALLOW_ISOLATED_LOCAL_E2E=true."
        else:
            try:
                mock_ai_url = validate_live_url(
                    raw_mock_ai,
                    label="MOCK_AI_URL",
                    allow_empty=True,
                    allow_isolated_local=True,
                )
            except LiveUrlValidationError as exc:
                mock_ai_err = str(exc)

    report_dir_raw = os.getenv("REPORT_OUTPUT_DIR", "").strip()
    report_root = Path(report_dir_raw) if report_dir_raw else (REPO_ROOT / "Test Results")
    if not report_root.is_absolute():
        report_root = (REPO_ROOT / report_root).resolve()

    history_raw = os.getenv("HISTORY_JSON_PATH", "").strip()
    history_path = Path(history_raw).resolve() if history_raw else None

    default_run_id = os.getenv("GITHUB_RUN_ID") or os.getenv("AUTOMATION_RUN_ID") or ""
    if not default_run_id:
        from datetime import datetime, timezone

        default_run_id = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

    try:
        threshold = float(os.getenv("CRITICAL_FAILURE_THRESHOLD_PCT", "5.0"))
    except ValueError:
        threshold = 5.0

    return AutomationSettings(
        raw_base_url=raw_base,
        raw_api_base_url=raw_api,
        base_url=base_url,
        api_base_url=api_url,
        base_url_error=base_err,
        api_url_error=api_err,
        test_user_email=os.getenv("TEST_USER_EMAIL", "").strip(),
        test_user_password=os.getenv("TEST_USER_PASSWORD", ""),
        secondary_user_email=os.getenv("TEST_USER_SECONDARY_EMAIL", "").strip(),
        secondary_user_password=os.getenv("TEST_USER_SECONDARY_PASSWORD", ""),
        headless=_env_bool("SELENIUM_HEADLESS", True),
        biopulse_ai_live_enabled=_env_bool("BIOPULSE_AI_LIVE_ENABLED", False),
        explicit_wait_seconds=_env_int("SELENIUM_TIMEOUT", 15, minimum=5, maximum=90),
        page_load_timeout_seconds=_env_int("SELENIUM_PAGE_LOAD_TIMEOUT", 30, minimum=10, maximum=120),
        api_timeout_seconds=_env_int("API_TIMEOUT_SECONDS", 20, minimum=5, maximum=120),
        retry_attempts=_env_int("SELENIUM_TRANSIENT_RETRIES", 1, minimum=0, maximum=2),
        workers=_env_int("SELENIUM_WORKERS", 1, minimum=1, maximum=4),
        critical_failure_threshold_pct=threshold,
        report_root=report_root,
        history_json_path=history_path,
        run_id=default_run_id,
        allow_isolated_local_e2e=allow_isolated_local,
        raw_mock_ai_url=raw_mock_ai,
        mock_ai_url=mock_ai_url,
        mock_ai_url_error=mock_ai_err,
    )
