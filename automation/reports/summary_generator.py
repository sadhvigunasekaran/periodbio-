"""GitHub Actions Step Summary & Markdown summary generator with pass/fail gate logic."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from config.settings import AutomationSettings


def render_summary_markdown(payload: dict[str, Any]) -> str:
    """Render `# PeriodBio Live Selenium E2E Execution Summary` from actual execution JSON."""
    metrics = payload.get("metrics", {})
    dv = payload.get("deployment_verification", {})
    gate = payload.get("gate", {})
    modules = payload.get("modules", [])
    defects = payload.get("defects", [])

    deploy_status = dv.get("status", "NOT_RUN")
    build_status = os.getenv("BUILD_STATUS", "N/A (automation-only run)")
    gate_label = "PASSED" if gate.get("passed") else "FAILED"

    lines = [
        "# PeriodBio Live Selenium E2E Execution Summary",
        "",
        "## Execution Overview",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| **Execution Mode** | `{payload.get('execution_mode', 'LIVE_DEPLOYMENT')}` |",
        f"| **Run ID** | `{payload.get('run_id', '')}` |",
        f"| **Target URL** | `{payload.get('deployment_url', '(not configured)')}` |",
        f"| **Execution Date (UTC)** | `{payload.get('execution_timestamp_utc', '')}` |",
        f"| **Build Status** | `{build_status}` |",
        f"| **Deployment Verification** | `{deploy_status}` |",
        f"| **Quality Gate** | **{gate_label}** |",
        f"| **Execution Duration** | `{payload.get('execution_duration_seconds', 0):.2f}s` |",
        "",
        "## Test Metrics (Calculated Independently from Actual Execution)",
        "",
        "| Metric | Count / Value |",
        "|---|---:|",
        f"| Total Registered Test Cases | {metrics.get('total_registered', 0)} |",
        f"| Browser (Selenium) Tests | {metrics.get('browser_tests_registered', 0)} |",
        f"| API (HTTP) Checks | {metrics.get('api_tests_registered', 0)} |",
        f"| Executed Tests | {metrics.get('executed', 0)} |",
        f"| Passed Tests | {metrics.get('passed', 0)} |",
        f"| Failed Tests | {metrics.get('failed', 0)} |",
        f"| Skipped Tests | {metrics.get('skipped', 0)} |",
        f"| Blocked Tests | {metrics.get('blocked', 0)} |",
        f"| Not Executed Tests | {metrics.get('not_executed', 0)} |",
        f"| Pass Percentage (of Executed) | {metrics.get('pass_percentage', 0):.2f}% |",
        f"| Critical Failure Rate | {metrics.get('critical_failure_percentage', 0):.2f}% (threshold: {metrics.get('critical_failure_threshold_pct', 5.0):.1f}%) |",
        "",
    ]

    if gate.get("reasons"):
        lines.append("## Gate / Blocking Notes")
        lines.append("")
        for reason in gate["reasons"]:
            lines.append(f"- {reason}")
        lines.append("")

    lines.extend(
        [
            "## Module-Wise Pass Rates",
            "",
            "| Module | Registered | Executed | Passed | Failed | Skipped | Blocked | Not Executed | Pass Rate |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for m in modules:
        lines.append(
            f"| {m['module']} | {m['registered']} | {m['executed']} | {m['passed']} | "
            f"{m['failed']} | {m['skipped']} | {m['blocked']} | {m['not_executed']} | {m['pass_rate_pct']:.1f}% |"
        )

    lines.extend(["", "## Top Failure Details", ""])
    if defects:
        lines.append("| Defect ID | Test ID | Module | Severity | Failure Reason |")
        lines.append("|---|---|---|---|---|")
        for d in defects[:15]:
            reason_clean = str(d.get("failure_reason", "")).replace("\n", " ").replace("|", "/")[:180]
            lines.append(
                f"| {d['defect_id']} | `{d['related_test_id']}` | {d['module']} | {d['severity']} | {reason_clean} |"
            )
    else:
        lines.append("_No execution failures recorded in this run._")

    lines.extend(
        [
            "",
            "## Generated Artifacts",
            "",
            "- Master Excel Workbook: `Test Results/Excel/PeriodBio_Master_Test_Report.xlsx`",
            "- HTML Execution Report: `Test Results/HTML/execution-report.html`",
            "- HTML Executive Dashboard: `Test Results/HTML/dashboard.html`",
            "- JSON Execution Results: `Test Results/JSON/execution-results.json`",
            "- Markdown Summary: `Test Results/summary.md`",
            "- Screenshots: `Test Results/Screenshots/`",
            "- Logs: `Test Results/Logs/`",
            "",
        ]
    )
    return "\n".join(lines)


def write_summary_markdown(payload: dict[str, Any], settings: AutomationSettings) -> Path:
    """Write Test Results/summary.md and append to GITHUB_STEP_SUMMARY when in GitHub Actions."""
    settings.report_root.mkdir(parents=True, exist_ok=True)
    md = render_summary_markdown(payload)
    target = settings.report_root / "summary.md"
    target.write_text(md, encoding="utf-8")

    gh_summary = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if gh_summary:
        with open(gh_summary, "a", encoding="utf-8") as fh:
            fh.write(md + "\n")
    return target
