"""MASTER EXCEL WORKBOOK generator using openpyxl.

Generates:
    Test Results/Excel/PeriodBio_Master_Test_Report.xlsx

Mandatory 8 sheets:
1. All Test Cases
2. Passed Tests
3. Failed Tests
4. Skipped Tests
5. Execution Metrics (with embedded openpyxl charts)
6. Defect Summary
7. Test Case Catalogue
8. Historical Results
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from config.settings import AutomationSettings

HEADER_FILL = PatternFill("solid", fgColor="1A1533")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
SECTION_FILL = PatternFill("solid", fgColor="2B224C")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="F4EEF8")
BODY_FONT = Font(name="Calibri", size=10, color="1F1B2E")
THIN_SIDE = Side(style="thin", color="D6D0E4")
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)

STATUS_STYLE: dict[str, tuple[str, str]] = {
    "PASS": ("D8F5E5", "116B3C"),
    "FAIL": ("FCDCE3", "9B1C3A"),
    "SKIPPED": ("FDF1D6", "8A5A00"),
    "BLOCKED": ("FCE3CF", "9C4706"),
    "NOT EXECUTED": ("EAE6F2", "4E4663"),
}


def _style_header(ws, headers: list[str], row: int = 1) -> None:
    ws.row_dimensions[row].height = 24
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col_idx, value=text)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER


def _apply_status_cf(ws, col_letter: str, start_row: int, end_row: int) -> None:
    if end_row < start_row:
        return
    rng = f"{col_letter}{start_row}:{col_letter}{end_row}"
    for status, (bg, fg) in STATUS_STYLE.items():
        ws.conditional_formatting.add(
            rng,
            CellIsRule(
                operator="equal",
                formula=[f'"{status}"'],
                fill=PatternFill("solid", fgColor=bg),
                font=Font(name="Calibri", size=10, bold=True, color=fg),
            ),
        )


def _format_table_body(ws, start_row: int, end_row: int, col_count: int, widths: list[int]) -> None:
    for r in range(start_row, end_row + 1):
        for c in range(1, col_count + 1):
            cell = ws.cell(row=r, column=c)
            if cell.font == Font():
                cell.font = BODY_FONT
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = CELL_BORDER
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = "A2"
    if end_row >= 1:
        ws.auto_filter.ref = f"A1:{get_column_letter(col_count)}{max(end_row, 1)}"


def generate_master_excel_report(payload: dict[str, Any], settings: AutomationSettings) -> Path:
    """Generate Test Results/Excel/PeriodBio_Master_Test_Report.xlsx with all 8 required sheets."""
    settings.excel_dir.mkdir(parents=True, exist_ok=True)
    target = settings.excel_dir / "PeriodBio_Master_Test_Report.xlsx"

    wb = Workbook()
    tests: list[dict[str, Any]] = payload.get("tests", [])
    metrics: dict[str, Any] = payload.get("metrics", {})
    modules: list[dict[str, Any]] = payload.get("modules", [])
    priorities: list[dict[str, Any]] = payload.get("priorities", [])
    defects: list[dict[str, Any]] = payload.get("defects", [])
    history: list[dict[str, Any]] = payload.get("historical_results", [])

    # ── Sheet 1: All Test Cases ──────────────────────────────────────────────
    ws1 = wb.active
    ws1.title = "All Test Cases"
    headers_1 = [
        "Test ID",
        "Module",
        "Test Type",
        "Test Name",
        "Priority",
        "Preconditions",
        "Test Steps",
        "Expected Result",
        "Actual Result",
        "Status",
        "Execution Duration",
        "Failure Reason",
    ]
    _style_header(ws1, headers_1)
    for row_idx, t in enumerate(tests, start=2):
        ws1.append(
            [
                t["test_id"],
                t["module"],
                t.get("test_type", "Browser (Selenium)"),
                t["test_name"],
                t["priority"],
                t["preconditions"],
                t["test_steps"],
                t["expected_result"],
                t["actual_result"],
                t["status"],
                float(t.get("execution_duration_seconds", 0.0)),
                t.get("failure_reason", ""),
            ]
        )
        ws1.cell(row=row_idx, column=11).number_format = '0.000"s"'
    _format_table_body(
        ws1,
        2,
        max(1, len(tests) + 1),
        len(headers_1),
        [13, 20, 20, 42, 11, 30, 44, 36, 36, 15, 16, 34],
    )
    _apply_status_cf(ws1, "J", 2, len(tests) + 1)

    # ── Sheet 2: Passed Tests ────────────────────────────────────────────────
    ws2 = wb.create_sheet("Passed Tests")
    headers_2 = [
        "Test ID",
        "Module",
        "Test Name",
        "Priority",
        "Expected Result",
        "Actual Result",
        "Status",
        "Execution Duration",
        "Retry Attempts",
        "Timestamp (UTC)",
    ]
    _style_header(ws2, headers_2)
    passed_tests = [t for t in tests if t["status"] == "PASS"]
    for row_idx, t in enumerate(passed_tests, start=2):
        ws2.append(
            [
                t["test_id"],
                t["module"],
                t["test_name"],
                t["priority"],
                t["expected_result"],
                t["actual_result"],
                t["status"],
                float(t.get("execution_duration_seconds", 0.0)),
                int(t.get("retry_attempts", 0)),
                t.get("timestamp_utc", ""),
            ]
        )
        ws2.cell(row=row_idx, column=8).number_format = '0.000"s"'
    _format_table_body(ws2, 2, max(1, len(passed_tests) + 1), len(headers_2), [13, 20, 42, 11, 36, 36, 12, 16, 14, 24])
    _apply_status_cf(ws2, "G", 2, len(passed_tests) + 1)

    # ── Sheet 3: Failed Tests ────────────────────────────────────────────────
    ws3 = wb.create_sheet("Failed Tests")
    headers_3 = [
        "Test ID",
        "Module",
        "Test Name",
        "Expected Result",
        "Actual Result",
        "Failure Reason",
        "Screenshot Path",
        "Stack Trace Reference",
    ]
    _style_header(ws3, headers_3)
    failed_tests = [t for t in tests if t["status"] == "FAIL"]
    for t in failed_tests:
        ws3.append(
            [
                t["test_id"],
                t["module"],
                t["test_name"],
                t["expected_result"],
                t["actual_result"],
                t.get("failure_reason", ""),
                t.get("screenshot_path", ""),
                t.get("stack_trace_path", ""),
            ]
        )
    _format_table_body(ws3, 2, max(1, len(failed_tests) + 1), len(headers_3), [13, 20, 40, 34, 34, 38, 42, 42])

    # ── Sheet 4: Skipped Tests (SKIPPED + BLOCKED) ───────────────────────────
    ws4 = wb.create_sheet("Skipped Tests")
    headers_4 = [
        "Test ID",
        "Module",
        "Test Name",
        "Priority",
        "Status",
        "Reason",
    ]
    _style_header(ws4, headers_4)
    skipped_or_blocked = [t for t in tests if t["status"] in {"SKIPPED", "BLOCKED"}]
    for t in skipped_or_blocked:
        ws4.append(
            [
                t["test_id"],
                t["module"],
                t["test_name"],
                t["priority"],
                t["status"],
                t.get("failure_reason") or t.get("actual_result", ""),
            ]
        )
    _format_table_body(ws4, 2, max(1, len(skipped_or_blocked) + 1), len(headers_4), [13, 20, 44, 12, 14, 54])
    _apply_status_cf(ws4, "E", 2, len(skipped_or_blocked) + 1)

    # ── Sheet 5: Execution Metrics ───────────────────────────────────────────
    ws5 = wb.create_sheet("Execution Metrics")
    _style_header(ws5, ["Metric", "Value"], row=1)
    summary_rows = [
        ("Project", payload.get("project", "PeriodBio")),
        ("Execution Mode", payload.get("execution_mode", "LIVE_DEPLOYMENT")),
        ("Run ID", payload.get("run_id", "")),
        ("Target URL", payload.get("deployment_url", "")),
        ("Deployment Verification Status", payload.get("deployment_verification", {}).get("status", "NOT_RUN")),
        ("Execution Timestamp (UTC)", payload.get("execution_timestamp_utc", "")),
        ("Total Registered Tests", int(metrics.get("total_registered", 0))),
        ("Browser (Selenium) Tests Registered", int(metrics.get("browser_tests_registered", 0))),
        ("API (HTTP) Checks Registered", int(metrics.get("api_tests_registered", 0))),
        ("Executed Tests", int(metrics.get("executed", 0))),
        ("Passed", int(metrics.get("passed", 0))),
        ("Failed", int(metrics.get("failed", 0))),
        ("Skipped", int(metrics.get("skipped", 0))),
        ("Blocked", int(metrics.get("blocked", 0))),
        ("Not Executed", int(metrics.get("not_executed", 0))),
        ("Pass Percentage", float(metrics.get("pass_percentage", 0.0)) / 100.0),
        ("Failure Percentage", float(metrics.get("failure_percentage", 0.0)) / 100.0),
        ("Execution Duration (seconds)", float(payload.get("execution_duration_seconds", 0.0))),
    ]
    for idx, (k, v) in enumerate(summary_rows, start=2):
        c1 = ws5.cell(row=idx, column=1, value=k)
        c2 = ws5.cell(row=idx, column=2, value=v)
        c1.font = Font(name="Calibri", size=10, bold=True, color="1F1B2E")
        c2.font = BODY_FONT
        c1.border = CELL_BORDER
        c2.border = CELL_BORDER
        if k in {"Pass Percentage", "Failure Percentage"}:
            c2.number_format = "0.00%"
        elif "Duration" in k:
            c2.number_format = '0.000"s"'

    # Module-wise metrics table starting after summary_rows
    mod_start = len(summary_rows) + 4
    _style_header(
        ws5,
        ["Module", "Registered", "Executed", "Passed", "Failed", "Skipped", "Blocked", "Not Executed", "Pass Rate"],
        row=mod_start,
    )
    for offset, m in enumerate(modules, start=1):
        r = mod_start + offset
        vals = [
            m["module"],
            m["registered"],
            m["executed"],
            m["passed"],
            m["failed"],
            m["skipped"],
            m["blocked"],
            m["not_executed"],
            float(m["pass_rate_pct"]) / 100.0,
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws5.cell(row=r, column=c_idx, value=val)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if c_idx == 9:
                cell.number_format = "0.00%"

    # Priority-wise metrics table
    prio_start = mod_start + len(modules) + 3
    _style_header(
        ws5,
        ["Priority", "Registered", "Executed", "Passed", "Failed", "Skipped", "Blocked", "Not Executed", "Pass Rate"],
        row=prio_start,
    )
    for offset, p in enumerate(priorities, start=1):
        r = prio_start + offset
        vals = [
            p["priority"],
            p["registered"],
            p["executed"],
            p["passed"],
            p["failed"],
            p["skipped"],
            p["blocked"],
            p["not_executed"],
            float(p["pass_rate_pct"]) / 100.0,
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws5.cell(row=r, column=c_idx, value=val)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if c_idx == 9:
                cell.number_format = "0.00%"

    # Embedded Pie Chart (Passed..Not Executed: rows 12..16) & Bar Chart (Module Breakdown)
    pie = PieChart()
    pie.title = "Execution Outcome Breakdown"
    pie_data = Reference(ws5, min_col=2, min_row=12, max_row=16)
    pie_cats = Reference(ws5, min_col=1, min_row=12, max_row=16)
    pie.add_data(pie_data, titles_from_data=False)
    pie.set_categories(pie_cats)
    pie.width = 14
    pie.height = 9
    ws5.add_chart(pie, "D2")

    if modules:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.overlap = 100
        bar.title = "Tests by Module"
        bar.y_axis.title = "Test Cases"
        data_ref = Reference(
            ws5, min_col=4, max_col=8, min_row=mod_start, max_row=mod_start + len(modules)
        )
        cats_ref = Reference(
            ws5, min_col=1, min_row=mod_start + 1, max_row=mod_start + len(modules)
        )
        bar.add_data(data_ref, titles_from_data=True)
        bar.set_categories(cats_ref)
        bar.width = 18
        bar.height = 10
        ws5.add_chart(bar, "K2")

    for idx, w in enumerate([34, 22, 12, 12, 12, 12, 12, 14, 14], start=1):
        ws5.column_dimensions[get_column_letter(idx)].width = w
    ws5.freeze_panes = "A2"

    # ── Sheet 6: Defect Summary ──────────────────────────────────────────────
    ws6 = wb.create_sheet("Defect Summary")
    headers_6 = [
        "Defect ID",
        "Related Test ID",
        "Module",
        "Severity",
        "Description",
        "Failure Reason",
        "Evidence",
        "Status",
    ]
    _style_header(ws6, headers_6)
    for d in defects:
        ws6.append(
            [
                d["defect_id"],
                d["related_test_id"],
                d["module"],
                d["severity"],
                d["description"],
                d["failure_reason"],
                d["evidence"],
                d["status"],
            ]
        )
    _format_table_body(ws6, 2, max(1, len(defects) + 1), len(headers_6), [12, 16, 20, 16, 38, 40, 44, 12])

    # ── Sheet 7: Test Case Catalogue ─────────────────────────────────────────
    ws7 = wb.create_sheet("Test Case Catalogue")
    headers_7 = [
        "Test ID",
        "Module",
        "Test Type",
        "Test Name",
        "Priority",
        "Preconditions",
        "Test Steps",
        "Expected Result",
        "Run Status (Executed / Skipped / Blocked / Not Executed)",
    ]
    _style_header(ws7, headers_7)
    for t in tests:
        ws7.append(
            [
                t["test_id"],
                t["module"],
                t.get("test_type", "Browser (Selenium)"),
                t["test_name"],
                t["priority"],
                t["preconditions"],
                t["test_steps"],
                t["expected_result"],
                t["status"],
            ]
        )
    _format_table_body(
        ws7,
        2,
        max(1, len(tests) + 1),
        len(headers_7),
        [13, 20, 20, 42, 12, 32, 46, 38, 22],
    )
    _apply_status_cf(ws7, "I", 2, len(tests) + 1)

    # ── Sheet 8: Historical Results ──────────────────────────────────────────
    ws8 = wb.create_sheet("Historical Results")
    headers_8 = [
        "Run ID",
        "Timestamp (UTC)",
        "Deployment URL",
        "Deployment Status",
        "Registered",
        "Executed",
        "Passed",
        "Failed",
        "Skipped",
        "Blocked",
        "Not Executed",
        "Pass Percentage",
        "Duration (s)",
    ]
    _style_header(ws8, headers_8)
    for row_idx, h in enumerate(history, start=2):
        ws8.append(
            [
                h.get("run_id", ""),
                h.get("timestamp_utc", ""),
                h.get("deployment_url", ""),
                h.get("deployment_status", "NOT_RUN"),
                int(h.get("total_registered", 0)),
                int(h.get("executed", 0)),
                int(h.get("passed", 0)),
                int(h.get("failed", 0)),
                int(h.get("skipped", 0)),
                int(h.get("blocked", 0)),
                int(h.get("not_executed", 0)),
                float(h.get("pass_percentage", 0.0)) / 100.0,
                float(h.get("duration_seconds", 0.0)),
            ]
        )
        ws8.cell(row=row_idx, column=12).number_format = "0.00%"
        ws8.cell(row=row_idx, column=13).number_format = '0.000"s"'
    _format_table_body(ws8, 2, max(1, len(history) + 1), len(headers_8), [22, 26, 38, 18, 12, 12, 10, 10, 10, 10, 14, 15, 14])

    wb.save(target)
    return target
