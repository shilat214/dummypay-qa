import html
import inspect
import json
import math
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from utilities.config import BASE_URL, USER1_EMAIL, USER2_EMAIL

KNOWN_BUGS_FILE = Path("reports/known_bugs.json")
FAILURES_FILE = Path("reports/failures.json")
SUMMARY_FILE = Path("reports/summary.json")
SHOTS_DIR = Path("reports/shots")
ISSUE_LINK = re.compile(r"https://github\.com/\S+/issues/\d+")

COLORS = {"passed": "#2E9E5B", "failed": "#D64545", "error": "#8E2C2C", "xfailed": "#7C5CBF", "skipped": "#E0A800"}
LABELS = {"passed": "Passed", "failed": "Failed", "error": "Errors", "xfailed": "Known bugs (xfail)", "skipped": "Skipped"}
results = defaultdict(Counter)
known_bugs = []
failures = []
started = time.time()

STYLE = """
<style>
  body { font-family: "Segoe UI", Arial, sans-serif; background: #F4F6FA; color: #1F2937; margin: 0; padding: 0 28px 40px; }
  #title { background: #1F4E9E; color: #fff; margin: 0 -28px 12px; padding: 22px 28px; font-size: 26px; }
  h2 { color: #1F4E9E; font-size: 18px; margin-top: 22px; }
  #environment { background: #fff; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,.08); border: none; }
  #environment td { border: none; border-bottom: 1px solid #EEF1F6; padding: 8px 14px; color: #1F2937; background: #fff; }
  #results-table { background: #fff; border-radius: 10px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,.08); border: none; }
  #results-table th { background: #1F4E9E; color: #fff; padding: 10px; border: none; }
  #results-table td { border: none; border-bottom: 1px solid #EEF1F6; padding: 9px 10px; color: #1F2937; }
  #results-table td.col-result { font-weight: 600; }
  .passed, .passed .col-result { color: #2E9E5B !important; }
  .failed, .error, .failed .col-result, .error .col-result { color: #D64545 !important; }
  .dp-cards { display: flex; gap: 18px; flex-wrap: wrap; margin: 8px 0 18px; }
  .dp-card { background: #fff; border-radius: 12px; box-shadow: 0 1px 3px rgba(0,0,0,.08); padding: 18px 22px; }
  .dp-donut { display: flex; align-items: center; gap: 24px; }
  .dp-legend div { margin: 6px 0; font-size: 14px; }
  .dp-dot { display: inline-block; width: 11px; height: 11px; border-radius: 50%; margin-right: 8px; }
  .dp-kpis { display: grid; grid-template-columns: repeat(2, 130px); gap: 12px; }
  .dp-kpi { border-radius: 10px; padding: 12px 14px; background: #F4F6FA; }
  .dp-kpi b { display: block; font-size: 24px; }
  .dp-kpi span { font-size: 12px; color: #6B7280; text-transform: uppercase; letter-spacing: .04em; }
  .dp-pages { border-collapse: collapse; min-width: 420px; }
  .dp-pages th { text-align: left; font-size: 12px; color: #6B7280; text-transform: uppercase; padding: 6px 10px; }
  .dp-pages td { padding: 7px 10px; border-top: 1px solid #EEF1F6; font-size: 14px; }
  .dp-bar { display: flex; height: 10px; width: 160px; border-radius: 5px; overflow: hidden; background: #EEF1F6; }
</style>
"""


# The file name of a test's screenshot: the test id with only safe characters.
def shot_name(test: str) -> str:
    return re.sub(r"[^\w.-]+", "_", test) + ".png"


# Hides the test accounts' e-mail addresses in a text, because the report and the issues are public.
def hide_emails(text: str) -> str:
    for email in (USER1_EMAIL, USER2_EMAIL):
        if email:
            text = text.replace(email, "<test account e-mail>")
    return text


# Names the page a test belongs to from its file name (tests/test_bank_accounts.py -> Bank Accounts).
def page_of(nodeid: str) -> str:
    name = nodeid.split("::")[0].rsplit("/", 1)[-1].removeprefix("test_").removesuffix(".py")
    return name.replace("zz_", "").replace("_", " ").title()


# Sets the report title.
@pytest.hookimpl(optionalhook=True)
def pytest_html_report_title(report):
    report.title = "DummyPay - UI Test Report"


# Replaces the default environment table with the details that matter for this project.
@pytest.hookimpl(trylast=True)
def pytest_configure(config):
    if not config.pluginmanager.hasplugin("metadata"):
        return
    from pytest_metadata.plugin import metadata_key
    config.stash[metadata_key] = {
        "Site": config.getoption("base_url", default=None) or BASE_URL,
        "Browser": ", ".join(config.getoption("browser", default=None) or ["chromium"]),
        "Tests run": config.getoption("markexpr") or "all",
    }


# Adds to the report the comment above the test (its description) and whether it is parametrized (browser not counted).
# Also hides the accounts' e-mail addresses in the error text.
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.longrepr is not None and not isinstance(report.longrepr, tuple):
        text = str(report.longrepr)
        if hide_emails(text) != text:
            report.longrepr = hide_emails(text)
    comment = inspect.getcomments(item.function) or ""
    report.description = comment.strip().lstrip("#").strip()
    callspec = getattr(item, "callspec", None)
    report.parametrized = bool(callspec and set(callspec.params) - {"browser_name"})


# Counts the result of every test per page.
def pytest_runtest_logreport(report):
    if report.outcome == "rerun":
        return
    page = page_of(report.nodeid)
    if hasattr(report, "wasxfail"):
        if report.when == "call" or report.skipped:
            results[page]["xfailed" if report.skipped else "failed"] += 1
            remember_known_bug(report, page)
    elif report.when == "call" and report.longreprtext.startswith("[XPASS(strict)]"):
        results[page]["failed"] += 1
        remember_known_bug(report, page)
    elif report.when == "call":
        results[page][report.outcome] += 1
        if report.failed:
            remember_failure(report, page)
    elif report.when == "setup" and report.outcome != "passed":
        results[page]["error" if report.failed else "skipped"] += 1


# The error lines of a failed test (the lines that start with "E"), without Playwright's long call log.
def error_text(report) -> str:
    lines = [line[1:].strip() for line in report.longreprtext.splitlines() if line.startswith("E ")]
    return "\n".join(lines).split("\nCall log:")[0]


# Remembers a known-bug (xfail) result, so the bug bot can open a GitHub issue for it.
def remember_known_bug(report, page):
    reason = getattr(report, "wasxfail", "") or report.longreprtext.removeprefix("[XPASS(strict)]").strip()
    expected = re.sub(r"\s*\(known bug:.*\)\.?$", ".", getattr(report, "description", ""), flags=re.IGNORECASE)
    known_bugs.append({"test": report.nodeid, "page": page, "outcome": "xfailed" if report.skipped else "xpassed",
                       "reason": reason, "expected": expected,
                       "actual": error_text(report), "line": report.location[1] + 1})


# Remembers a new failure, so the bug bot can document it; only a failed check (AssertionError) can be a bug in the site.
def remember_failure(report, page):
    failures.append({"test": report.nodeid, "page": page, "expected": getattr(report, "description", ""),
                     "actual": error_text(report), "line": report.location[1] + 1,
                     "assertion": report.longreprtext.rstrip().endswith("AssertionError"),
                     "parametrized": getattr(report, "parametrized", False)})


# Saves the results of this run for the bug bot and the chat summary (known bugs, new failures, totals).
def pytest_sessionfinish(session):
    KNOWN_BUGS_FILE.parent.mkdir(exist_ok=True)
    KNOWN_BUGS_FILE.write_text(json.dumps(known_bugs, indent=2), encoding="utf-8")
    FAILURES_FILE.write_text(json.dumps(failures, indent=2), encoding="utf-8")
    SUMMARY_FILE.write_text(json.dumps(sum(results.values(), Counter()), indent=2), encoding="utf-8")


# Adds "Description" and "Bug" columns to the results table and removes the empty "Links" column.
@pytest.hookimpl(optionalhook=True)
def pytest_html_results_table_header(cells):
    cells.insert(2, "<th>Description</th>")
    cells.insert(3, "<th>Bug</th>")
    cells.pop()


# Fills the "Description" column, and the "Bug" column with the link to the bug's GitHub issue, and removes the "Links" cell.
@pytest.hookimpl(optionalhook=True)
def pytest_html_results_table_row(report, cells):
    cells.insert(2, f"<td>{html.escape(getattr(report, 'description', ''))}</td>")
    link = ISSUE_LINK.search(getattr(report, "wasxfail", ""))
    issue = f'<a href="{link.group()}" target="_blank">#{link.group().rsplit("/", 1)[1]}</a>' if link else ""
    cells.insert(3, f"<td>{issue}</td>")
    cells.pop()


# Builds the donut chart of the results as an SVG.
def donut(totals: Counter) -> str:
    total = sum(totals.values()) or 1
    radius, circumference, offset, parts = 70, 2 * math.pi * 70, 0.0, []
    for outcome in COLORS:
        length = circumference * totals[outcome] / total
        if length:
            parts.append(f'<circle r="{radius}" cx="90" cy="90" fill="none" stroke="{COLORS[outcome]}" stroke-width="26" '
                         f'stroke-dasharray="{length} {circumference - length}" stroke-dashoffset="{-offset}" '
                         f'transform="rotate(-90 90 90)"/>')
            offset += length
    rate = round(100 * totals["passed"] / total)
    return (f'<svg width="180" height="180" viewBox="0 0 180 180">'
            f'<circle r="{radius}" cx="90" cy="90" fill="none" stroke="#EEF1F6" stroke-width="26"/>{"".join(parts)}'
            f'<text x="90" y="88" text-anchor="middle" font-size="30" font-weight="700" fill="#1F2937">{rate}%</text>'
            f'<text x="90" y="110" text-anchor="middle" font-size="12" fill="#6B7280">passed</text></svg>')


# Builds the results bar of one page.
def bar(counts: Counter) -> str:
    total = sum(counts.values()) or 1
    return '<div class="dp-bar">' + "".join(
        f'<div style="width:{100 * counts[o] / total}%;background:{COLORS[o]}"></div>' for o in COLORS if counts[o]) + "</div>"


# Adds the chart, the totals and the results per page above the results table.
@pytest.hookimpl(optionalhook=True)
def pytest_html_results_summary(prefix, summary, postfix, session):
    totals = sum(results.values(), Counter())
    minutes, seconds = divmod(int(time.time() - started), 60)
    legend = "".join(f'<div><span class="dp-dot" style="background:{COLORS[o]}"></span>{LABELS[o]}: <b>{totals[o]}</b></div>'
                     for o in COLORS)
    kpis = "".join(f'<div class="dp-kpi"><b style="color:{color}">{value}</b><span>{label}</span></div>' for value, label, color in (
        (sum(totals.values()), "Tests", "#1F4E9E"), (totals["passed"], "Passed", COLORS["passed"]),
        (totals["failed"] + totals["error"], "Failed", COLORS["failed"]), (f"{minutes}:{seconds:02d}", "Duration", "#1F2937")))
    rows = "".join(f'<tr><td>{html.escape(page)}</td><td>{sum(c.values())}</td><td>{c["passed"]}</td>'
                   f'<td>{c["failed"] + c["error"]}</td><td>{c["xfailed"]}</td><td>{c["skipped"]}</td><td>{bar(c)}</td></tr>'
                   for page, c in sorted(results.items()))
    prefix.append(STYLE + f"""
      <div class="dp-cards">
        <div class="dp-card dp-donut">{donut(totals)}<div class="dp-legend">{legend}</div></div>
        <div class="dp-card"><div class="dp-kpis">{kpis}</div></div>
        <div class="dp-card"><table class="dp-pages">
          <tr><th>Page</th><th>Tests</th><th>Passed</th><th>Failed</th><th>Known bugs</th><th>Skipped</th><th></th></tr>{rows}
        </table></div>
      </div>""")
