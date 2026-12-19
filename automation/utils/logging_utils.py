"""Structured Python logging, browser console log storage, and stack-trace persistence."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from config.environment import redact_secrets
from config.settings import AutomationSettings


class SecretRedactingFilter(logging.Filter):
    """Automatically scrub passwords, tokens, and JWTs from every log record."""

    def __init__(self, secrets: Iterable[str]) -> None:
        super().__init__()
        self._secrets = list(secrets)

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg, self._secrets)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(a, self._secrets) if isinstance(a, str) else a
                    for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_secrets(v, self._secrets) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def configure_run_logger(settings: AutomationSettings) -> tuple[logging.Logger, Path]:
    """Configure file + stream logger in Test Results/Logs/ with secret redaction."""
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = settings.logs_dir / f"execution_{settings.run_id}.log"

    logger = logging.getLogger("periodbio.automation")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    redactor = SecretRedactingFilter(settings.secret_values())
    formatter = logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redactor)
    logger.addHandler(file_handler)

    return logger, log_path


def write_console_log(
    settings: AutomationSettings,
    test_id: str,
    entries: list[dict[str, Any]],
) -> str | None:
    """Persist sanitized browser console log entries for a test."""
    if not entries:
        return None
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    secrets = settings.secret_values()
    sanitized = [
        {
            **entry,
            "message": redact_secrets(str(entry.get("message", "")), secrets),
        }
        for entry in entries
    ]
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    target = settings.logs_dir / f"{test_id}_console_{ts}.json"
    target.write_text(json.dumps(sanitized, indent=2), encoding="utf-8")
    return str(target)


def write_stack_trace(
    settings: AutomationSettings,
    test_id: str,
    traceback_text: str,
) -> str | None:
    """Persist sanitized Python stack trace for failed tests."""
    if not traceback_text:
        return None
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    sanitized = redact_secrets(traceback_text, settings.secret_values())
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    target = settings.logs_dir / f"{test_id}_traceback_{ts}.txt"
    target.write_text(sanitized, encoding="utf-8")
    return str(target)
