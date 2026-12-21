"""CI Security Assessment aggregator and static hygiene checker for PeriodBio.

Safely runs non-destructive static checks and aggregates:
1. Existing backend security, auth, isolation, rate-limiting & hardening pytest suite (JUnit XML)
2. Frontend dependency audit (npm audit --json)
3. Static secret & frontend bundle hygiene checks (ensures no backend-only secrets leak)

Writes structured JSON and Markdown reports for GitHub Actions artifacts and Test Summary.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]

# Patterns that must never appear as real credentials in source code or built frontend assets
SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Groq API Key Literal", re.compile(r"gsk_[A-Za-z0-9]{20,}")),
    ("Supabase Service-Role Secret Literal", re.compile(r"sb_secret_[A-Za-z0-9_-]{16,}")),
    ("Hardcoded Private Key Block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    (
        "Hardcoded Secret Assignment",
        re.compile(
            r"""(?:SUPABASE_SERVICE_ROLE_KEY|GROQ_API_KEY|SUPABASE_JWT_SECRET)\s*=\s*["'](?!your_|paste|mock|test|isolated|ci-)[A-Za-z0-9._-]{24,}["']""",
            re.IGNORECASE,
        ),
    ),
]

BUNDLE_FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Groq API Key in Frontend Bundle", re.compile(r"gsk_[A-Za-z0-9]{16,}")),
    ("Supabase Service-Role Key in Frontend Bundle", re.compile(r"sb_secret_[A-Za-z0-9_-]{12,}")),
    ("Backend GROQ_API_KEY Env Var in Frontend Bundle", re.compile(r"GROQ_API_KEY")),
    ("Backend SUPABASE_SERVICE_ROLE_KEY in Frontend Bundle", re.compile(r"SUPABASE_SERVICE_ROLE_KEY")),
]

SOURCE_SCAN_DIRS = [
    REPO_ROOT / "frontend" / "src",
    REPO_ROOT / "backend" / "app",
    REPO_ROOT / "automation",
]
SCAN_EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".jsx", ".json", ".yml", ".yaml", ".env"}
SKIP_DIR_NAMES = {"node_modules", ".venv", "__pycache__", ".pytest_cache", "screenshots", "logs", "drivers"}


def parse_junit_xml(junit_path: Path) -> dict[str, Any]:
    if not junit_path.exists():
        return {
            "available": False,
            "total": 0,
            "passed": 0,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "duration_seconds": 0.0,
            "suites": [],
            "failures": [],
        }

    tree = ET.parse(junit_path)
    root = tree.getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))

    total = 0
    failed = 0
    errors = 0
    skipped = 0
    duration = 0.0
    failure_details: list[dict[str, str]] = []
    module_counts: dict[str, dict[str, int]] = {}

    for suite in suites:
        duration += float(suite.attrib.get("time", "0") or 0)
        for tc in suite.findall("testcase"):
            total += 1
            cls_name = tc.attrib.get("classname", "unknown")
            mod = cls_name.split(".")[0] if cls_name else "unknown"
            bucket = module_counts.setdefault(mod, {"total": 0, "passed": 0, "failed": 0, "skipped": 0})
            bucket["total"] += 1

            fail_el = tc.find("failure")
            err_el = tc.find("error")
            skip_el = tc.find("skipped")
            if fail_el is not None:
                failed += 1
                bucket["failed"] += 1
                failure_details.append(
                    {
                        "test": f"{cls_name}::{tc.attrib.get('name', '')}",
                        "type": "failure",
                        "message": (fail_el.attrib.get("message") or "")[:240],
                    }
                )
            elif err_el is not None:
                errors += 1
                bucket["failed"] += 1
                failure_details.append(
                    {
                        "test": f"{cls_name}::{tc.attrib.get('name', '')}",
                        "type": "error",
                        "message": (err_el.attrib.get("message") or "")[:240],
                    }
                )
            elif skip_el is not None:
                skipped += 1
                bucket["skipped"] += 1
            else:
                bucket["passed"] += 1

    passed = max(0, total - failed - errors - skipped)
    return {
        "available": True,
        "total": total,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "duration_seconds": round(duration, 2),
        "modules": module_counts,
        "failures": failure_details[:20],
    }


def parse_npm_audit(audit_path: Path) -> dict[str, Any]:
    if not audit_path.exists():
        return {"available": False, "error": "npm audit JSON file not found", "vulnerabilities": {}, "high_or_critical": 0, "total": 0}
    try:
        raw = json.loads(audit_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"available": False, "error": str(exc), "vulnerabilities": {}, "high_or_critical": 0, "total": 0}

    if not isinstance(raw, dict):
        return {"available": False, "error": "Unexpected non-object npm audit JSON payload", "vulnerabilities": {}, "high_or_critical": 0, "total": 0}
    if "error" in raw:
        err_obj = raw.get("error")
        err_msg = err_obj.get("summary") or err_obj.get("code") if isinstance(err_obj, dict) else str(err_obj)
        return {"available": False, "error": f"npm audit error: {err_msg}", "vulnerabilities": {}, "high_or_critical": 0, "total": 0}

    metadata = raw.get("metadata")
    meta_vulns = metadata.get("vulnerabilities") if isinstance(metadata, dict) else None
    if not isinstance(meta_vulns, dict):
        return {
            "available": False,
            "error": "Missing metadata.vulnerabilities in npm audit output",
            "vulnerabilities": {},
            "high_or_critical": 0,
            "total": 0,
        }

    high = int(meta_vulns.get("high", 0) or 0)
    critical = int(meta_vulns.get("critical", 0) or 0)
    moderate = int(meta_vulns.get("moderate", 0) or 0)
    low = int(meta_vulns.get("low", 0) or 0)
    info = int(meta_vulns.get("info", 0) or 0)
    total = int(meta_vulns.get("total", high + critical + moderate + low + info) or 0)
    return {
        "available": True,
        "vulnerabilities": {
            "critical": critical,
            "high": high,
            "moderate": moderate,
            "low": low,
            "info": info,
        },
        "high_or_critical": high + critical,
        "total": total,
    }


def run_static_secret_scan(frontend_dist: Path) -> dict[str, Any]:
    source_findings: list[dict[str, str]] = []
    files_scanned = 0

    for base in SOURCE_SCAN_DIRS:
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_DIR_NAMES for part in path.parts):
                continue
            if path.suffix.lower() not in SCAN_EXTENSIONS:
                continue
            files_scanned += 1
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            rel = str(path.relative_to(REPO_ROOT))
            for label, rx in SECRET_PATTERNS:
                if rx.search(content):
                    source_findings.append({"file": rel, "category": label})

    bundle_findings: list[dict[str, str]] = []
    bundle_files_scanned = 0
    resolved_dist = frontend_dist.resolve()
    if resolved_dist.exists():
        for path in resolved_dist.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in {".js", ".css", ".html"}:
                continue
            bundle_files_scanned += 1
            content = path.read_text(encoding="utf-8", errors="ignore")
            try:
                rel = str(path.resolve().relative_to(REPO_ROOT))
            except ValueError:
                rel = str(path)
            for label, rx in BUNDLE_FORBIDDEN_PATTERNS:
                if rx.search(content):
                    bundle_findings.append({"file": rel, "category": label})

    return {
        "passed": len(source_findings) == 0 and len(bundle_findings) == 0,
        "source_files_scanned": files_scanned,
        "bundle_files_scanned": bundle_files_scanned,
        "source_findings": source_findings,
        "bundle_findings": bundle_findings,
    }


def render_markdown(summary: dict[str, Any]) -> str:
    py = summary["backend_security_pytest"]
    npm = summary["frontend_npm_audit"]
    scan = summary["static_secret_scan"]
    vulns = npm.get("vulnerabilities", {})

    lines = [
        "# PeriodBio — CI Security Assessment Summary",
        "",
        f"- **Timestamp (UTC):** `{summary['timestamp_utc']}`",
        f"- **Overall Status:** **{'PASSED' if summary['passed'] else 'FAILED'}**",
        f"- **Scope:** Non-destructive backend security/hardening tests, frontend dependency audit, and static secret/bundle hygiene scan (zero external or live targets).",
        "",
        "## 1. Backend Security, Auth, Isolation & Hardening Suite (`backend/tests/`)",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Total Tests | {py['total']} |",
        f"| Passed | {py['passed']} |",
        f"| Failed | {py['failed']} |",
        f"| Errors | {py['errors']} |",
        f"| Skipped | {py['skipped']} |",
        f"| Duration | {py['duration_seconds']:.2f}s |",
        "",
        "## 2. Frontend Dependency Audit (`npm audit --audit-level=high`)",
        "",
        "| Severity | Count |",
        "|---|---:|",
        f"| Critical | {vulns.get('critical', 0)} |",
        f"| High | {vulns.get('high', 0)} |",
        f"| Moderate | {vulns.get('moderate', 0)} |",
        f"| Low | {vulns.get('low', 0)} |",
        f"| **Total Vulnerabilities** | **{npm.get('total', 0)}** |",
        "",
        "## 3. Static Secret & Production Bundle Hygiene Scan",
        "",
        f"- **Source files scanned:** {scan['source_files_scanned']}",
        f"- **Frontend bundle assets scanned:** {scan['bundle_files_scanned']}",
        f"- **Source secret findings:** {len(scan['source_findings'])}",
        f"- **Bundle secret findings:** {len(scan['bundle_findings'])}",
        f"- **Status:** **{'PASSED' if scan['passed'] else 'FAILED'}**",
    ]
    if py["failures"]:
        lines.extend(["", "## Failure Details", ""])
        for f in py["failures"]:
            lines.append(f"- `{f['test']}` ({f['type']}): {f['message']}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run PeriodBio CI static security scan & aggregate security results.")
    parser.add_argument("--junit-xml", required=True, help="Path to backend pytest JUnit XML.")
    parser.add_argument("--npm-audit-json", required=True, help="Path to npm audit JSON output.")
    parser.add_argument("--frontend-dist", default=str(REPO_ROOT / "frontend" / "dist"))
    parser.add_argument("--output-dir", required=True, help="Directory to write security-summary.json & .md.")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    py_res = parse_junit_xml(Path(args.junit_xml))
    npm_res = parse_npm_audit(Path(args.npm_audit_json))
    scan_res = run_static_secret_scan(Path(args.frontend_dist))

    backend_ok = py_res["available"] and py_res["total"] > 0 and py_res["failed"] == 0 and py_res["errors"] == 0
    npm_ok = npm_res["available"] and npm_res["high_or_critical"] == 0
    overall_ok = backend_ok and npm_ok and scan_res["passed"]

    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "passed": overall_ok,
        "checks": {
            "backend_security_pytest_passed": backend_ok,
            "frontend_npm_audit_high_clean": npm_ok,
            "static_secret_scan_passed": scan_res["passed"],
        },
        "backend_security_pytest": py_res,
        "frontend_npm_audit": npm_res,
        "static_secret_scan": scan_res,
    }

    json_path = out_dir / "security-summary.json"
    md_path = out_dir / "security-summary.md"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(summary), encoding="utf-8")

    print(
        f"Security Assessment: passed={overall_ok} | "
        f"backend_pytest={py_res['passed']}/{py_res['total']} (failed={py_res['failed']}, errors={py_res['errors']}, skipped={py_res['skipped']}) | "
        f"npm_high_crit={npm_res['high_or_critical']} | "
        f"static_findings={len(scan_res['source_findings']) + len(scan_res['bundle_findings'])}"
    )
    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
