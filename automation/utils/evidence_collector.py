"""Execution evidence collector producing the canonical structured results model.

Distinguishes strictly between:
- PASS
- FAIL
- SKIPPED
- BLOCKED
- NOT EXECUTED

Never inflates passed counts or fabricates evidence.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from config.environment import collect_environment_metadata, redact_secrets
from config.settings import AutomationSettings
from utils.registry import REGISTRY, TestCaseDefinition, discover_all_registered_tests

ExecutionStatus = Literal["PASS", "FAIL", "SKIPPED", "BLOCKED", "NOT EXECUTED"]


@dataclass
class TestExecutionRecord:
    """Single test execution outcome linked to its central registry metadata."""

    test_id: str
    module: str
    test_name: str
    priority: str
    preconditions: str
    test_steps: str
    expected_result: str
    actual_result: str
    status: ExecutionStatus
    test_type: str = "Browser (Selenium)"
    execution_duration_seconds: float = 0.0
    failure_reason: str = ""
    screenshot_path: str = ""
    console_log_path: str = ""
    stack_trace_path: str = ""
    retry_attempts: int = 0
    retry_notes: list[str] = field(default_factory=list)
    timestamp_utc: str = ""
    pytest_nodeid: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DefectRecord:
    """Defect summary entry derived exclusively from genuine FAIL results."""

    defect_id: str
    related_test_id: str
    module: str
    severity: str
    description: str
    failure_reason: str
    evidence: str
    status: str = "Open"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _priority_to_severity(priority: str) -> str:
    return {
        "Critical": "S1 - Critical",
        "High": "S2 - Major",
        "Medium": "S3 - Moderate",
        "Low": "S4 - Minor",
    }.get(priority, "S3 - Moderate")


class EvidenceCollector:
    """Aggregates deployment checks, per-test outcomes, defects, metrics, and real history."""

    def __init__(self, settings: AutomationSettings) -> None:
        self.settings = settings
        self.started_at = datetime.now(timezone.utc)
        self.finished_at: datetime | None = None
        self.deployment_verification: dict[str, Any] = {
            "status": "NOT_RUN",
            "base_url": settings.base_url or settings.raw_base_url or "(not configured)",
            "api_base_url": settings.api_base_url or settings.raw_api_base_url or "(not configured)",
            "checks": [],
            "failure_reason": settings.base_url_error or "",
            "screenshot_path": "",
        }
        self._records: dict[str, TestExecutionRecord] = {}
        self._secrets = settings.secret_values()

    def set_deployment_verification(self, result: dict[str, Any]) -> None:
        self.deployment_verification = result

    def record_result(
        self,
        definition: TestCaseDefinition,
        *,
        status: ExecutionStatus,
        actual_result: str,
        duration_seconds: float = 0.0,
        failure_reason: str = "",
        screenshot_path: str = "",
        console_log_path: str = "",
        stack_trace_path: str = "",
        retry_attempts: int = 0,
        retry_notes: list[str] | None = None,
        pytest_nodeid: str = "",
    ) -> None:
        self._records[definition.test_id] = TestExecutionRecord(
            test_id=definition.test_id,
            module=definition.module,
            test_name=definition.name,
            priority=definition.priority,
            preconditions=definition.preconditions,
            test_steps=definition.steps_formatted(),
            expected_result=definition.expected_result,
            actual_result=redact_secrets(actual_result, self._secrets),
            status=status,
            test_type=definition.test_type,
            execution_duration_seconds=round(max(0.0, float(duration_seconds)), 3),
            failure_reason=redact_secrets(failure_reason, self._secrets),
            screenshot_path=screenshot_path,
            console_log_path=console_log_path,
            stack_trace_path=stack_trace_path,
            retry_attempts=retry_attempts,
            retry_notes=[redact_secrets(n, self._secrets) for n in (retry_notes or [])],
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            pytest_nodeid=pytest_nodeid,
        )

    def mark_all_blocked(self, reason: str) -> None:
        """Mark every registered test case BLOCKED when live execution cannot proceed."""
        cases = discover_all_registered_tests()
        clean_reason = redact_secrets(reason, self._secrets)
        for case in cases:
            if case.test_id not in self._records:
                self.record_result(
                    case,
                    status="BLOCKED",
                    actual_result=f"Execution blocked: {clean_reason}",
                    duration_seconds=0.0,
                    failure_reason=clean_reason,
                )

    def finalize_payload(self, *, populate_unexecuted: bool = True) -> dict[str, Any]:
        """Build the complete structured report dictionary used by JSON/HTML/Excel/Summary."""
        self.finished_at = datetime.now(timezone.utc)
        all_defs = discover_all_registered_tests() if populate_unexecuted else REGISTRY.all_cases()

        ordered_records: list[TestExecutionRecord] = []
        for definition in all_defs:
            rec = self._records.get(definition.test_id)
            if rec is None:
                rec = TestExecutionRecord(
                    test_id=definition.test_id,
                    module=definition.module,
                    test_name=definition.name,
                    priority=definition.priority,
                    preconditions=definition.preconditions,
                    test_steps=definition.steps_formatted(),
                    expected_result=definition.expected_result,
                    actual_result="Not selected or not executed in this run.",
                    status="NOT EXECUTED",
                    test_type=definition.test_type,
                    execution_duration_seconds=0.0,
                    failure_reason="",
                    timestamp_utc="",
                )
            ordered_records.append(rec)

        total_registered = len(ordered_records)
        browser_registered = sum(1 for r in ordered_records if r.test_type == "Browser (Selenium)")
        api_registered = sum(1 for r in ordered_records if r.test_type == "API (HTTP)")
        passed = sum(1 for r in ordered_records if r.status == "PASS")
        failed = sum(1 for r in ordered_records if r.status == "FAIL")
        skipped = sum(1 for r in ordered_records if r.status == "SKIPPED")
        blocked = sum(1 for r in ordered_records if r.status == "BLOCKED")
        not_executed = sum(1 for r in ordered_records if r.status == "NOT EXECUTED")
        executed = passed + failed

        pass_pct = round((passed / executed) * 100.0, 2) if executed > 0 else 0.0
        fail_pct = round((failed / executed) * 100.0, 2) if executed > 0 else 0.0
        total_duration = round(
            sum(r.execution_duration_seconds for r in ordered_records),
            3,
        )
        wall_duration = round((self.finished_at - self.started_at).total_seconds(), 3)

        # Module-wise metrics
        module_summary: dict[str, dict[str, Any]] = {}
        for rec in ordered_records:
            bucket = module_summary.setdefault(
                rec.module,
                {
                    "module": rec.module,
                    "registered": 0,
                    "executed": 0,
                    "passed": 0,
                    "failed": 0,
                    "skipped": 0,
                    "blocked": 0,
                    "not_executed": 0,
                    "pass_rate_pct": 0.0,
                    "duration_seconds": 0.0,
                },
            )
            bucket["registered"] += 1
            bucket["duration_seconds"] = round(
                bucket["duration_seconds"] + rec.execution_duration_seconds, 3
            )
            if rec.status == "PASS":
                bucket["passed"] += 1
                bucket["executed"] += 1
            elif rec.status == "FAIL":
                bucket["failed"] += 1
                bucket["executed"] += 1
            elif rec.status == "SKIPPED":
                bucket["skipped"] += 1
            elif rec.status == "BLOCKED":
                bucket["blocked"] += 1
            else:
                bucket["not_executed"] += 1

        for bucket in module_summary.values():
            ex = bucket["executed"]
            bucket["pass_rate_pct"] = round((bucket["passed"] / ex) * 100.0, 2) if ex > 0 else 0.0

        # Priority-wise metrics
        priority_order = ["Critical", "High", "Medium", "Low"]
        priority_summary: dict[str, dict[str, Any]] = {
            p: {
                "priority": p,
                "registered": 0,
                "executed": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "blocked": 0,
                "not_executed": 0,
                "pass_rate_pct": 0.0,
                "fail_rate_pct": 0.0,
            }
            for p in priority_order
        }
        for rec in ordered_records:
            pb = priority_summary.setdefault(
                rec.priority,
                {
                    "priority": rec.priority,
                    "registered": 0,
                    "executed": 0,
                    "passed": 0,
                    "failed": 0,
                    "skipped": 0,
                    "blocked": 0,
                    "not_executed": 0,
                    "pass_rate_pct": 0.0,
                    "fail_rate_pct": 0.0,
                },
            )
            pb["registered"] += 1
            if rec.status == "PASS":
                pb["passed"] += 1
                pb["executed"] += 1
            elif rec.status == "FAIL":
                pb["failed"] += 1
                pb["executed"] += 1
            elif rec.status == "SKIPPED":
                pb["skipped"] += 1
            elif rec.status == "BLOCKED":
                pb["blocked"] += 1
            else:
                pb["not_executed"] += 1

        for pb in priority_summary.values():
            ex = pb["executed"]
            pb["pass_rate_pct"] = round((pb["passed"] / ex) * 100.0, 2) if ex > 0 else 0.0
            pb["fail_rate_pct"] = round((pb["failed"] / ex) * 100.0, 2) if ex > 0 else 0.0

        # Defects derived strictly from actual failures
        defects: list[dict[str, Any]] = []
        for idx, rec in enumerate((r for r in ordered_records if r.status == "FAIL"), start=1):
            evidence_parts = [
                p
                for p in (rec.screenshot_path, rec.stack_trace_path, rec.console_log_path)
                if p
            ]
            defects.append(
                DefectRecord(
                    defect_id=f"DEF-{idx:03d}",
                    related_test_id=rec.test_id,
                    module=rec.module,
                    severity=_priority_to_severity(rec.priority),
                    description=f"[{rec.module}] {rec.test_name}",
                    failure_reason=rec.failure_reason or rec.actual_result,
                    evidence=" | ".join(evidence_parts) if evidence_parts else "See execution log",
                ).to_dict()
            )

        # Load real historical entries if supplied (never fabricate history)
        historical_runs = self._load_real_history()
        current_history_entry = {
            "run_id": self.settings.run_id,
            "timestamp_utc": self.finished_at.isoformat(),
            "execution_mode": self.settings.execution_mode,
            "deployment_url": self.settings.base_url or "(not configured)",
            "deployment_status": self.deployment_verification.get("status", "NOT_RUN"),
            "total_registered": total_registered,
            "executed": executed,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "blocked": blocked,
            "not_executed": not_executed,
            "pass_percentage": pass_pct,
            "duration_seconds": total_duration,
        }
        if not any(h.get("run_id") == self.settings.run_id for h in historical_runs):
            historical_runs.append(current_history_entry)

        # Gate evaluation (Section 16 Pass/Fail Logic)
        crit = priority_summary["Critical"]
        critical_fail_pct = crit["fail_rate_pct"]
        deploy_status = self.deployment_verification.get("status", "NOT_RUN")
        gate_passed = True
        gate_reasons: list[str] = []

        if deploy_status != "PASSED":
            gate_passed = False
            gate_reasons.append(f"Deployment verification status is {deploy_status}.")
        if executed == 0:
            gate_passed = False
            gate_reasons.append("Zero tests were executed against a live deployment.")
        if crit["executed"] > 0 and critical_fail_pct > self.settings.critical_failure_threshold_pct:
            gate_passed = False
            gate_reasons.append(
                f"Critical-priority failure rate ({critical_fail_pct:.2f}%) exceeded "
                f"threshold ({self.settings.critical_failure_threshold_pct:.2f}%)."
            )

        return {
            "project": "PeriodBio",
            "execution_mode": self.settings.execution_mode,
            "run_id": self.settings.run_id,
            "deployment_url": self.settings.base_url or "(not configured)",
            "api_base_url": self.settings.api_base_url or "(not configured)",
            "mock_ai_url": self.settings.mock_ai_url or "(none)",
            "execution_timestamp_utc": self.finished_at.isoformat(),
            "started_at_utc": self.started_at.isoformat(),
            "wall_duration_seconds": wall_duration,
            "execution_duration_seconds": total_duration,
            "environment": collect_environment_metadata(),
            "deployment_verification": self.deployment_verification,
            "metrics": {
                "total_registered": total_registered,
                "browser_tests_registered": browser_registered,
                "api_tests_registered": api_registered,
                "executed": executed,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "blocked": blocked,
                "not_executed": not_executed,
                "pass_percentage": pass_pct,
                "failure_percentage": fail_pct,
                "critical_failure_percentage": critical_fail_pct,
                "critical_failure_threshold_pct": self.settings.critical_failure_threshold_pct,
            },
            "gate": {
                "passed": gate_passed,
                "reasons": gate_reasons,
            },
            "modules": list(module_summary.values()),
            "priorities": [priority_summary[p] for p in priority_order],
            "defects": defects,
            "tests": [r.to_dict() for r in ordered_records],
            "historical_results": historical_runs,
        }

    def _load_real_history(self) -> list[dict[str, Any]]:
        path: Path | None = self.settings.history_json_path
        if not path or not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("historical_results"), list):
                return list(data["historical_results"])
            if isinstance(data, list):
                return list(data)
        except Exception:
            return []
        return []
