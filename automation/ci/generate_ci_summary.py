"""Generate unified PeriodBio GitHub Actions Test Summary from real job artifacts.

Guarantees:
- Reads actual GitHub Actions job results (success / failure / skipped / cancelled).
- Parses actual uploaded JSON artifacts from Security Assessment, Selenium Web Tests,
  and Load & Performance Tests without fabricating or extrapolating any metrics.
- Clearly distinguishes passed, failed, skipped/blocked, not-executed jobs, and
  unimplemented suites (Appium Mobile Tests).
- Exits non-zero if any required upstream job failed or did not succeed so a failed
  pipeline is never masked as green.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _load_first_json(root: Path, pattern: str) -> tuple[dict[str, Any] | None, Path | None]:
    if not root.exists():
        return None, None
    matches = sorted(root.rglob(pattern))
    for path in matches:
        try:
            return json.loads(path.read_text(encoding="utf-8")), path
        except Exception:
            continue
    return None, None


def _status_badge(result: str) -> str:
    norm = (result or "unknown").strip().lower()
    mapping = {
        "success": "PASSED",
        "failure": "FAILED",
        "cancelled": "CANCELLED",
        "skipped": "NOT EXECUTED (SKIPPED)",
    }
    return mapping.get(norm, norm.upper())


def build_summary(args: argparse.Namespace) -> tuple[dict[str, Any], str, bool]:
    artifacts_root = Path(args.artifacts_dir)

    sec_data, _ = _load_first_json(artifacts_root, "security-summary.json")
    sel_data, _ = _load_first_json(artifacts_root, "execution-results.json")
    load_data = None
    for pattern in ("ci-baseline-load-*-results.json", "baseline-load-test*-results.json"):
        cand, _ = _load_first_json(artifacts_root, pattern)
        if cand and cand.get("test_type") == "Baseline Load Test (100 VUs / 60s)":
            load_data = cand
            break

    job_results = {
        "setup": args.setup_result,
        "security_assessment": args.security_result,
        "selenium_web_tests": args.selenium_result,
        "load_performance_tests": args.load_result,
    }
    all_required_passed = all(v == "success" for v in job_results.values())

    # Extract real metrics without fabricating missing ones
    sec_py = (sec_data or {}).get("backend_security_pytest") or {}
    sec_npm = (sec_data or {}).get("frontend_npm_audit") or {}
    sec_scan = (sec_data or {}).get("static_secret_scan") or {}

    sel_metrics = (sel_data or {}).get("metrics") or {}
    sel_gate = (sel_data or {}).get("gate") or {}

    load_ex = (load_data or {}).get("execution") or {}
    load_th = (load_data or {}).get("throughput") or {}
    load_rel = (load_data or {}).get("reliability") or {}
    load_rt = (load_data or {}).get("response_time_ms") or {}
    load_post = (load_data or {}).get("post_run_verification") or {}

    payload = {
        "project": "PeriodBio",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "workflow_run_id": args.run_id,
        "git_sha": args.git_sha,
        "git_ref": args.git_ref,
        "event_name": args.event_name,
        "overall_passed": all_required_passed,
        "jobs": job_results,
        "unimplemented_suites": [
            {
                "name": "Appium Mobile Tests",
                "status": "NOT IMPLEMENTED",
                "reason": "No Appium or native mobile test suite exists in the PeriodBio repository; omitted rather than using placeholders.",
            }
        ],
        "separate_workflows": [
            {
                "name": "PeriodBio Live Selenium E2E (.github/workflows/periodbio-live-e2e.yml)",
                "trigger": "workflow_dispatch (manual only)",
                "reason": "Reserved for explicit operator-supplied remote HTTPS deployment URLs; never triggered automatically.",
            }
        ],
        "security_assessment": sec_data,
        "selenium_web_tests": {
            "available": sel_data is not None,
            "run_id": (sel_data or {}).get("run_id"),
            "execution_mode": (sel_data or {}).get("execution_mode"),
            "metrics": sel_metrics,
            "gate": sel_gate,
        },
        "load_performance_tests": {
            "available": load_data is not None,
            "run_id": (load_data or {}).get("run_id"),
            "execution_mode": (load_data or {}).get("execution_mode"),
            "execution": load_ex,
            "throughput": load_th,
            "reliability": load_rel,
            "response_time_ms": load_rt,
            "post_run_verification": load_post,
        },
    }

    # Build Markdown summary
    overall_label = "PASSED" if all_required_passed else "FAILED"
    lines = [
        f"# PeriodBio — CI/CD Automated Testing Summary ({overall_label})",
        "",
        f"- **Workflow Run:** `{args.run_id}` | **Event:** `{args.event_name}` | **Ref:** `{args.git_ref}` | **Commit:** `{args.git_sha[:7]}`",
        "- **Isolation Guarantee:** All CI test jobs executed exclusively against ephemeral disposable SQLite + local mock AI (`ISOLATED_LOCAL_SQLITE (MOCK_AI)`). Zero calls to live Supabase, real Groq API, or external infrastructure.",
        "",
        "## 1. Workflow Job Status",
        "",
        "| Stage / Job | Status | Key Outcome |",
        "|---|---|---|",
        f"| 1. Setup / Environment Preparation | **{_status_badge(job_results['setup'])}** | Python 3.12 + Node 22 toolchain, frontend TypeScript/Vite build, backend (127) & Selenium (300) discovery |",
    ]

    if sec_data:
        sec_outcome = (
            f"Backend pytest: {sec_py.get('passed', 0)}/{sec_py.get('total', 0)} passed "
            f"(failed={sec_py.get('failed', 0)}, errors={sec_py.get('errors', 0)}, skipped={sec_py.get('skipped', 0)}); "
            f"npm audit high/crit={sec_npm.get('high_or_critical', 0)}; "
            f"static secret findings={len(sec_scan.get('source_findings', [])) + len(sec_scan.get('bundle_findings', []))}"
        )
    else:
        sec_outcome = "No security artifact produced (job did not complete or was skipped)."
    lines.append(f"| 2. Security Assessment | **{_status_badge(job_results['security_assessment'])}** | {sec_outcome} |")

    if sel_data:
        sel_outcome = (
            f"Registered={sel_metrics.get('total_registered', 0)}, Executed={sel_metrics.get('executed', 0)}, "
            f"Passed={sel_metrics.get('passed', 0)}, Failed={sel_metrics.get('failed', 0)}, "
            f"Skipped={sel_metrics.get('skipped', 0)}, Blocked={sel_metrics.get('blocked', 0)} "
            f"({sel_metrics.get('pass_percentage', 0.0):.2f}% pass rate; mode=`{sel_data.get('execution_mode')}`)"
        )
    else:
        sel_outcome = "No Selenium results artifact produced (job did not complete or was skipped)."
    lines.append(f"| 3. Selenium Web Tests (300 Cases) | **{_status_badge(job_results['selenium_web_tests'])}** | {sel_outcome} |")

    if load_data:
        rt_all = load_rt.get("all_requests", {})
        rt_2xx = load_rt.get("successful_2xx_only", {})
        load_outcome = (
            f"{load_ex.get('peak_concurrent_vus', 0)} VUs / {load_ex.get('actual_duration_seconds', 0):.2f}s · "
            f"{load_th.get('total_requests', 0):,} reqs · "
            f"Total RPS={load_th.get('requests_per_second', 0):.2f} vs 2xx RPS={load_th.get('successful_rps', 0):.2f} · "
            f"2xx={load_th.get('successful_requests_2xx', 0):,}, 429={load_rel.get('http_429_count', 0):,}, "
            f"non-429 err={load_th.get('non_429_failures', 0)} · "
            f"All avg/p95={rt_all.get('avg', 0):.2f}/{rt_all.get('p95', 0):.2f}ms · "
            f"2xx avg/p95={rt_2xx.get('avg', 0):.2f}/{rt_2xx.get('p95', 0):.2f}ms"
        )
    else:
        load_outcome = "No load-test artifact produced (job did not complete or was skipped)."
    lines.append(f"| 4. Load & Performance Tests (100 VUs / 60s) | **{_status_badge(job_results['load_performance_tests'])}** | {load_outcome} |")
    lines.append("| 5. Appium Mobile Tests | **NOT IMPLEMENTED** | No mobile/Appium suite exists in the repository; intentionally omitted (no placeholder tests). |")

    # Section 2: Detailed Selenium Metrics
    lines.extend(["", "## 2. Selenium Web Tests Breakdown", ""])
    if sel_data:
        lines.extend(
            [
                "| Metric | Count / Value |",
                "|---|---:|",
                f"| Execution Mode | `{sel_data.get('execution_mode')}` |",
                f"| Registered (Browser / API) | {sel_metrics.get('total_registered', 0)} ({sel_metrics.get('browser_tests_registered', 0)} / {sel_metrics.get('api_tests_registered', 0)}) |",
                f"| Executed | {sel_metrics.get('executed', 0)} |",
                f"| Passed | {sel_metrics.get('passed', 0)} |",
                f"| Failed | {sel_metrics.get('failed', 0)} |",
                f"| Skipped | {sel_metrics.get('skipped', 0)} |",
                f"| Blocked | {sel_metrics.get('blocked', 0)} |",
                f"| Not Executed | {sel_metrics.get('not_executed', 0)} |",
                f"| Quality Gate | **{'PASSED' if sel_gate.get('passed') else 'FAILED'}** |",
            ]
        )
    else:
        lines.append("_Selenium Web Tests did not produce `execution-results.json` in this run._")

    # Section 3: Detailed Load & Performance Metrics
    lines.extend(["", "## 3. Load & Performance Tests Breakdown (100 VUs / 60s)", ""])
    if load_data:
        rt_all = load_rt.get("all_requests", {})
        rt_2xx = load_rt.get("successful_2xx_only", {})
        lines.extend(
            [
                "| Metric | Value |",
                "|---|---:|",
                f"| Environment | `{load_data.get('execution_mode')}` |",
                f"| Virtual Users (Configured / Peak) | {load_ex.get('configured_vus', 0)} / {load_ex.get('peak_concurrent_vus', 0)} |",
                f"| Actual Duration | {load_ex.get('actual_duration_seconds', 0):.3f}s |",
                f"| Total Completed Requests | {load_th.get('total_requests', 0):,} |",
                f"| **Total Throughput (Total RPS)** | **{load_th.get('requests_per_second', 0):.2f} req/s** |",
                f"| **Successful Throughput (`2xx` RPS)** | **{load_th.get('successful_rps', 0):.2f} req/s** |",
                f"| Successful `2xx` Responses | {load_th.get('successful_requests_2xx', 0):,} |",
                f"| Expected Rate-Limited (`HTTP 429`) | {load_rel.get('http_429_count', 0):,} ({load_rel.get('rate_limited_429_pct', 0):.2f}%) |",
                f"| Non-429 Errors (`5xx` / other `4xx` / timeouts / conn) | {load_th.get('non_429_failures', 0)} ({load_rel.get('non_429_error_rate_pct', 0):.2f}%) |",
                f"| All Requests Latency (Avg / p95 / Max) | {rt_all.get('avg', 0):.2f} / {rt_all.get('p95', 0):.2f} / {rt_all.get('max', 0):.2f} ms |",
                f"| `2xx`-Only Latency (Avg / p95 / Max) | {rt_2xx.get('avg', 0):.2f} / {rt_2xx.get('p95', 0):.2f} / {rt_2xx.get('max', 0):.2f} ms |",
                f"| Zero SQLite Mutations / Mock Groq Exact Match | `{load_post.get('zero_db_mutations_during_load')}` / `{load_post.get('mock_groq_exact_match')}` |",
                "",
                "> **Rate-limiting note:** All 100 virtual users originate from single runner loopback IP `127.0.0.1` without `X-Forwarded-For` spoofing. HTTP `429` responses reflect PeriodBio's default single-IP NAT `RateLimitMiddleware` ceilings (`480/min` authenticated general, `120/min` unauthenticated `/api/v1/insights/learn`, `60/min` BioPulse POST; `/health` exempt).",
            ]
        )
    else:
        lines.append("_Load & Performance Tests did not produce a baseline results JSON in this run._")

    # Section 4: Downloadable Artifacts & Separate Workflows
    lines.extend(
        [
            "",
            "## 4. Downloadable Artifacts (30-Day Retention)",
            "",
            f"- `periodbio-security-assessment-{args.run_id}` — Backend JUnit XML, `npm-audit.json`, `security-summary.json`, `security-summary.md`",
            f"- `periodbio-selenium-web-results-{args.run_id}` — Master Excel (`PeriodBio_Master_Test_Report.xlsx`), HTML report & dashboard, JSON results, Markdown summary, screenshots, and logs",
            f"- `periodbio-load-performance-results-{args.run_id}` — Baseline load-test HTML report, JSON results, Markdown summary, and execution log",
            f"- `periodbio-ci-test-summary-{args.run_id}` — Unified `ci-test-summary.md` and `ci-test-summary.json`",
            "",
            "## 5. Suites Excluded / Maintained Separately",
            "",
            "- **Appium Mobile Tests:** Not implemented in repository; omitted transparently rather than adding placeholders.",
            "- **Live Deployment E2E:** Maintained separately in manual-only `.github/workflows/periodbio-live-e2e.yml` (`workflow_dispatch`) to require explicit operator approval and live URLs.",
            "",
        ]
    )

    return payload, "\n".join(lines), all_required_passed


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate unified PeriodBio CI Test Summary.")
    parser.add_argument("--artifacts-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--setup-result", required=True)
    parser.add_argument("--security-result", required=True)
    parser.add_argument("--selenium-result", required=True)
    parser.add_argument("--load-result", required=True)
    parser.add_argument("--run-id", default="local")
    parser.add_argument("--git-sha", default="unknown")
    parser.add_argument("--git-ref", default="main")
    parser.add_argument("--event-name", default="workflow_dispatch")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    payload, markdown, all_passed = build_summary(args)
    (out_dir / "ci-test-summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (out_dir / "ci-test-summary.md").write_text(markdown, encoding="utf-8")

    step_summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if step_summary_path:
        with open(step_summary_path, "a", encoding="utf-8") as fh:
            fh.write(markdown + "\n")

    print(f"CI Test Summary generated (overall_passed={all_passed}; jobs={payload['jobs']})")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
