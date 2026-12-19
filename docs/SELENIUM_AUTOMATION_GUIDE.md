# PeriodBio Selenium Automation & Reporting Guide

This guide covers local framework execution, manual GitHub Actions execution, environment configuration, report artifacts, and troubleshooting for the isolated Selenium automation framework under `automation/`.

---

## 1. Architecture & Isolation

- **Zero application intrusion:** All Selenium tests, Page Objects, utilities, data files, and report generators are isolated in `automation/`. Existing `frontend/`, `backend/`, `supabase/`, and all 127 backend tests are untouched.
- **Explicit Browser vs API classification:** The 300-case suite consists of **295 genuine Browser (Selenium)** tests and **5 explicitly tagged `API (HTTP)`** backend boundary checks (`AUTHZ-015`–`AUTHZ-019`, marked `@pytest.mark.api_check`). Every API check enforces the same live `BASE_URL` deployment verification gate via `verified_api_base_url`.
- **Live-URL-only safety guard:** `automation/config/settings.py` programmatically rejects empty URLs, `localhost`, `127.0.0.1`, `::1`, `0.0.0.0`, private/loopback IP ranges, `*.local`, and non-HTTP(S) schemes.
- **Test-data safety & serialization:** All mutating tests and BioPulse AI tests are automatically serialized via `pytest.mark.xdist_group("crud_serial")` and clean up created/modified records inside `try...finally` blocks (even when assertions fail).
- **Honest status accounting:** Reports distinguish strictly between `PASS`, `FAIL`, `SKIPPED`, `BLOCKED`, and `NOT EXECUTED`. When a genuine live URL or dedicated test account is unavailable, tests are marked `BLOCKED` (with `0` passed and zero fabricated screenshots).

---

## 2. Environment Variables & Secrets

Copy `automation/.env.example` to `automation/.env` for local runs (never commit `.env`), or configure GitHub Repository Secrets/Variables for manual Actions runs:

| Variable | Storage | Required | Description |
|---|---|---|---|
| `BASE_URL` | Env / Workflow Input / Repo Variable | Yes (for live run) | Approved live PeriodBio frontend HTTPS URL. |
| `API_BASE_URL` | Env / Workflow Input / Repo Variable | Recommended | Approved live PeriodBio FastAPI backend HTTPS URL (used for `/health`, browser CORS 401 checks, and `AUTHZ-015..019` API checks). |
| `TEST_USER_EMAIL` | Secret | Yes (for auth tests) | Dedicated automation test account email (**never** your personal account). |
| `TEST_USER_PASSWORD` | Secret | Yes (for auth tests) | Dedicated automation test account password (automatically redacted from logs/reports). |
| `TEST_USER_SECONDARY_EMAIL` | Secret | Optional | Second dedicated test account for `AUTHZ-020` cross-user isolation (marks `BLOCKED` if omitted). |
| `TEST_USER_SECONDARY_PASSWORD` | Secret | Optional | Password for secondary test account. |
| `BIOPULSE_AI_LIVE_ENABLED` | Env | Optional (`false`) | Explicit operator opt-in confirming the live backend is configured for live BioPulse AI testing (never reads or exposes `GROQ_API_KEY`). |
| `SELENIUM_HEADLESS` | Env | Optional (`true`) | Set `false` locally to watch Chrome interactively. |
| `SELENIUM_WORKERS` | Env | Optional (`1`) | Conservative `pytest-xdist` concurrency (`1`–`2`; mutating & BioPulse tests are serialized via `xdist_group`). |
| `HISTORY_JSON_PATH` | Env | Optional | Path to a previous run's `execution-results.json` to append real historical runs to trends & Excel Sheet 8. |

### Live BioPulse AI Opt-In (`BIOPULSE_AI_LIVE_ENABLED`)

- **Default value (`false`):** Explicit operator confirmation is required before executing the 8 `@pytest.mark.biopulse_ai` tests (`CRUD-032`–`CRUD-035`, `REG-014`–`REG-016`, `REG-033`). The automation suite never inspects, reads, or prints the backend's `GROQ_API_KEY`.
- **Why opt-in is required:** PeriodBio's backend intentionally returns graceful fallback responses (`ok: false`, `fallback_used: true`) when live AI is unconfigured or an upstream error occurs. Requiring explicit `BIOPULSE_AI_LIVE_ENABLED=true` prevents false passes against unconfigured environments and protects live AI rate limits (`15 req/min`).
- **Pre-browser `BLOCKED` behavior:** When `BIOPULSE_AI_LIVE_ENABLED` is `false` (or unset), `pytest_runtest_setup` enforces the deployment gate and raises `BlockedTestError` **before** any module- or function-scoped WebDriver fixture runs, marking all 8 AI tests `BLOCKED` without launching Chrome or signing in.
- **Live AI testing vs. offline fallback / error-handling testing:**
  - **Live AI tests (`-m biopulse_ai`):** Require `BIOPULSE_AI_LIVE_ENABLED=true` and strictly fail if any offline fallback banner (`"Offline fallback active"`), upstream timeout/rate-limit/auth/connection/service error reply, or `ok=false` / `fallback_used=true` flag is returned.
  - **Offline / network error UI tests (`ERR-010`, `ERR-011`):** Intentionally block BioPulse endpoints in Chrome via CDP (`cdp_block_api_urls`) to verify inline error banners and UI recovery without requiring live AI generation.

---

## 3. Local Framework Execution Guide

### Prerequisites
- Python 3.11+
- Google Chrome or Chromium installed (Selenium Manager automatically resolves matching ChromeDriver without committing browser binaries)

### Setup
```bash
cd automation
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Verify Test Discovery (Zero Network Calls)
```bash
cd automation
pytest --collect-only -q
```
Expected: **300 tests collected** across 13 test modules (**295 Browser (Selenium)** + **5 API (HTTP)**).

### Run Pre-Flight Live Deployment Verification
```bash
export BASE_URL="https://your-approved-live-frontend-url"
export API_BASE_URL="https://your-approved-live-backend-url"
python verify_deployment.py
```
If `BASE_URL` is missing, local, or unreachable, add `--write-blocked-reports` to generate an honest `BLOCKED` report set without launching tests against localhost.

### Run Full Live Selenium Suite (300 Tests)
```bash
export BASE_URL="https://your-approved-live-frontend-url"
export API_BASE_URL="https://your-approved-live-backend-url"
export TEST_USER_EMAIL="qa-automation@example.com"
export TEST_USER_PASSWORD="your-dedicated-test-password"

# Sequential (recommended for strict rate-limit safety)
pytest

# Controlled parallel (max 2 workers; mutating & BioPulse tests stay serialized via loadgroup)
pytest -n 2 --dist loadgroup

# Filter by execution type, module, or priority
pytest -m "not api_check"              # 295 Browser (Selenium) tests only
pytest -m api_check                    # 5 API (HTTP) checks only
pytest -m authentication
pytest -m "critical and not biopulse_ai"
```

### Evaluate Quality Gate
```bash
python evaluate_gate.py
```
Fails (exit code `1`) if:
1. Live deployment verification did not pass, OR
2. Zero tests executed, OR
3. Critical-priority failure rate exceeds `5.0%` (`CRITICAL_FAILURE_THRESHOLD_PCT`).

---

## 4. GitHub Actions Execution Guide

The workflow `.github/workflows/periodbio-live-e2e.yml` is intentionally configured with **manual `workflow_dispatch` only** (zero automatic deployments, zero repository visibility changes, zero cloud provisioning).

1. In your private GitHub repository, open **Settings → Secrets and variables → Actions**:
   - Add **Secrets**: `TEST_USER_EMAIL`, `TEST_USER_PASSWORD` (and optionally `TEST_USER_SECONDARY_EMAIL`, `TEST_USER_SECONDARY_PASSWORD`).
   - Optionally add **Variables**: `BASE_URL`, `API_BASE_URL`.
2. Navigate to **Actions → PeriodBio Live Selenium E2E → Run workflow**.
3. Supply `base_url` (and optionally `api_base_url`, `pytest_markers`, `workers`), then click **Run workflow**.
4. Review the **Job Summary** (`# PeriodBio Live Selenium E2E Execution Summary`) and download the 30-day artifact archive `periodbio-selenium-evidence-<run_number>-<run_id>`.

---

## 5. Generated Reports & Evidence Locations

All artifacts are generated from the single structured JSON source (`Test Results/JSON/execution-results.json`):

| Deliverable | Path |
|---|---|
| **Master Excel Workbook (8 Sheets)** | `Test Results/Excel/PeriodBio_Master_Test_Report.xlsx` |
| **Detailed HTML Execution Report** | `Test Results/HTML/execution-report.html` |
| **Executive HTML Dashboard** | `Test Results/HTML/dashboard.html` |
| **Structured JSON Results** | `Test Results/JSON/execution-results.json` |
| **Markdown Summary** | `Test Results/summary.md` |
| **Failure & Diagnostic Screenshots** | `Test Results/Screenshots/` |
| **Execution, Console & Stack Logs** | `Test Results/Logs/` |

---

## 6. Troubleshooting Guide

| Symptom | Cause | Fix |
|---|---|---|
| `BASE_URL targets forbidden local/development host` | `BASE_URL` was set to `localhost`, `127.0.0.1`, `::1`, or a private IP. | Supply an approved remote HTTPS live deployment URL. |
| All 300 tests show `BLOCKED` | `BASE_URL` not configured, live URL unreachable, or `TEST_USER_EMAIL` / `TEST_USER_PASSWORD` unset. | Verify `BASE_URL`, live backend `/health`, and dedicated automation credentials. |
| `429 Too Many Requests` during live run | Too many parallel workers hit PeriodBio's sliding-window rate limits (`120 req/min` general, `15 req/min` BioPulse). | Keep `SELENIUM_WORKERS=1` (or `2` with `--dist loadgroup`). |
| `AUTHZ-020` shows `BLOCKED` while other tests run | Secondary test account (`TEST_USER_SECONDARY_EMAIL` / `PASSWORD`) is not configured. | Add a second dedicated test account to enable cross-user RLS verification. |
| Chrome fails to launch in Linux CI | Missing headless flags or Chrome binary. | Ensure `SELENIUM_HEADLESS=true` and `browser-actions/setup-chrome@v1` (or system `google-chrome`) is installed. |
| Failure screenshots missing | Test failed during setup before WebDriver opened (e.g., `BLOCKED`). | Check `Test Results/Logs/execution_<run_id>.log` and `deployment_verification` in JSON report. |
