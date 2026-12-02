import ast
import json
import os
import re
import subprocess
from pathlib import Path

import requests

from utilities.report import FAILURES_FILE, ISSUE_LINK, KNOWN_BUGS_FILE, SHOTS_DIR, shot_name

API = "https://api.github.com"
BOT_LABEL = "bug-bot"
TEST_ID = re.compile(r"<!-- test-id: (.+?) -->")
XPASS_NOTE = "<!-- xpass -->"
CODE = "`" * 3
AUTO_LABEL = "auto-detected"
RESULT_FILE = Path("reports/bot_result.json")


# Sends one request to the GitHub API of this repository, with the workflow's token.
def github(method: str, path: str, **kwargs):
    r = requests.request(method, f"{API}/repos/{os.environ['GITHUB_REPOSITORY']}{path}", timeout=30, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}, **kwargs)
    r.raise_for_status()
    return r.json() if r.content else None


# Creates the bot's labels if the repository does not have them yet.
def ensure_labels():
    existing = {label["name"] for label in github("GET", "/labels", params={"per_page": 100})}
    for name, color in ((BOT_LABEL, "7C5CBF"), ("needs-triage", "E0A800"), (AUTO_LABEL, "D64545")):
        if name not in existing:
            github("POST", "/labels", json={"name": name, "color": color})


# Every issue the bot opened before (open or closed), by the test it documents.
def bot_issues() -> dict:
    issues, page = {}, 1
    while True:
        batch = github("GET", "/issues", params={"labels": BOT_LABEL, "state": "all", "per_page": 100, "page": page})
        for issue in batch:
            found = TEST_ID.search(issue.get("body") or "")
            if found:
                issues[test_key(found.group(1))] = issue
        if len(batch) < 100:
            return issues
        page += 1


# The test a bug belongs to, without the parameters in brackets, so all cases of one test share one issue.
def test_key(test: str) -> str:
    return test.split("[")[0]


# The short text of the bug, without "Known bug:" and without the issue link.
def summary(reason: str) -> str:
    text = re.sub(r"https://\S+", "", reason).strip(" -")
    return re.sub(r"^known bug:\s*", "", text, flags=re.IGNORECASE)


# The screenshot and the report of this run on the report site, when the run publishes them there.
def attachments(test: str, run_url: str) -> str:
    run_page = os.environ.get("RUN_PAGE_URL", "").rstrip("/")
    if not run_page:
        return f"_To complete in triage._ (add a screenshot or a short video)\nThe run that found it: {run_url}"
    name = shot_name(test)
    site = run_page.split("/runs/")[0]
    shot = f"![Screenshot]({site}/shots/{name})\n" if (SHOTS_DIR / name).exists() else ""
    return f"{shot}Report of the run that found it: {run_page}/ (traces: {run_url}, artifact \"test-report\")"


# The body of a new issue: a Jira-style bug report; the human parts are left "to complete in triage".
def issue_body(bug: dict, run_url: str, note: str = "marked xfail") -> str:
    todo = "_To complete in triage._"
    repo_url = run_url.split("/actions/")[0]
    test_url = f"{repo_url}/blob/{os.environ.get('GITHUB_SHA', 'main')}/{bug['test'].split('::')[0]}#L{bug['line']}"
    return f"""## Details
| Field | Value |
|---|---|
| Issue type | Bug |
| Status | Open - needs triage |
| Priority | {todo} |
| Severity | {todo} |
| Finding type | {todo} |
| Component | {bug['page']} |
| Reporter | Bug bot (CI) |
| Reproducible | Always (automated test) |
| Environment | dummypay.vercel.app, Chromium (Playwright), test user user1 |

## Steps to reproduce
{todo}

## Expected result
{bug['expected'] or summary(bug['reason'])}

## Actual result
{CODE}
{bug['actual'] or 'The test failed as expected.'}
{CODE}

## Attachments
{attachments(bug['test'], run_url)}

## Root cause
{todo}

## Suggested fix
{todo}

## Linked test
[`{bug['test']}`]({test_url}) ({note})

{TEST_ID.pattern.replace('(.+?)', test_key(bug['test']))}"""


# Marks a test as a known bug: adds an xfail line with this reason above the test function. False if not found.
def add_xfail(test: str, reason: str) -> bool:
    path, name = Path(test.split("::")[0]), test_key(test).split("::")[-1]
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    for node in ast.walk(ast.parse("".join(lines))):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            first = min([d.lineno for d in node.decorator_list] + [node.lineno]) - 1
            indent = lines[node.lineno - 1][:node.col_offset]
            lines.insert(first, f"{indent}@pytest.mark.xfail(reason={json.dumps(reason)}, strict=True, raises=AssertionError)\n")
            path.write_text("".join(lines), encoding="utf-8")
            return True
    return False


# Runs one git command and stops the bot if it fails.
def git(*args: str):
    subprocess.run(["git", *args], check=True)


# Commits the new xfail marks to a new branch and opens a pull request for a person to review in the morning.
def open_pull_request(files: list[str], new_bugs: list[dict], run_url: str) -> str:
    branch = f"bot/known-bugs-{os.environ.get('GITHUB_RUN_ID', 'local')}"
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    git("switch", "-c", branch)
    git("add", *files)
    git("commit", "-m", "Bot: mark new failures of the nightly run as known bugs")
    git("push", "origin", branch)
    listed = "\n".join(f"- #{b['number']} {b['title']}{' (issue already existed)' if b['existing'] else ''}"
                       for b in new_bugs if b["marked"])
    body = (f"The nightly run found new failures. For each one the bot opened an issue (or used the test's open issue) "
            f"and marked the test as a known bug (xfail), with the issue link in the reason:\n\n{listed}\n\n"
            f"**Review:** merge if these are real bugs in the site. If a failure is a problem in the test, "
            f"close this pull request and the issue.\n\n"
            f"> A pull request opened by the bot does not start the checks: close and reopen it to run them.\n\n"
            f"Run: {run_url}")
    pull = github("POST", "/pulls", json={"title": "Bot: new failures of the nightly run marked as known bugs",
                                          "head": branch, "base": os.environ.get("GITHUB_REF_NAME", "main"),
                                          "body": body})
    return pull["html_url"]


# Documents every failed check: a new issue (or the test's open issue), an xfail mark, and a pull request with the marks.
def document_failures(issues: dict, run_url: str) -> dict:
    new_bugs, files = [], []
    for failure in json.loads(FAILURES_FILE.read_text(encoding="utf-8")) if FAILURES_FILE.exists() else []:
        key = test_key(failure["test"])
        existing = issues.get(key)
        if not failure["assertion"] or (existing and existing["state"] != "open"):
            continue
        note = ("not marked: a parametrized test, mark the failing case by hand" if failure["parametrized"]
                else "marked xfail by the bot in a pull request")
        issue = existing or github("POST", "/issues", json={
            "title": f"{failure['page']}: {key.split('::')[-1]} fails",
            "body": issue_body({**failure, "reason": "Found by the nightly run"}, run_url, note),
            "labels": ["bug", BOT_LABEL, "needs-triage", AUTO_LABEL]})
        issues[key] = issue
        reason = f"Known bug found by the nightly run: {failure['actual'].splitlines()[0][:100]} {issue['html_url']}"
        marked = not failure["parametrized"] and add_xfail(failure["test"], reason)
        if marked:
            files.append(failure["test"].split("::")[0])
        new_bugs.append({"number": issue["number"], "title": issue["title"], "url": issue["html_url"],
                         "marked": marked, "existing": bool(existing)})
        print(f"Bug bot: {'reused' if existing else 'opened'} #{issue['number']} for the failure {key}")
    pull_request = open_pull_request(sorted(set(files)), new_bugs, run_url) if files else None
    return {"new_bugs": new_bugs, "pull_request": pull_request}


# Opens an issue for every new known bug, notes when a known bug seems fixed (XPASS), and at night documents new failures.
def main():
    if not os.environ.get("GITHUB_TOKEN") or not KNOWN_BUGS_FILE.exists():
        print("Bug bot: no GitHub token or no results - nothing to do.")
        return
    bugs = json.loads(KNOWN_BUGS_FILE.read_text(encoding="utf-8"))
    run_url = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
    ensure_labels()
    issues = bot_issues()
    for bug in bugs:
        link = ISSUE_LINK.search(bug["reason"])
        issue = github("GET", f"/issues/{link.group().rsplit('/', 1)[1]}") if link else issues.get(test_key(bug["test"]))
        if bug["outcome"] == "xfailed" and issue is None:
            created = github("POST", "/issues", json={"title": f"{bug['page']}: {summary(bug['reason'])}",
                                                      "body": issue_body(bug, run_url),
                                                      "labels": ["bug", BOT_LABEL, "needs-triage"]})
            issues[test_key(bug["test"])] = created
            print(f"Bug bot: opened #{created['number']} for {test_key(bug['test'])}")
        elif bug["outcome"] == "xpassed" and issue and issue["state"] == "open":
            comments = github("GET", f"/issues/{issue['number']}/comments", params={"per_page": 100})
            if not any(XPASS_NOTE in (c.get("body") or "") for c in comments):
                github("POST", f"/issues/{issue['number']}/comments", json={
                    "body": f"The test passed in {run_url} (XPASS) - the bug may be fixed. Please check and close.\n{XPASS_NOTE}"})
                print(f"Bug bot: noted a possible fix on #{issue['number']}")
    if os.environ.get("AUTO_MARK") == "true":
        RESULT_FILE.write_text(json.dumps(document_failures(issues, run_url), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
