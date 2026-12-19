"""Self-contained HTML execution report and executive dashboard generator.

Generates:
- Test Results/HTML/execution-report.html
- Test Results/HTML/dashboard.html

Uses pure HTML, CSS, and inline SVG charts (zero external CDN dependencies)
so artifacts render identically offline and inside GitHub Actions downloads.
"""

from __future__ import annotations

import html
import math
import os
from pathlib import Path
from typing import Any

from config.settings import AutomationSettings

STATUS_COLORS: dict[str, str] = {
    "PASS": "#4cc38a",
    "FAIL": "#e55d7a",
    "SKIPPED": "#e5b869",
    "BLOCKED": "#d98236",
    "NOT EXECUTED": "#7f7494",
}


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val))


def _rel_evidence_href(evidence_path: str, html_dir: Path) -> str:
    if not evidence_path:
        return ""
    try:
        return os.path.relpath(evidence_path, start=html_dir).replace("\\", "/")
    except ValueError:
        return evidence_path


def _donut_svg(metrics: dict[str, Any]) -> str:
    """Build an inline SVG donut chart of PASS/FAIL/SKIPPED/BLOCKED/NOT EXECUTED."""
    slices = [
        ("PASS", int(metrics.get("passed", 0)), STATUS_COLORS["PASS"]),
        ("FAIL", int(metrics.get("failed", 0)), STATUS_COLORS["FAIL"]),
        ("SKIPPED", int(metrics.get("skipped", 0)), STATUS_COLORS["SKIPPED"]),
        ("BLOCKED", int(metrics.get("blocked", 0)), STATUS_COLORS["BLOCKED"]),
        ("NOT EXECUTED", int(metrics.get("not_executed", 0)), STATUS_COLORS["NOT EXECUTED"]),
    ]
    total = sum(v for _, v, _ in slices) or 1
    r = 68.0
    circumference = 2 * math.pi * r
    offset = 0.0
    segments: list[str] = []
    for label, count, color in slices:
        if count <= 0:
            continue
        frac = count / total
        dash = frac * circumference
        segments.append(
            f'<circle cx="95" cy="95" r="{r}" fill="none" stroke="{color}" stroke-width="22" '
            f'stroke-dasharray="{dash:.2f} {circumference - dash:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 95 95)">'
            f"<title>{_esc(label)}: {count}</title></circle>"
        )
        offset += dash

    pass_pct = metrics.get("pass_percentage", 0.0)
    executed = metrics.get("executed", 0)
    center_primary = f"{pass_pct:.1f}%" if executed > 0 else "0%"
    center_sub = f"{executed} executed" if executed > 0 else "NOT RUN"

    legend_rows = "".join(
        f'<div class="legend-item"><span class="dot" style="background:{color}"></span>'
        f'<span>{_esc(label)}</span><strong>{count}</strong></div>'
        for label, count, color in slices
    )
    return (
        '<div class="chart-wrap">'
        '<svg viewBox="0 0 190 190" width="190" height="190" role="img" aria-label="Status distribution">'
        '<circle cx="95" cy="95" r="68" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="22" />'
        + "".join(segments)
        + f'<text x="95" y="92" text-anchor="middle" fill="#f4eef8" font-size="24" font-weight="700">{_esc(center_primary)}</text>'
        + f'<text x="95" y="113" text-anchor="middle" fill="#a898bf" font-size="11">{_esc(center_sub)}</text>'
        + "</svg>"
        + f'<div class="legend">{legend_rows}</div>'
        + "</div>"
    )


def _module_bar_svg(modules: list[dict[str, Any]]) -> str:
    """Build a crisp inline SVG horizontal stacked bar chart by module."""
    if not modules:
        return "<p class='muted'>No module metrics available.</p>"
    row_h = 26
    pad_top = 12
    label_w = 155
    bar_w = 340
    right_pad = 75
    svg_w = label_w + bar_w + right_pad
    svg_h = pad_top + len(modules) * row_h + 10
    max_reg = max((m.get("registered", 1) for m in modules), default=1) or 1

    rows: list[str] = []
    for idx, m in enumerate(modules):
        y = pad_top + idx * row_h
        reg = int(m.get("registered", 0))
        x = float(label_w)
        parts = [
            ("PASS", int(m.get("passed", 0)), STATUS_COLORS["PASS"]),
            ("FAIL", int(m.get("failed", 0)), STATUS_COLORS["FAIL"]),
            ("SKIPPED", int(m.get("skipped", 0)), STATUS_COLORS["SKIPPED"]),
            ("BLOCKED", int(m.get("blocked", 0)), STATUS_COLORS["BLOCKED"]),
            ("NOT EXECUTED", int(m.get("not_executed", 0)), STATUS_COLORS["NOT EXECUTED"]),
        ]
        rects: list[str] = []
        for status_lbl, cnt, color in parts:
            if cnt <= 0:
                continue
            seg_w = (cnt / max_reg) * bar_w
            rects.append(
                f'<rect x="{x:.1f}" y="{y + 3}" width="{max(seg_w, 1.5):.1f}" height="15" rx="3" fill="{color}">'
                f"<title>{_esc(m['module'])} — {status_lbl}: {cnt}</title></rect>"
            )
            x += seg_w

        rows.append(
            f'<text x="{label_w - 8}" y="{y + 15}" text-anchor="end" fill="#d8cce8" font-size="11">'
            f'{_esc(m["module"])}</text>'
            + "".join(rects)
            + f'<text x="{label_w + bar_w + 8}" y="{y + 15}" fill="#a898bf" font-size="11">'
            f'{m.get("passed", 0)}/{reg}</text>'
        )

    return (
        f'<svg viewBox="0 0 {svg_w} {svg_h}" style="width:100%;height:auto;max-height:380px" '
        'role="img" aria-label="Module breakdown">'
        + "".join(rows)
        + "</svg>"
    )


def _status_badge(status: str) -> str:
    cls = status.lower().replace(" ", "-")
    return f'<span class="badge badge-{_esc(cls)}">{_esc(status)}</span>'


SHARED_CSS = """
:root {
  --bg: #0b0a16;
  --card: #151226;
  --card-2: #1c1833;
  --border: rgba(204, 170, 232, 0.16);
  --text: #f4eef8;
  --muted: #a898bf;
  --rose: #d96280;
  --pass: #4cc38a;
  --fail: #e55d7a;
  --skip: #e5b869;
  --block: #d98236;
  --notrun: #7f7494;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
}
.container { max-width: 1360px; margin: 0 auto; padding: 28px 24px 60px; }
header.hero {
  background: linear-gradient(135deg, #1b1532, #120f22);
  border: 1px solid var(--border);
  border-radius: 18px;
  padding: 24px 28px;
  margin-bottom: 22px;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 16px;
}
h1 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.01em; }
h1 span { color: var(--rose); }
h2 { margin: 0 0 14px; font-size: 17px; color: #f4eef8; }
.meta { font-size: 12.5px; color: var(--muted); display: flex; flex-wrap: wrap; gap: 14px; }
.meta strong { color: var(--text); }
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
  gap: 12px;
  margin-bottom: 22px;
}
.kpi {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 16px;
}
.kpi .val { font-size: 28px; font-weight: 700; }
.kpi .lbl { font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); margin-top: 4px; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 18px; margin-bottom: 22px; }
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 20px;
  margin-bottom: 20px;
}
.chart-wrap { display: flex; flex-wrap: wrap; align-items: center; gap: 24px; justify-content: center; }
.legend { display: flex; flex-direction: column; gap: 8px; min-width: 170px; }
.legend-item { display: flex; align-items: center; justify-content: space-between; gap: 10px; font-size: 13px; }
.dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
th, td { text-align: left; padding: 10px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
th { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; background: var(--card-2); position: sticky; top: 0; }
.badge {
  display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.badge-pass { background: rgba(76,195,138,0.16); color: #7ce2b0; border: 1px solid rgba(76,195,138,0.35); }
.badge-fail { background: rgba(229,93,122,0.18); color: #ff9cb2; border: 1px solid rgba(229,93,122,0.4); }
.badge-skipped { background: rgba(229,184,105,0.16); color: #f6d598; border: 1px solid rgba(229,184,105,0.35); }
.badge-blocked { background: rgba(217,130,54,0.18); color: #f5ba82; border: 1px solid rgba(217,130,54,0.4); }
.badge-not-executed { background: rgba(127,116,148,0.18); color: #c9bedc; border: 1px solid rgba(127,116,148,0.35); }
.badge-passed { background: rgba(76,195,138,0.16); color: #7ce2b0; border: 1px solid rgba(76,195,138,0.35); }
.badge-failed { background: rgba(229,93,122,0.18); color: #ff9cb2; border: 1px solid rgba(229,93,122,0.4); }
.badge-not_run { background: rgba(127,116,148,0.18); color: #c9bedc; border: 1px solid rgba(127,116,148,0.35); }
.badge-browser { background: rgba(110,168,254,0.15); color: #9fc5ff; border: 1px solid rgba(110,168,254,0.35); }
.badge-api { background: rgba(190,145,255,0.16); color: #d8beff; border: 1px solid rgba(190,145,255,0.35); }
.filters { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; }
.filters input, .filters select {
  background: var(--card-2); color: var(--text); border: 1px solid var(--border);
  border-radius: 10px; padding: 8px 12px; font-size: 13px;
}
.muted { color: var(--muted); }
a { color: #f28ba5; text-decoration: none; }
a:hover { text-decoration: underline; }
.scroll-table { max-height: 620px; overflow: auto; border: 1px solid var(--border); border-radius: 12px; }
.alert {
  border-radius: 12px; padding: 12px 16px; font-size: 13px; margin-bottom: 18px;
  border: 1px solid rgba(217,130,54,0.4); background: rgba(217,130,54,0.12); color: #f5c99c;
}
pre.steps { margin: 0; white-space: pre-wrap; font-family: inherit; font-size: 12px; color: var(--muted); }
"""


def _type_badge(test_type: str) -> str:
    cls = "badge-api" if "API" in test_type else "badge-browser"
    return f'<span class="badge {cls}">{_esc(test_type)}</span>'


def _render_common_header(payload: dict[str, Any], subtitle: str) -> str:
    dv = payload.get("deployment_verification", {})
    metrics = payload.get("metrics", {})
    deploy_status = dv.get("status", "NOT_RUN")
    gate_ok = payload.get("gate", {}).get("passed", False)
    exec_mode = payload.get("execution_mode", "LIVE_DEPLOYMENT")
    browser_cnt = int(metrics.get("browser_tests_registered", 0))
    api_cnt = int(metrics.get("api_tests_registered", 0))
    return (
        "<header class='hero'>"
        "<div>"
        f"<h1>Period<span>Bio</span> — {_esc(subtitle)}</h1>"
        "<div class='meta'>"
        f"<span>Execution Mode: <strong>{_esc(exec_mode)}</strong></span>"
        f"<span>Run ID: <strong>{_esc(payload.get('run_id'))}</strong></span>"
        f"<span>Target URL: <strong>{_esc(payload.get('deployment_url'))}</strong></span>"
        f"<span>Suite Composition: <strong>{browser_cnt} Browser (Selenium) · {api_cnt} API (HTTP)</strong></span>"
        f"<span>Timestamp (UTC): <strong>{_esc(payload.get('execution_timestamp_utc'))}</strong></span>"
        f"<span>Duration: <strong>{payload.get('execution_duration_seconds', 0):.2f}s</strong></span>"
        "</div></div>"
        "<div style='display:flex;flex-direction:column;gap:6px;align-items:flex-end'>"
        f"<div>Mode: <span class='badge badge-api'>{_esc(exec_mode)}</span></div>"
        f"<div>Pre-Flight Check: {_status_badge(deploy_status)}</div>"
        f"<div>Quality Gate: {_status_badge('PASS' if gate_ok else 'FAIL')}</div>"
        "</div></header>"
    )


def _render_kpis(metrics: dict[str, Any]) -> str:
    items = [
        ("Registered", metrics.get("total_registered", 0), "#f4eef8"),
        ("Executed", metrics.get("executed", 0), "#d2b6f0"),
        ("Passed", metrics.get("passed", 0), "#4cc38a"),
        ("Failed", metrics.get("failed", 0), "#e55d7a"),
        ("Skipped", metrics.get("skipped", 0), "#e5b869"),
        ("Blocked", metrics.get("blocked", 0), "#d98236"),
        ("Not Executed", metrics.get("not_executed", 0), "#9c91b3"),
        ("Pass Rate", f"{metrics.get('pass_percentage', 0):.1f}%", "#58c4b4"),
    ]
    return "<section class='kpi-grid'>" + "".join(
        f"<div class='kpi'><div class='val' style='color:{color}'>{_esc(val)}</div>"
        f"<div class='lbl'>{_esc(lbl)}</div></div>"
        for lbl, val, color in items
    ) + "</section>"


def _render_deployment_banner(payload: dict[str, Any]) -> str:
    dv = payload.get("deployment_verification", {})
    status = dv.get("status", "NOT_RUN")
    if status == "PASSED":
        return ""
    reason = dv.get("failure_reason") or "Live deployment verification did not pass."
    return (
        f"<div class='alert'><strong>Live Execution Status ({_esc(status)}):</strong> {_esc(reason)} "
        "No substitute localhost execution was performed and no test passes were fabricated.</div>"
    )


def generate_html_reports(payload: dict[str, Any], settings: AutomationSettings) -> tuple[Path, Path]:
    """Generate both execution-report.html and dashboard.html under Test Results/HTML/."""
    settings.html_dir.mkdir(parents=True, exist_ok=True)
    report_path = settings.html_dir / "execution-report.html"
    dashboard_path = settings.html_dir / "dashboard.html"

    metrics = payload.get("metrics", {})
    modules = payload.get("modules", [])
    priorities = payload.get("priorities", [])
    tests = payload.get("tests", [])
    defects = payload.get("defects", [])
    history = payload.get("historical_results", [])
    dv_checks = payload.get("deployment_verification", {}).get("checks", [])

    # Module table rows
    mod_rows = "".join(
        f"<tr><td><strong>{_esc(m['module'])}</strong></td>"
        f"<td>{m['registered']}</td><td>{m['executed']}</td>"
        f"<td style='color:#7ce2b0'>{m['passed']}</td>"
        f"<td style='color:#ff9cb2'>{m['failed']}</td>"
        f"<td>{m['skipped']}</td><td>{m['blocked']}</td><td>{m['not_executed']}</td>"
        f"<td>{m['pass_rate_pct']:.1f}%</td><td>{m['duration_seconds']:.2f}s</td></tr>"
        for m in modules
    )

    # Priority table rows
    prio_rows = "".join(
        f"<tr><td><strong>{_esc(p['priority'])}</strong></td>"
        f"<td>{p['registered']}</td><td>{p['executed']}</td>"
        f"<td>{p['passed']}</td><td>{p['failed']}</td>"
        f"<td>{p['skipped']}</td><td>{p['blocked']}</td><td>{p['not_executed']}</td>"
        f"<td>{p['pass_rate_pct']:.1f}%</td></tr>"
        for p in priorities
    )

    # Deployment checks rows
    check_rows = "".join(
        f"<tr><td>{_esc(c['check'])}</td><td>{_status_badge(c['status'])}</td>"
        f"<td>{_esc(c['detail'])}</td><td>{c.get('duration_ms', 0)} ms</td></tr>"
        for c in dv_checks
    ) or "<tr><td colspan='4' class='muted'>No deployment verification checks recorded.</td></tr>"

    # Failure & Defect rows
    fail_rows = []
    for t in tests:
        if t["status"] != "FAIL":
            continue
        shot_href = _rel_evidence_href(t.get("screenshot_path", ""), settings.html_dir)
        trace_href = _rel_evidence_href(t.get("stack_trace_path", ""), settings.html_dir)
        log_href = _rel_evidence_href(t.get("console_log_path", ""), settings.html_dir)
        links = []
        if shot_href:
            links.append(f"<a href='{_esc(shot_href)}' target='_blank'>Screenshot</a>")
        if trace_href:
            links.append(f"<a href='{_esc(trace_href)}' target='_blank'>Stack Trace</a>")
        if log_href:
            links.append(f"<a href='{_esc(log_href)}' target='_blank'>Console Log</a>")
        fail_rows.append(
            f"<tr><td><strong>{_esc(t['test_id'])}</strong></td>"
            f"<td>{_esc(t['module'])}</td>"
            f"<td>{_esc(t['test_name'])}</td>"
            f"<td>{_esc(t['priority'])}</td>"
            f"<td>{_esc(t['failure_reason'] or t['actual_result'])}</td>"
            f"<td>{' · '.join(links) or '—'}</td></tr>"
        )
    failures_html = (
        "".join(fail_rows)
        if fail_rows
        else "<tr><td colspan='6' class='muted'>No failed tests recorded in this run.</td></tr>"
    )

    # Historical rows
    hist_rows = "".join(
        f"<tr><td>{_esc(h.get('run_id'))}</td><td>{_esc(h.get('timestamp_utc'))}</td>"
        f"<td>{_esc(h.get('deployment_url'))}</td><td>{_status_badge(str(h.get('deployment_status', 'NOT_RUN')))}</td>"
        f"<td>{h.get('executed', 0)}/{h.get('total_registered', 0)}</td>"
        f"<td>{h.get('passed', 0)}</td><td>{h.get('failed', 0)}</td><td>{h.get('blocked', 0)}</td>"
        f"<td>{h.get('pass_percentage', 0):.1f}%</td></tr>"
        for h in history
    )

    # All 300 test cases table
    module_options = "".join(
        f"<option value='{_esc(m['module'])}'>{_esc(m['module'])}</option>" for m in modules
    )
    test_rows = []
    for t in tests:
        shot_href = _rel_evidence_href(t.get("screenshot_path", ""), settings.html_dir)
        evidence_cell = f"<a href='{_esc(shot_href)}' target='_blank'>Screenshot</a>" if shot_href else "—"
        retry_note = f" (retries: {t.get('retry_attempts', 0)})" if t.get("retry_attempts", 0) else ""
        test_type = t.get("test_type", "Browser (Selenium)")
        test_rows.append(
            f"<tr data-status='{_esc(t['status'])}' data-module='{_esc(t['module'])}' data-type='{_esc(test_type)}'>"
            f"<td><strong>{_esc(t['test_id'])}</strong></td>"
            f"<td>{_esc(t['module'])}</td>"
            f"<td>{_type_badge(test_type)}</td>"
            f"<td>{_esc(t['test_name'])}{_esc(retry_note)}</td>"
            f"<td>{_esc(t['priority'])}</td>"
            f"<td>{_status_badge(t['status'])}</td>"
            f"<td>{t.get('execution_duration_seconds', 0):.2f}s</td>"
            f"<td><pre class='steps'>{_esc(t.get('test_steps', ''))}</pre></td>"
            f"<td>{_esc(t.get('expected_result', ''))}</td>"
            f"<td>{_esc(t.get('actual_result', ''))}</td>"
            f"<td>{_esc(t.get('failure_reason', '')) or '—'}</td>"
            f"<td>{evidence_cell}</td>"
            "</tr>"
        )

    filter_js = """
    <script>
      function filterTable() {
        const q = (document.getElementById('searchInput').value || '').toLowerCase();
        const st = document.getElementById('statusFilter').value;
        const mod = document.getElementById('moduleFilter').value;
        const tp = document.getElementById('typeFilter').value;
        const rows = document.querySelectorAll('#allTestsTable tbody tr');
        let shown = 0;
        rows.forEach(r => {
          const okSt = !st || r.dataset.status === st;
          const okMod = !mod || r.dataset.module === mod;
          const okTp = !tp || r.dataset.type === tp;
          const okQ = !q || r.innerText.toLowerCase().includes(q);
          const vis = okSt && okMod && okTp && okQ;
          r.style.display = vis ? '' : 'none';
          if (vis) shown++;
        });
        document.getElementById('visibleCount').textContent = shown;
      }
    </script>
    """

    full_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>PeriodBio Live Selenium Execution Report</title>
  <style>{SHARED_CSS}</style>
</head>
<body>
<div class="container">
  {_render_common_header(payload, "Live Selenium Execution Report")}
  {_render_deployment_banner(payload)}
  {_render_kpis(metrics)}

  <div class="grid-2">
    <section class="card">
      <h2>Execution Status Breakdown</h2>
      {_donut_svg(metrics)}
    </section>
    <section class="card">
      <h2>Module-Wise Coverage &amp; Outcomes</h2>
      {_module_bar_svg(modules)}
    </section>
  </div>

  <section class="card">
    <h2>Live Deployment Pre-Flight Verification</h2>
    <table>
      <thead><tr><th>Check</th><th>Status</th><th>Details</th><th>Latency</th></tr></thead>
      <tbody>{check_rows}</tbody>
    </table>
  </section>

  <div class="grid-2">
    <section class="card">
      <h2>Module-Wise Results</h2>
      <table>
        <thead><tr><th>Module</th><th>Reg</th><th>Exec</th><th>Pass</th><th>Fail</th><th>Skip</th><th>Block</th><th>Not Exec</th><th>Pass %</th><th>Time</th></tr></thead>
        <tbody>{mod_rows}</tbody>
      </table>
    </section>
    <section class="card">
      <h2>Priority-Wise Results</h2>
      <table>
        <thead><tr><th>Priority</th><th>Reg</th><th>Exec</th><th>Pass</th><th>Fail</th><th>Skip</th><th>Block</th><th>Not Exec</th><th>Pass %</th></tr></thead>
        <tbody>{prio_rows}</tbody>
      </table>
    </section>
  </div>

  <section class="card">
    <h2>Failure Details &amp; Evidence ({len(defects)})</h2>
    <table>
      <thead><tr><th>Test ID</th><th>Module</th><th>Test Name</th><th>Priority</th><th>Failure Reason</th><th>Evidence</th></tr></thead>
      <tbody>{failures_html}</tbody>
    </table>
  </section>

  <section class="card">
    <h2>All Registered Test Cases (<span id="visibleCount">{len(tests)}</span> / {len(tests)})</h2>
    <div class="filters">
      <input id="searchInput" type="search" placeholder="Filter by Test ID, name, steps..." oninput="filterTable()" />
      <select id="statusFilter" onchange="filterTable()">
        <option value="">All Statuses</option>
        <option value="PASS">PASS</option>
        <option value="FAIL">FAIL</option>
        <option value="SKIPPED">SKIPPED</option>
        <option value="BLOCKED">BLOCKED</option>
        <option value="NOT EXECUTED">NOT EXECUTED</option>
      </select>
      <select id="moduleFilter" onchange="filterTable()">
        <option value="">All Modules</option>
        {module_options}
      </select>
      <select id="typeFilter" onchange="filterTable()">
        <option value="">All Types</option>
        <option value="Browser (Selenium)">Browser (Selenium)</option>
        <option value="API (HTTP)">API (HTTP)</option>
      </select>
    </div>
    <div class="scroll-table">
      <table id="allTestsTable">
        <thead>
          <tr>
            <th>Test ID</th><th>Module</th><th>Type</th><th>Test Name</th><th>Priority</th>
            <th>Status</th><th>Duration</th><th>Test Steps</th><th>Expected</th>
            <th>Actual Result</th><th>Failure Reason</th><th>Evidence</th>
          </tr>
        </thead>
        <tbody>{''.join(test_rows)}</tbody>
      </table>
    </div>
  </section>

  <section class="card">
    <h2>Historical Execution Trend</h2>
    <table>
      <thead><tr><th>Run ID</th><th>Timestamp (UTC)</th><th>Deployment URL</th><th>Deploy</th><th>Exec/Reg</th><th>Pass</th><th>Fail</th><th>Block</th><th>Pass %</th></tr></thead>
      <tbody>{hist_rows}</tbody>
    </table>
  </section>
</div>
{filter_js}
</body>
</html>
"""

    dashboard_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>PeriodBio QA Automation Dashboard</title>
  <style>{SHARED_CSS}</style>
</head>
<body>
<div class="container">
  {_render_common_header(payload, "QA Automation Executive Dashboard")}
  {_render_deployment_banner(payload)}
  {_render_kpis(metrics)}

  <div class="grid-2">
    <section class="card">
      <h2>Run Overview</h2>
      {_donut_svg(metrics)}
      <p class="muted" style="text-align:center;margin-top:14px">
        <a href="execution-report.html">Open Detailed 300-Case Execution Report &rarr;</a>
      </p>
    </section>
    <section class="card">
      <h2>Module Health</h2>
      {_module_bar_svg(modules)}
    </section>
  </div>

  <section class="card">
    <h2>Top Failures &amp; Defects ({len(defects)})</h2>
    <table>
      <thead><tr><th>Test ID</th><th>Module</th><th>Test Name</th><th>Priority</th><th>Failure Reason</th><th>Evidence</th></tr></thead>
      <tbody>{failures_html}</tbody>
    </table>
  </section>

  <section class="card">
    <h2>Historical Execution Trend</h2>
    <table>
      <thead><tr><th>Run ID</th><th>Timestamp (UTC)</th><th>Deployment URL</th><th>Deploy</th><th>Exec/Reg</th><th>Pass</th><th>Fail</th><th>Block</th><th>Pass %</th></tr></thead>
      <tbody>{hist_rows}</tbody>
    </table>
  </section>
</div>
</body>
</html>
"""

    report_path.write_text(full_html, encoding="utf-8")
    dashboard_path.write_text(dashboard_html, encoding="utf-8")
    return report_path, dashboard_path
