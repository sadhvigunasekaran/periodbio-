"""Evaluates PeriodBio CI/CD quality gate strictly from execution-results.json.

Exit codes:
- 0: Deployment verified PASSED, >=1 test executed, and critical failure rate <= threshold (default 5%).
- 1: Gate failed (deployment verification failed, 0 executed, or critical failure rate > threshold).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

AUTOMATION_DIR = Path(__file__).resolve().parent
if str(AUTOMATION_DIR) not in sys.path:
    sys.path.insert(0, str(AUTOMATION_DIR))

from config.settings import load_settings


def main() -> int:
    settings = load_settings()
    results_path = settings.json_dir / "execution-results.json"
    if not results_path.exists():
        print(f"GATE FAILED: Missing results JSON at {results_path}", file=sys.stderr)
        return 1

    payload = json.loads(results_path.read_text(encoding="utf-8"))
    gate = payload.get("gate", {})
    metrics = payload.get("metrics", {})
    print(
        f"Run {payload.get('run_id')} | Registered={metrics.get('total_registered', 0)} | "
        f"Executed={metrics.get('executed', 0)} | Passed={metrics.get('passed', 0)} | "
        f"Failed={metrics.get('failed', 0)} | Skipped={metrics.get('skipped', 0)} | "
        f"Blocked={metrics.get('blocked', 0)} | NotExecuted={metrics.get('not_executed', 0)}"
    )
    if gate.get("passed"):
        print("QUALITY GATE: PASSED")
        return 0

    print("QUALITY GATE: FAILED")
    for reason in gate.get("reasons", []):
        print(f" - {reason}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
