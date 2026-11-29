import json
import os
import re

import requests

from utilities.report import ISSUE_LINK, KNOWN_BUGS_FILE

API = "https://api.github.com"
BOT_LABEL = "bug-bot"
TEST_ID = re.compile(r"<!-- test-id: (.+?) -->")
XPASS_NOTE = "<!-- xpass -->"
CODE = "`" * 3


# Sends one request to the GitHub API of this repository, with the workflow's token.
def github(method: str, path: str, **kwargs):
    r = requests.request(method, f"{API}/repos/{os.environ['GITHUB_REPOSITORY']}{path}", timeout=30, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}, **kwargs)
    r.raise_for_status()
    return r.json() if r.content else None


# Creates the bot's labels if the repository does not have them yet.
def ensure_labels():
    existing = {label["name"] for label in github("GET", "/labels", params={"per_page": 100})}
    for name, color in ((BOT_LABEL, "7C5CBF"), ("needs-triage", "E0A800")):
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


# The body of a new issue: a Jira-style bug report; the human parts are left "to complete in triage".
def issue_body(bug: dict, run_url: str) -> str:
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
{todo} (add a screenshot or a short video)
Report, screenshots and traces of the run that found it: {run_url} (artifact "test-report")

## Root cause
{todo}

## Suggested fix
{todo}

## Linked test
[`{bug['test']}`]({test_url}) (marked xfail)

{TEST_ID.pattern.replace('(.+?)', test_key(bug['test']))}"""


# Opens an issue for every new known bug and notes on its issue when a known bug seems fixed (XPASS).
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


if __name__ == "__main__":
    main()