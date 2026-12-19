"""Runtime environment inspection and secret-safe sanitization utilities."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from typing import Iterable

JWT_PATTERN = re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")
BEARER_PATTERN = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._~+/-]+=*")


def detect_chrome_binary() -> str | None:
    """Locate an installed Chrome/Chromium executable without downloading binaries."""
    env_bin = os.getenv("CHROME_BINARY", "").strip()
    if env_bin and os.path.exists(env_bin):
        return env_bin
    for candidate in (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
    ):
        found = shutil.which(candidate)
        if found:
            return found
    return None


def detect_chrome_version(binary: str | None = None) -> str:
    """Return installed Chrome version string or 'unavailable'."""
    exe = binary or detect_chrome_binary()
    if not exe:
        return "unavailable"
    try:
        res = subprocess.run(
            [exe, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        out = (res.stdout or res.stderr).strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def redact_secrets(text: str, secrets: Iterable[str] = ()) -> str:
    """Mask passwords, JWTs, bearer tokens, and configured secret values."""
    if not text:
        return text
    sanitized = JWT_PATTERN.sub("[REDACTED_JWT]", text)
    sanitized = BEARER_PATTERN.sub(r"\1[REDACTED_TOKEN]", sanitized)
    for secret in secrets:
        if secret and len(secret) >= 4:
            sanitized = sanitized.replace(secret, "[REDACTED_SECRET]")
    return sanitized


def collect_environment_metadata() -> dict[str, str]:
    """Return safe, non-sensitive environment metadata for reports."""
    chrome_bin = detect_chrome_binary()
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "os": f"{platform.system()} {platform.release()}",
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
        "chrome_binary": chrome_bin or "selenium-manager-default",
        "chrome_version": detect_chrome_version(chrome_bin),
        "ci": "true" if os.getenv("GITHUB_ACTIONS") == "true" else "false",
        "github_repository": os.getenv("GITHUB_REPOSITORY", ""),
        "github_sha": os.getenv("GITHUB_SHA", "")[:12],
        "github_ref": os.getenv("GITHUB_REF_NAME", ""),
    }
