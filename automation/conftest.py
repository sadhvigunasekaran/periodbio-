"""Pytest configuration, live-URL safety enforcement, WebDriver fixtures, and report orchestration.

Key guarantees:
1. Never executes Selenium against localhost, 127.0.0.1, or mock/dev servers.
2. Runs live deployment verification once per session; if BASE_URL is absent or
   verification fails, marks tests BLOCKED honestly and generates reports without
   faking any passes or screenshots.
3. Captures failure screenshots, browser console logs, and sanitized Python stack
   traces automatically.
4. Supports both single-process and pytest-xdist parallel execution via per-worker
   partial JSON aggregation before generating final JSON/HTML/Excel/Summary artifacts.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Generator

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from config.environment import redact_secrets
from config.settings import AutomationSettings, load_settings
from pages.login_page import LoginPage
from reports.excel_report import generate_master_excel_report
from reports.html_report import generate_html_reports
from reports.json_report import write_json_report
from reports.summary_generator import write_summary_markdown
from utils.driver_factory import (
    collect_browser_console_logs,
    create_driver,
    is_driver_alive,
    safe_quit,
)
from utils.evidence_collector import EvidenceCollector
from utils.logging_utils import configure_run_logger, write_console_log, write_stack_trace
from utils.registry import TestCaseDefinition, discover_all_registered_tests
from utils.screenshots import capture_screenshot
from utils.test_data_manager import BlockedTestError, TestDataManager
from verify_deployment import verify_live_deployment


def _is_xdist_worker(config: pytest.Config) -> bool:
    return hasattr(config, "workerinput")


def _worker_partials_dir(settings: AutomationSettings) -> Path:
    d = settings.json_dir / f".partials_{settings.run_id}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _deployment_state_file(settings: AutomationSettings) -> Path:
    return _worker_partials_dir(settings) / "deployment_verification.json"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--skip-deployment-verify",
        action="store_true",
        default=False,
        help="Skip browser pre-flight check (live BASE_URL guard still enforced).",
    )
    parser.addoption(
        "--no-reports",
        action="store_true",
        default=False,
        help="Disable generating HTML/Excel/JSON/Summary reports at session finish.",
    )


def pytest_configure(config: pytest.Config) -> None:
    settings = load_settings()
    config._pb_settings = settings  # type: ignore[attr-defined]
    config._pb_collector = EvidenceCollector(settings)  # type: ignore[attr-defined]
    config._pb_logger = None  # type: ignore[attr-defined]
    config._pb_worker_records = []  # type: ignore[attr-defined]

    # Do not create execution log files or run deployment verification during --collect-only
    if config.option.collectonly:
        return

    config._pb_logger, _ = configure_run_logger(settings)  # type: ignore[attr-defined]

    if not _is_xdist_worker(config):
        # Share the controller's run_id with xdist worker subprocesses so all workers
        # read the same deployment_verification.json and write to the same partials dir.
        os.environ.setdefault("AUTOMATION_RUN_ID", settings.run_id)
        # Controller runs pre-flight live deployment verification once
        if not settings.is_live_url_valid:
            dv = {
                "status": "BLOCKED",
                "base_url": settings.raw_base_url or "(not configured)",
                "api_base_url": settings.raw_api_base_url or "(not configured)",
                "checks": [
                    {
                        "check": "BASE_URL configuration & live-host guard",
                        "status": "FAIL",
                        "detail": settings.base_url_error or "BASE_URL is not configured.",
                        "duration_ms": 0,
                    }
                ],
                "failure_reason": settings.base_url_error or "Live BASE_URL is not configured.",
                "screenshot_path": "",
                "console_log_path": "",
            }
        elif config.getoption("--skip-deployment-verify"):
            dv = {
                "status": "PASSED",
                "base_url": settings.base_url,
                "api_base_url": settings.api_base_url or "(not configured)",
                "checks": [
                    {
                        "check": "BASE_URL live-host guard",
                        "status": "PASS",
                        "detail": f"Approved live URL: {settings.base_url}",
                        "duration_ms": 0,
                    }
                ],
                "failure_reason": "",
                "screenshot_path": "",
                "console_log_path": "",
            }
        else:
            dv = verify_live_deployment(settings, check_browser_render=True)

        config._pb_collector.set_deployment_verification(dv)  # type: ignore[attr-defined]
        _deployment_state_file(settings).write_text(json.dumps(dv, indent=2), encoding="utf-8")


def _load_deployment_state(config: pytest.Config) -> dict[str, Any]:
    settings: AutomationSettings = config._pb_settings  # type: ignore[attr-defined]
    state_file = _deployment_state_file(settings)
    if state_file.exists():
        try:
            return json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return config._pb_collector.deployment_verification  # type: ignore[attr-defined]


class _ModuleAuthSession:
    """Tracks the shared module-level WebDriver and any crash-recovery replacements for safe teardown."""

    def __init__(self, initial_driver: WebDriver) -> None:
        self.active: WebDriver = initial_driver
        self._tracked: list[WebDriver] = [initial_driver]

    def track(self, drv: WebDriver) -> None:
        if all(id(existing) != id(drv) for existing in self._tracked):
            self._tracked.append(drv)

    def replace(self, new_driver: WebDriver) -> None:
        old = self.active
        self.track(new_driver)
        self.active = new_driver
        if id(old) != id(new_driver):
            safe_quit(old)

    def close_all(self) -> None:
        seen: set[int] = set()
        for drv in self._tracked:
            key = id(drv)
            if key not in seen:
                seen.add(key)
                safe_quit(drv)
        self._tracked.clear()


@pytest.fixture(scope="session")
def settings(request: pytest.FixtureRequest) -> AutomationSettings:
    return request.config._pb_settings  # type: ignore[attr-defined]


@pytest.fixture(scope="session")
def data_manager(settings: AutomationSettings) -> TestDataManager:
    return TestDataManager(settings)


@pytest.fixture(scope="function")
def biopulse_ai_ready(
    request: pytest.FixtureRequest,
    data_manager: TestDataManager,
) -> None:
    """Enforce live deployment gate AND explicit BIOPULSE_AI_LIVE_ENABLED confirmation."""
    dv = _load_deployment_state(request.config)
    if dv.get("status") != "PASSED":
        raise BlockedTestError(
            dv.get("failure_reason") or f"Deployment verification status is {dv.get('status')}."
        )
    data_manager.require_biopulse_ai_enabled()


@pytest.fixture(scope="function")
def verified_api_base_url(
    request: pytest.FixtureRequest,
    settings: AutomationSettings,
) -> str:
    """Enforce live BASE_URL deployment verification gate AND valid live API_BASE_URL for API-level checks."""
    dv = _load_deployment_state(request.config)
    if dv.get("status") != "PASSED":
        raise BlockedTestError(
            dv.get("failure_reason")
            or f"Live deployment verification status is {dv.get('status')}; API check is BLOCKED."
        )
    if not settings.is_live_url_valid:
        raise BlockedTestError(settings.base_url_error or "Live BASE_URL is not configured.")
    if settings.api_url_error:
        raise BlockedTestError(settings.api_url_error)
    if not settings.api_base_url:
        raise BlockedTestError("API_BASE_URL is not configured for direct backend API-level authorization checks.")
    return settings.api_base_url


@pytest.fixture(scope="function")
def driver(
    request: pytest.FixtureRequest,
    settings: AutomationSettings,
) -> Generator[WebDriver, None, None]:
    """Fresh unauthenticated Chrome Headless WebDriver per test (live BASE_URL enforced)."""
    dv = _load_deployment_state(request.config)
    if dv.get("status") != "PASSED":
        raise BlockedTestError(
            dv.get("failure_reason") or f"Deployment verification status is {dv.get('status')}."
        )
    if not settings.is_live_url_valid:
        raise BlockedTestError(settings.base_url_error or "Live BASE_URL is not configured.")

    drv = create_driver(settings)
    request.node._pb_active_driver = drv  # type: ignore[attr-defined]
    try:
        yield drv
    finally:
        safe_quit(drv)
        request.node._pb_active_driver = None  # type: ignore[attr-defined]


@pytest.fixture(scope="module")
def _module_auth_driver(
    request: pytest.FixtureRequest,
    settings: AutomationSettings,
    data_manager: TestDataManager,
) -> Generator[_ModuleAuthSession, None, None]:
    """Shared authenticated Chrome session per test module with tracked teardown of replacements."""
    dv = _load_deployment_state(request.config)
    if dv.get("status") != "PASSED":
        raise BlockedTestError(
            dv.get("failure_reason") or f"Deployment verification status is {dv.get('status')}."
        )
    email, password = data_manager.require_primary_credentials()
    drv = create_driver(settings)
    session = _ModuleAuthSession(drv)
    try:
        login = LoginPage(drv, settings)
        login.open()
        login.login(email, password, expect_success=True)
        yield session
    finally:
        session.close_all()


@pytest.fixture(scope="function")
def auth_driver(
    request: pytest.FixtureRequest,
    settings: AutomationSettings,
    data_manager: TestDataManager,
    _module_auth_driver: _ModuleAuthSession,
) -> Generator[WebDriver, None, None]:
    """Authenticated WebDriver with automatic browser-crash recovery and tracked teardown."""
    if not is_driver_alive(_module_auth_driver.active):
        email, password = data_manager.require_primary_credentials()
        replacement = create_driver(settings)
        _module_auth_driver.track(replacement)
        try:
            login = LoginPage(replacement, settings)
            login.open()
            login.login(email, password, expect_success=True)
        except Exception:
            safe_quit(replacement)
            raise
        _module_auth_driver.replace(replacement)

    drv = _module_auth_driver.active
    request.node._pb_active_driver = drv  # type: ignore[attr-defined]
    try:
        yield drv
    finally:
        request.node._pb_active_driver = None  # type: ignore[attr-defined]


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    """Block biopulse_ai tests before fixture setup so Chrome is never launched when live AI is disabled."""
    if item.get_closest_marker("biopulse_ai") is None:
        return
    settings: AutomationSettings = item.config._pb_settings  # type: ignore[attr-defined]
    dv = _load_deployment_state(item.config)
    if dv.get("status") != "PASSED":
        raise BlockedTestError(
            dv.get("failure_reason") or f"Deployment verification status is {dv.get('status')}."
        )
    TestDataManager(settings).require_biopulse_ai_enabled()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[Any]):
    """Intercept outcomes to distinguish PASS, FAIL, SKIPPED, and BLOCKED and collect evidence."""
    outcome = yield
    rep: pytest.TestReport = outcome.get_result()

    # Record setup errors/skips or call outcomes once per test item
    if rep.when == "teardown":
        return
    if rep.when == "setup" and rep.passed:
        return

    definition: TestCaseDefinition | None = getattr(item.obj, "_pb_test_case", None)  # type: ignore[attr-defined]
    if definition is None:
        return

    settings: AutomationSettings = item.config._pb_settings  # type: ignore[attr-defined]
    collector: EvidenceCollector = item.config._pb_collector  # type: ignore[attr-defined]
    active_driver: WebDriver | None = getattr(item, "_pb_active_driver", None)

    is_blocked = call.excinfo is not None and issubclass(call.excinfo.type, BlockedTestError)

    screenshot_path = ""
    console_log_path = ""
    stack_trace_path = ""
    status_label: Any = "PASS"
    actual_result = definition.expected_result
    failure_reason = ""

    if is_blocked:
        status_label = "BLOCKED"
        reason_txt = str(call.excinfo.value) if call.excinfo else "Blocked due to missing live environment."
        actual_result = f"Blocked: {reason_txt}"
        failure_reason = reason_txt
        # Convert BlockedTestError into a pytest skipped outcome with explicit BLOCKED marker
        rep.outcome = "skipped"
        rep.longrepr = (str(item.fspath), 0, f"BLOCKED: {reason_txt}")
    elif rep.skipped:
        status_label = "SKIPPED"
        skip_reason = ""
        if isinstance(rep.longrepr, tuple) and len(rep.longrepr) >= 3:
            skip_reason = str(rep.longrepr[2])
        actual_result = f"Skipped: {skip_reason}" if skip_reason else "Skipped."
        failure_reason = skip_reason
    elif rep.failed:
        status_label = "FAIL"
        long_text = str(rep.longreprtext or "")
        first_line = ""
        if call.excinfo is not None:
            first_line = f"{call.excinfo.type.__name__}: {call.excinfo.value}"
        failure_reason = redact_secrets(first_line or long_text[:300], settings.secret_values())
        actual_result = f"Failed: {failure_reason}"
        screenshot_path = capture_screenshot(active_driver, settings, definition.test_id, "failure") or ""
        console_entries = collect_browser_console_logs(active_driver)
        console_log_path = write_console_log(settings, definition.test_id, console_entries) or ""
        stack_trace_path = write_stack_trace(settings, definition.test_id, long_text) or ""
    else:
        status_label = "PASS"

    retry_attempts = int(getattr(item, "_pb_retry_attempts", 0))
    retry_notes = list(getattr(item, "_pb_retry_notes", []))

    collector.record_result(
        definition,
        status=status_label,
        actual_result=actual_result,
        duration_seconds=rep.duration,
        failure_reason=failure_reason,
        screenshot_path=screenshot_path,
        console_log_path=console_log_path,
        stack_trace_path=stack_trace_path,
        retry_attempts=retry_attempts,
        retry_notes=retry_notes,
        pytest_nodeid=item.nodeid,
    )

    if _is_xdist_worker(item.config):
        item.config._pb_worker_records.append(  # type: ignore[attr-defined]
            collector._records[definition.test_id].to_dict()
        )


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Merge xdist worker records and write JSON, HTML, Dashboard, Master Excel, and Summary."""
    if session.config.option.collectonly or session.config.getoption("--no-reports"):
        return

    settings: AutomationSettings = session.config._pb_settings  # type: ignore[attr-defined]
    partials_dir = _worker_partials_dir(settings)

    if _is_xdist_worker(session.config):
        worker_id = os.getenv("PYTEST_XDIST_WORKER", f"w_{os.getpid()}")
        out_file = partials_dir / f"worker_{worker_id}_{int(time.time() * 1000)}.json"
        out_file.write_text(
            json.dumps(session.config._pb_worker_records, indent=2),  # type: ignore[attr-defined]
            encoding="utf-8",
        )
        return

    collector: EvidenceCollector = session.config._pb_collector  # type: ignore[attr-defined]
    dv = _load_deployment_state(session.config)
    collector.set_deployment_verification(dv)

    # Merge any xdist worker partials
    defs_by_id = {d.test_id: d for d in discover_all_registered_tests()}
    for partial_file in sorted(partials_dir.glob("worker_*.json")):
        try:
            items = json.loads(partial_file.read_text(encoding="utf-8"))
            for item in items:
                d = defs_by_id.get(item.get("test_id", ""))
                if d is not None:
                    collector.record_result(
                        d,
                        status=item["status"],
                        actual_result=item["actual_result"],
                        duration_seconds=item.get("execution_duration_seconds", 0.0),
                        failure_reason=item.get("failure_reason", ""),
                        screenshot_path=item.get("screenshot_path", ""),
                        console_log_path=item.get("console_log_path", ""),
                        stack_trace_path=item.get("stack_trace_path", ""),
                        retry_attempts=item.get("retry_attempts", 0),
                        retry_notes=item.get("retry_notes", []),
                        pytest_nodeid=item.get("pytest_nodeid", ""),
                    )
        except Exception:
            pass

    payload = collector.finalize_payload(populate_unexecuted=True)
    write_json_report(payload, settings)
    generate_html_reports(payload, settings)
    generate_master_excel_report(payload, settings)
    write_summary_markdown(payload, settings)

    # Clean up temporary partial files
    for f in partials_dir.glob("*"):
        try:
            f.unlink()
        except OSError:
            pass
    try:
        partials_dir.rmdir()
    except OSError:
        pass
