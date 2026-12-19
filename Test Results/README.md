# PeriodBio Selenium E2E Test Reports & Verification Evidence

This directory contains the final execution reports for the 300-case PeriodBio Selenium automation suite.

## Final Verified Execution (`RUN-20261219-172914`)

- **Execution Mode:** `ISOLATED_LOCAL_SQLITE (MOCK_AI)` (disposable SQLite backend + loopback-only mock Groq AI server; zero real Supabase or Groq calls)
- **Registered Cases:** 300 (`295` Browser Selenium + `5` gated HTTP API checks)
- **Results:** **300 Executed | 300 Passed (100.0%) | 0 Failed | 0 Skipped | 0 Blocked**
- **Quality Gate:** **PASSED** (`0.00%` critical failure rate vs. `5.0%` threshold)

## Final Reports

| Deliverable | Path |
|---|---|
| Master Excel Workbook (8 Sheets) | [PeriodBio_Master_Test_Report.xlsx](Excel/PeriodBio_Master_Test_Report.xlsx) |
| Detailed HTML Execution Report | [execution-report.html](HTML/execution-report.html) |
| Executive HTML Dashboard | [dashboard.html](HTML/dashboard.html) |
| Structured JSON Source | [execution-results.json](JSON/execution-results.json) |
| Markdown Execution Summary | [summary.md](summary.md) |

## Verified Run Progression (Excel Sheet 8 — Historical Results)

| Run ID | Passed | Failed | Notes |
|---|---:|---:|---|
| `RUN-20261219-153954` | 289 | 11 | Baseline isolated execution (10 automation fixes + 1 genuine app bug `SESS-009`) |
| `RUN-20261219-160030` | 298 | 2 | Post-Stage 10 fixes (`FORM-029` heading case + `SESS-009`) |
| `RUN-20261219-161053` | 299 | 1 | Post-`FORM-029` fix (`SESS-009` bfcache bug isolated) |
| `RUN-20261219-172914` | 300 | 0 | Post-`AuthContext.tsx` `pageshow` bfcache remediation (`SESS-009` unchanged) |

## Curated Supporting Evidence

- **Final preflight console log:** [DEPLOY-VERIFY_console_20261219_172916.json](Logs/DEPLOY-VERIFY_console_20261219_172916.json)
- **Pre-fix `SESS-009` bfcache reproduction evidence (`RUN-20261219-161053`):**
  - Screenshot: [SESS-009_failure_20261219_161744_216.png](Screenshots/SESS-009_failure_20261219_161744_216.png)
  - Traceback: [SESS-009_traceback_20261219_161744.txt](Logs/SESS-009_traceback_20261219_161744.txt)
  - Console log: [SESS-009_console_20261219_161744.json](Logs/SESS-009_console_20261219_161744.json)
