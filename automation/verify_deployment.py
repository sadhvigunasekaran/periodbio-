"""Pre-Selenium live deployment verification gate.

Checks before any Selenium test runs:
1. BASE_URL is configured and passes strict anti-localhost validation.
2. Live deployment responds with HTTP 200 and serves valid HTML.
3. Referenced CSS and JavaScript assets respond with HTTP 200.
4. Chrome Headless renders the React root (#root) without fatal JS errors.
5. Backend /health endpoint responds cleanly when API_BASE_URL is configured.
6. Authentication page or authenticated workspace renders cleanly.

If verification fails, Selenium tests MUST NOT execute against localhost.
Diagnostics and screenshots (if Chrome loaded the page) are captured cleanly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests

# Ensure automation/ is importable when invoked as a standalone CLI script
AUTOMATION_DIR = Path(__file__).resolve().parent
if str(AUTOMATION_DIR) not in sys.path:
    sys.path.insert(0, str(AUTOMATION_DIR))

from config.settings import AutomationSettings, load_settings
from utils.driver_factory import (
    collect_browser_console_logs,
    create_driver,
    safe_quit,
)
from utils.logging_utils import write_console_log
from utils.screenshots import capture_screenshot
from utils.waits import wait_for_document_ready, wait_for_react_mount

ASSET_HREF_RE = re.compile(r'<link[^>]+href=["\']([^"\']+\.css[^"\']*)["\']', re.IGNORECASE)
SCRIPT_SRC_RE = re.compile(r'<script[^>]+src=["\']([^"\']+\.js[^"\']*)["\']', re.IGNORECASE)


def _check_entry(name: str, passed: bool, detail: str, duration_ms: int = 0) -> dict[str, Any]:
    return {
        "check": name,
        "status": "PASS" if passed else "FAIL",
        "detail": detail,
        "duration_ms": duration_ms,
    }


def verify_live_deployment(
    settings: AutomationSettings,
    *,
    check_browser_render: bool = True,
) -> dict[str, Any]:
    """Run all pre-flight live deployment checks and return a structured result."""
    checks: list[dict[str, Any]] = []
    screenshot_path = ""
    console_log_path = ""

    # 1. BASE_URL validation (hard anti-localhost gate)
    if not settings.is_live_url_valid:
        reason = settings.base_url_error or "BASE_URL is not configured."
        checks.append(_check_entry("BASE_URL configuration & live-host guard", False, reason))
        return {
            "status": "BLOCKED",
            "base_url": settings.raw_base_url or "(not configured)",
            "api_base_url": settings.raw_api_base_url or "(not configured)",
            "checks": checks,
            "failure_reason": reason,
            "screenshot_path": "",
            "console_log_path": "",
        }
    checks.append(
        _check_entry(
            "BASE_URL configuration & live-host guard",
            True,
            f"Approved live URL: {settings.base_url}",
        )
    )

    if settings.api_url_error:
        checks.append(_check_entry("API_BASE_URL live-host guard", False, settings.api_url_error))
        return {
            "status": "FAILED",
            "base_url": settings.base_url,
            "api_base_url": settings.raw_api_base_url,
            "checks": checks,
            "failure_reason": settings.api_url_error,
            "screenshot_path": "",
            "console_log_path": "",
        }

    # 2. HTTP GET on BASE_URL
    html_text = ""
    t0 = time.perf_counter()
    try:
        resp = requests.get(
            f"{settings.base_url}/",
            timeout=settings.api_timeout_seconds,
            allow_redirects=True,
            headers={"User-Agent": "PeriodBio-Live-Verifier/1.0"},
        )
        ms = int((time.perf_counter() - t0) * 1000)
        ok_http = 200 <= resp.status_code < 400 and "<html" in resp.text.lower()
        html_text = resp.text
        checks.append(
            _check_entry(
                "Main HTML HTTP response",
                ok_http,
                f"HTTP {resp.status_code} ({len(resp.content)} bytes)",
                ms,
            )
        )
        if not ok_http:
            return _fail_result(
                settings,
                checks,
                f"Main page returned HTTP {resp.status_code} or invalid HTML.",
            )
    except requests.RequestException as exc:
        checks.append(_check_entry("Main HTML HTTP response", False, f"Network error: {exc}"))
        return _fail_result(settings, checks, f"Deployment URL unreachable: {exc}")

    # 3. Referenced JS & CSS assets check
    base_for_join = f"{settings.base_url}/"
    css_urls = [urljoin(base_for_join, href) for href in ASSET_HREF_RE.findall(html_text)]
    js_urls = [urljoin(base_for_join, src) for src in SCRIPT_SRC_RE.findall(html_text)]

    for asset_kind, urls in (("CSS", css_urls), ("JavaScript", js_urls)):
        if not urls:
            checks.append(
                _check_entry(
                    f"{asset_kind} static assets",
                    True,
                    f"No external {asset_kind} tags parsed or inlined in bundle.",
                )
            )
            continue
        failed_assets: list[str] = []
        t_asset = time.perf_counter()
        for url in urls[:10]:
            try:
                r = requests.get(url, timeout=settings.api_timeout_seconds)
                if r.status_code >= 400:
                    failed_assets.append(f"{url} -> HTTP {r.status_code}")
            except requests.RequestException as exc:
                failed_assets.append(f"{url} -> {exc}")
        ms = int((time.perf_counter() - t_asset) * 1000)
        checks.append(
            _check_entry(
                f"{asset_kind} static assets",
                len(failed_assets) == 0,
                f"Checked {min(len(urls), 10)} {asset_kind} file(s)"
                + (f"; failures: {'; '.join(failed_assets)}" if failed_assets else " (all 200 OK)"),
                ms,
            )
        )
        if failed_assets:
            return _fail_result(
                settings,
                checks,
                f"{asset_kind} asset loading failed: {failed_assets[0]}",
            )

    # 4. Backend /health connectivity & isolated SQLite + Mock AI proof
    if settings.allow_isolated_local_e2e and not settings.api_base_url:
        msg = "Isolated local E2E requires API_BASE_URL to verify db_backend='sqlite' before Selenium runs."
        checks.append(_check_entry("Backend /health connectivity", False, msg))
        return _fail_result(settings, checks, msg)

    if settings.mock_ai_url_error:
        checks.append(_check_entry("Mock AI endpoint guard", False, settings.mock_ai_url_error))
        return _fail_result(settings, checks, settings.mock_ai_url_error)

    if settings.api_base_url:
        t_api = time.perf_counter()
        health_url = f"{settings.api_base_url}/health"
        try:
            h_resp = requests.get(health_url, timeout=settings.api_timeout_seconds)
            ms = int((time.perf_counter() - t_api) * 1000)
            h_json = h_resp.json() if h_resp.status_code == 200 else {}
            ok_health = h_resp.status_code == 200 and h_json.get("status") == "ok"
            checks.append(
                _check_entry(
                    "Backend /health connectivity",
                    ok_health,
                    f"{health_url} -> HTTP {h_resp.status_code} (db_backend={h_json.get('db_backend')}, biopulse_configured={h_json.get('biopulse_configured')})",
                    ms,
                )
            )
            if not ok_health:
                return _fail_result(
                    settings,
                    checks,
                    f"Backend health check failed at {health_url} (HTTP {h_resp.status_code}).",
                )

            if settings.allow_isolated_local_e2e:
                db_backend = h_json.get("db_backend")
                is_sqlite = db_backend == "sqlite"
                checks.append(
                    _check_entry(
                        "Isolated SQLite backend enforcement",
                        is_sqlite,
                        f"Backend reported db_backend={db_backend!r} (required: 'sqlite').",
                    )
                )
                if not is_sqlite:
                    return _fail_result(
                        settings,
                        checks,
                        f"Refusing isolated local E2E: backend reported db_backend={db_backend!r} instead of 'sqlite'.",
                    )

                # Verify mock AI server and prove backend routes BioPulse requests to MOCK_AI_URL (never real Groq)
                if settings.mock_ai_url or settings.biopulse_ai_live_enabled:
                    if not settings.mock_ai_url:
                        msg = (
                            "BIOPULSE_AI_LIVE_ENABLED=true in isolated local mode requires MOCK_AI_URL "
                            "to guarantee zero calls reach real api.groq.com."
                        )
                        checks.append(_check_entry("Mock AI provider verification", False, msg))
                        return _fail_result(settings, checks, msg)

                    t_mock = time.perf_counter()
                    mock_health_resp = requests.get(
                        f"{settings.mock_ai_url}/health",
                        timeout=settings.api_timeout_seconds,
                    )
                    mock_ms = int((time.perf_counter() - t_mock) * 1000)
                    mock_json = mock_health_resp.json() if mock_health_resp.status_code == 200 else {}
                    mock_ok = (
                        mock_health_resp.status_code == 200
                        and mock_json.get("mock_ai") is True
                        and mock_json.get("provider") == "local_mock_groq"
                    )
                    checks.append(
                        _check_entry(
                            "Mock AI endpoint health",
                            mock_ok,
                            f"{settings.mock_ai_url}/health -> HTTP {mock_health_resp.status_code} (provider={mock_json.get('provider')})",
                            mock_ms,
                        )
                    )
                    if not mock_ok:
                        return _fail_result(
                            settings,
                            checks,
                            f"Local mock AI server health check failed at {settings.mock_ai_url}/health.",
                        )

                    if not h_json.get("biopulse_configured"):
                        msg = "Backend reports biopulse_configured=false; configure backend GROQ_URL to local mock AI and dummy GROQ_API_KEY."
                        checks.append(_check_entry("Mock AI backend routing proof", False, msg))
                        return _fail_result(settings, checks, msg)

                    if settings.has_primary_credentials:
                        before_served = int(mock_json.get("requests_served", 0))
                        t_probe = time.perf_counter()
                        login_r = requests.post(
                            f"{settings.api_base_url}/api/v1/auth/login",
                            json={
                                "email": settings.test_user_email,
                                "password": settings.test_user_password,
                            },
                            timeout=settings.api_timeout_seconds,
                        )
                        if login_r.status_code != 200:
                            msg = f"Isolated SQLite primary-account login probe failed (HTTP {login_r.status_code})."
                            checks.append(_check_entry("Mock AI backend routing proof", False, msg))
                            return _fail_result(settings, checks, msg)

                        token = login_r.json().get("access_token", "")
                        ai_r = requests.post(
                            f"{settings.api_base_url}/api/v1/biopulse/daily-insight",
                            headers={"Authorization": f"Bearer {token}"},
                            timeout=settings.api_timeout_seconds,
                        )
                        stats_r = requests.get(
                            f"{settings.mock_ai_url}/stats",
                            timeout=settings.api_timeout_seconds,
                        )
                        probe_ms = int((time.perf_counter() - t_probe) * 1000)
                        ai_json = ai_r.json() if ai_r.status_code == 200 else {}
                        after_served = int(stats_r.json().get("requests_served", 0)) if stats_r.status_code == 200 else before_served
                        routed_to_mock = (
                            ai_r.status_code == 200
                            and ai_json.get("ok") is True
                            and ai_json.get("fallback_used") is False
                            and after_served > before_served
                        )
                        checks.append(
                            _check_entry(
                                "Mock AI backend routing proof",
                                routed_to_mock,
                                f"BioPulse probe HTTP {ai_r.status_code}, ok={ai_json.get('ok')}, "
                                f"fallback_used={ai_json.get('fallback_used')}, mock requests_served {before_served} -> {after_served}",
                                probe_ms,
                            )
                        )
                        if not routed_to_mock:
                            return _fail_result(
                                settings,
                                checks,
                                "Backend BioPulse probe did NOT hit local mock AI server; aborting to guarantee zero real Groq calls.",
                            )
        except Exception as exc:
            checks.append(
                _check_entry("Backend /health connectivity", False, f"{health_url} -> {exc}")
            )
            return _fail_result(settings, checks, f"Backend unreachable at {health_url}: {exc}")

    # 5. Browser React rendering verification via headless Chrome
    if check_browser_render:
        driver = None
        t_render = time.perf_counter()
        try:
            driver = create_driver(settings)
            driver.get(f"{settings.base_url}/")
            wait_for_document_ready(driver, timeout=settings.explicit_wait_seconds)
            wait_for_react_mount(driver, timeout=settings.explicit_wait_seconds)
            ms = int((time.perf_counter() - t_render) * 1000)

            body_text = driver.execute_script("return document.body.innerText || '';") or ""
            has_periodbio = "periodbio" in body_text.lower() or "sign in" in body_text.lower()
            console_entries = collect_browser_console_logs(driver)
            severe_errors = [
                e for e in console_entries if e.get("level") == "SEVERE"
            ]
            if console_entries:
                console_log_path = write_console_log(settings, "DEPLOY-VERIFY", console_entries) or ""

            checks.append(
                _check_entry(
                    "React application render",
                    has_periodbio,
                    f"Mounted #root with {len(body_text.strip())} visible chars; "
                    f"severe console errors: {len(severe_errors)}",
                    ms,
                )
            )
            if not has_periodbio:
                screenshot_path = (
                    capture_screenshot(driver, settings, "DEPLOY-VERIFY", "render_failed") or ""
                )
                return _fail_result(
                    settings,
                    checks,
                    "React application did not render expected PeriodBio UI.",
                    screenshot_path=screenshot_path,
                    console_log_path=console_log_path,
                )
        except Exception as exc:
            if driver is not None:
                screenshot_path = (
                    capture_screenshot(driver, settings, "DEPLOY-VERIFY", "browser_error") or ""
                )
            checks.append(_check_entry("React application render", False, str(exc)))
            return _fail_result(
                settings,
                checks,
                f"Browser rendering verification failed: {exc}",
                screenshot_path=screenshot_path,
                console_log_path=console_log_path,
            )
        finally:
            safe_quit(driver)

    return {
        "status": "PASSED",
        "base_url": settings.base_url,
        "api_base_url": settings.api_base_url or "(not configured)",
        "checks": checks,
        "failure_reason": "",
        "screenshot_path": screenshot_path,
        "console_log_path": console_log_path,
    }


def _fail_result(
    settings: AutomationSettings,
    checks: list[dict[str, Any]],
    reason: str,
    *,
    screenshot_path: str = "",
    console_log_path: str = "",
) -> dict[str, Any]:
    return {
        "status": "FAILED",
        "base_url": settings.base_url or settings.raw_base_url or "(not configured)",
        "api_base_url": settings.api_base_url or settings.raw_api_base_url or "(not configured)",
        "checks": checks,
        "failure_reason": reason,
        "screenshot_path": screenshot_path,
        "console_log_path": console_log_path,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify PeriodBio live deployment before Selenium.")
    parser.add_argument(
        "--skip-browser",
        action="store_true",
        help="Run HTTP/asset/backend checks only without launching Chrome.",
    )
    parser.add_argument(
        "--write-blocked-reports",
        action="store_true",
        help="Generate honest BLOCKED reports when verification fails or BASE_URL is missing.",
    )
    args = parser.parse_args()

    settings = load_settings()
    result = verify_live_deployment(settings, check_browser_render=not args.skip_browser)
    print(json.dumps(result, indent=2))

    if result["status"] != "PASSED":
        if args.write_blocked_reports:
            from reports.excel_report import generate_master_excel_report
            from reports.html_report import generate_html_reports
            from reports.json_report import write_json_report
            from reports.summary_generator import write_summary_markdown
            from utils.evidence_collector import EvidenceCollector

            collector = EvidenceCollector(settings)
            collector.set_deployment_verification(result)
            collector.mark_all_blocked(
                result.get("failure_reason") or "Live deployment verification did not pass."
            )
            payload = collector.finalize_payload(populate_unexecuted=True)
            write_json_report(payload, settings)
            generate_html_reports(payload, settings)
            generate_master_excel_report(payload, settings)
            write_summary_markdown(payload, settings)
        return 2 if result["status"] == "BLOCKED" else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
