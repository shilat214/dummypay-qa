import html
import json
import os
import re
import smtplib
from datetime import date
from email.message import EmailMessage

from utilities.bug_issues import RESULT_FILE
from utilities.report import FAILURES_FILE, SUMMARY_FILE

REPORT_FILE = "reports/report.html"
INVISIBLE = re.compile(r"[​-‏‪-‮⁦-⁩﻿]")
BLUE, GREEN, RED, PURPLE, AMBER, GREY = "#1F4E9E", "#2E9E5B", "#D64545", "#7C5CBF", "#E0A800", "#6B7280"


# Reads a JSON file of this run, or returns the default if the file was not written.
def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


# Everything the e-mail tells: the totals, the bugs the bot documented, the pull request and other failures.
def run_facts() -> dict:
    totals = read(SUMMARY_FILE, {})
    bot = read(RESULT_FILE, {"new_bugs": [], "pull_request": None})
    return {
        "name": "nightly run" if os.environ.get("GITHUB_EVENT_NAME") == "schedule" else "test run",
        "passed": totals.get("passed", 0),
        "failed": totals.get("failed", 0) + totals.get("error", 0),
        "xfailed": totals.get("xfailed", 0),
        "skipped": totals.get("skipped", 0),
        "bugs": bot["new_bugs"],
        "pull_request": bot["pull_request"],
        "other": len([f for f in read(FAILURES_FILE, []) if not f["assertion"]]),
    }


# The subject line: the run, its number and date (so every run is a new e-mail thread), and whether everything passed.
def subject(facts: dict) -> str:
    result = "all checks passed" if not facts["failed"] else f"{facts['failed']} failed"
    number = os.environ.get("GITHUB_RUN_NUMBER", "")
    return f"DummyPay {facts['name']} #{number} ({date.today():%d %b %Y}): {result}"


# A short note on one bug the bot documented.
def bug_note(bug: dict) -> str:
    note = "existing issue" if bug.get("existing") else "new issue"
    return note if bug["marked"] else f"{note}, mark it by hand"


# The plain-text version, for mail apps that do not show HTML.
def text_body(facts: dict, run_url: str, report_url: str) -> str:
    lines = [subject(facts),
             f"Passed: {facts['passed']} | Failed: {facts['failed']} | Known bugs: {facts['xfailed']} | "
             f"Skipped: {facts['skipped']}"]
    if facts["bugs"]:
        lines.append("\nFailed checks documented by the bot:")
        lines += [f"- #{b['number']} {b['title']} ({bug_note(b)})\n  {b['url']}" for b in facts["bugs"]]
    if facts["pull_request"]:
        lines.append(f"\nPull request with the new xfail marks, to review:\n{facts['pull_request']}")
    if facts["other"]:
        lines.append(f"\nFailures that are not a failed check (an error or timeout in the test): {facts['other']}")
    if report_url:
        lines.append(f"\nFull report: {report_url}")
    lines.append(f"Run in GitHub Actions: {run_url}")
    return "\n".join(lines)


# One coloured number box of the summary row.
def tile(label: str, value: int, colour: str) -> str:
    return (f'<td width="25%" style="padding:6px"><div style="background:#fff;border-radius:10px;border-top:4px solid {colour};'
            f'padding:14px 10px;text-align:center">'
            f'<div style="font-size:28px;font-weight:bold;color:{colour}">{value}</div>'
            f'<div style="font-size:13px;color:{GREY}">{label}</div></div></td>')


# A titled white box with some content.
def box(title: str, content: str) -> str:
    return (f'<div style="background:#fff;border-radius:10px;padding:16px 20px;margin-top:14px">'
            f'<div style="font-size:15px;font-weight:bold;color:{BLUE};margin-bottom:8px">{title}</div>{content}</div>')


# A link in the brand colour.
def link(url: str, text: str) -> str:
    return f'<a href="{html.escape(url)}" style="color:{BLUE}">{html.escape(text)}</a>'


# The HTML version: a coloured summary, the bot's work and a button that opens the full report.
def html_body(facts: dict, run_url: str, report_url: str) -> str:
    ok = not facts["failed"]
    status, colour = ("All checks passed", GREEN) if ok else (f"{facts['failed']} failed", RED)
    parts = [
        f'<div style="background:{BLUE};color:#fff;padding:20px 24px;border-radius:12px">'
        f'<div style="font-size:20px;font-weight:bold">DummyPay {facts["name"]}</div>'
        f'<span style="display:inline-block;margin-top:8px;background:{colour};color:#fff;border-radius:12px;'
        f'padding:3px 12px;font-size:13px;font-weight:bold">{status}</span></div>',
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:8px"><tr>'
        + tile("Passed", facts["passed"], GREEN) + tile("Failed", facts["failed"], RED)
        + tile("Known bugs", facts["xfailed"], PURPLE) + tile("Skipped", facts["skipped"], AMBER) + "</tr></table>",
    ]
    if facts["bugs"]:
        items = "".join(f'<li style="margin-bottom:6px">{link(b["url"], "#" + str(b["number"]) + " " + b["title"])} '
                        f'<span style="color:{GREY}">({bug_note(b)})</span></li>' for b in facts["bugs"])
        parts.append(box("Bugs documented by the bot", f'<ul style="margin:0;padding-left:20px">{items}</ul>'))
    if facts["pull_request"]:
        parts.append(box("Pull request to review",
                         "The new xfail marks are waiting for approval: "
                         + link(facts["pull_request"], "open the pull request")))
    if facts["other"]:
        parts.append(box("Check the tests",
                         f'{facts["other"]} failure(s) are not a failed check (an error or timeout in the test).'))
    if report_url:
        parts.append(f'<div style="text-align:center;margin:22px 0 6px"><a href="{html.escape(report_url)}" '
                     f'style="background:{BLUE};color:#fff;text-decoration:none;font-weight:bold;padding:12px 28px;'
                     f'border-radius:8px;display:inline-block">Open the full report</a></div>')
    parts.append(f'<div style="text-align:center;font-size:12px;color:{GREY};margin-top:10px">'
                 f'{link(run_url, "This run in GitHub Actions")}</div>')
    return (f'<div style="background:#F4F6FA;padding:20px;font-family:Segoe UI,Arial,sans-serif;color:#1F2937">'
            f'<div style="max-width:600px;margin:0 auto">{"".join(parts)}</div></div>')


# A secret as typed, without the invisible direction marks that copying from a Hebrew page can add.
def setting(name: str) -> str:
    return INVISIBLE.sub("", os.environ.get(name, "")).strip()


# Sends the summary of the run by e-mail, with a link to the published report (or the report attached).
def main():
    sender, to = setting("MAIL_USERNAME"), setting("MAIL_TO")
    password = setting("MAIL_PASSWORD").replace(" ", "")
    if not sender or not password or not to:
        print("Notify: no e-mail settings - nothing sent.")
        return
    run_url = (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}"
               f"/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}")
    report_url = setting("REPORT_URL")
    facts = run_facts()
    mail = EmailMessage()
    mail["Subject"], mail["From"], mail["To"] = subject(facts), sender, to
    mail.set_content(text_body(facts, run_url, report_url))
    mail.add_alternative(html_body(facts, run_url, report_url), subtype="html")
    if not report_url and os.path.exists(REPORT_FILE):
        with open(REPORT_FILE, "rb") as report:
            mail.add_attachment(report.read(), maintype="text", subtype="html", filename="DummyPay-report.html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as server:
        server.login(sender, password)
        server.send_message(mail)
    print(f"Notify: summary sent to {to}" + (f", with a link to {report_url}." if report_url else ", with the report attached."))


if __name__ == "__main__":
    main()
