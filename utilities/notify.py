import json
import os
import re
import smtplib
from email.message import EmailMessage

from utilities.bug_issues import RESULT_FILE
from utilities.report import FAILURES_FILE, SUMMARY_FILE

REPORT_FILE = "reports/report.html"
INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")


# Reads a JSON file of this run, or returns the default if the file was not written.
def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


# The e-mail text: the totals of the run, the new bugs the bot documented, and what a person has to check.
def message(run_url: str) -> str:
    totals = read(SUMMARY_FILE, {})
    bot = read(RESULT_FILE, {"new_bugs": [], "pull_request": None})
    other = [f for f in read(FAILURES_FILE, []) if not f["assertion"]]
    failed = totals.get("failed", 0) + totals.get("error", 0)
    lines = [f"DummyPay nightly run: {'all checks passed' if not failed else f'{failed} failed'}",
             f"Passed: {totals.get('passed', 0)} | Failed: {failed} | Known bugs: {totals.get('xfailed', 0)} | "
             f"Skipped: {totals.get('skipped', 0)}"]
    if bot["new_bugs"]:
        lines.append("\nFailed checks documented by the bot tonight:")
        lines += [f"- #{b['number']} {b['title']}{' (existing issue)' if b.get('existing') else ' (new issue)'}"
                  f"{'' if b['marked'] else ' - mark it by hand'}\n  {b['url']}" for b in bot["new_bugs"]]
    if bot["pull_request"]:
        lines.append(f"\nPull request with the new xfail marks, to review:\n{bot['pull_request']}")
    if other:
        lines.append(f"\nFailures that are not a failed check (an error or timeout in the test) - check the test: {len(other)}")
    lines.append(f"\nRun and full report: {run_url}")
    return "\n".join(lines)


# A secret as typed, without the invisible direction marks that copying from a Hebrew page can add.
def setting(name: str) -> str:
    return INVISIBLE.sub("", os.environ.get(name, "")).strip()


# Sends the summary of the run by e-mail, with the HTML report attached.
def main():
    sender, to = setting("MAIL_USERNAME"), setting("MAIL_TO")
    password = setting("MAIL_PASSWORD").replace(" ", "")
    if not sender or not password or not to:
        print("Notify: no e-mail settings - nothing sent.")
        return
    run_url = (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}"
               f"/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}")
    text = message(run_url)
    mail = EmailMessage()
    mail["Subject"], mail["From"], mail["To"] = text.splitlines()[0], sender, to
    mail.set_content(text)
    if os.path.exists(REPORT_FILE):
        with open(REPORT_FILE, "rb") as report:
            mail.add_attachment(report.read(), maintype="text", subtype="html", filename="DummyPay-report.html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as server:
        server.login(sender, password)
        server.send_message(mail)
    print(f"Notify: summary and report sent to {to}.")


if __name__ == "__main__":
    main()
