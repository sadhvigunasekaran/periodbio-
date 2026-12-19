"""JSON execution report generator (single structured source of truth)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config.settings import AutomationSettings


def write_json_report(payload: dict[str, Any], settings: AutomationSettings) -> Path:
    """Write Test Results/JSON/execution-results.json cleanly and return its path."""
    settings.json_dir.mkdir(parents=True, exist_ok=True)
    target = settings.json_dir / "execution-results.json"
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


def load_json_report(path: Path) -> dict[str, Any]:
    """Read a previously written execution-results.json report."""
    return json.loads(path.read_text(encoding="utf-8"))
