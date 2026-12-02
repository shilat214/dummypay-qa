# DummyPay - UI test automation (Playwright + pytest, Page Object Model)

Final project for the QA Automation course. Target: https://dummypay.vercel.app/

## Structure
```
pages/        one Page Object per page (+ base_page.py)
tests/        test modules per page, conftest.py (fixtures, screenshot on failure)
utilities/    config (.env), test data, API client, money helpers, report.py (HTML report customisation),
              bug_issues.py (bug bot), notify.py (nightly summary by e-mail)
docs/         STP (PDF) and STD of all pages (Excel)
.github/      CI workflow, CODEOWNERS, PR template, bug report issue template
pytest.ini    markers, HTML report, screenshots and traces on failure
```

## Setup
```powershell
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
copy .env.example .env      # then fill in the two users
```
Register the two users **once, manually** (sign-up is not automated, per the instructor) with
non-real addresses, e.g. `name@test.dummypay.dev`, and put them in `.env`.
Secrets live only in `.env` (git-ignored) and in GitHub Secrets.

## Run
```powershell
python -m pytest -m smoke                    # fast sanity suite
python -m pytest -m regression               # full functional suite
python -m pytest -m "regression or nightly"  # everything
python -m pytest -m negative                 # only negative tests
python -m pytest tests/test_cards.py         # one page
python -m pytest --headed --slowmo 300       # watch the browser
python -m pytest --runxfail                  # run known-bug tests as normal tests
```

## Markers
| marker | meaning | when it runs in CI |
|---|---|---|
| smoke | fast critical checks | every pull request |
| regression | full functional suite | every merge to main |
| nightly | slow / data-changing (real transfers, real-time notifications) | nightly schedule (with regression) |
| positive / negative | happy path / invalid input | filter only |

## Test report
`reports/report.html` - one self-contained file:
* summary: donut chart, totals and a table per page (tests, passed, failed, known bugs, skipped);
* a **Description** column (the comment above each test) and a **Bug** column with a link to
  the GitHub issue of each known bug;
* a screenshot for every failed test (the bug bot also adds the screenshot of a known bug to its GitHub issue).

Traces are kept for failed tests that use pytest-playwright's own `page` fixture (login and
forgot-password pages): `test-results/`, open with `python -m playwright show-trace <trace.zip>`.
In CI the report, screenshots and traces are uploaded as the `test-report` artifact. Every run on `main`
(not PR runs) also publishes its report and screenshots in a folder of its own on the report site,
`https://shilat214.github.io/dummypay-qa/runs/<run number>/`, so an old e-mail still opens its own run
(the last 30 runs are kept). The main address https://shilat214.github.io/dummypay-qa/ opens the last run.
The test accounts' e-mail addresses are hidden in the screenshots and in the error texts, because the site is public.

## Known bugs and GitHub Issues
A test that finds a real bug in the site is kept and marked as a known bug:
```python
@pytest.mark.xfail(reason="Known bug: the same card can be added twice https://github.com/shilat214/dummypay-qa/issues/22",
                   strict=True, raises=AssertionError)
```
* `reason` = a short description, then the link to the bug's issue (the report shows it in the Bug column).
* `strict=True`: if the bug is fixed and the test passes, the run fails, so the mark is removed.
* `raises=AssertionError`: only a failed check counts as the bug, not a timeout or a broken locator.

**Bug bot** (`utilities/bug_issues.py`) runs in CI after the tests (on main and nightly, not on pull requests):
* opens one GitHub issue for every new known bug, with labels `bug`, `bug-bot`, `needs-triage`;
* never opens the same bug twice: it finds the existing issue by the link in the `reason`,
  or by a hidden `<!-- test-id: ... -->` line in the issue (one issue per test, also for parametrized tests);
* when a known-bug test starts to pass, it comments on the issue that the bug may be fixed.

**Nightly: new failures are documented automatically.** In the nightly run (and a manual run):
1. Every failed test is run once more (`--reruns 1`), so a flaky test that passes on the second try is not a bug.
2. For every test that still fails on a check (`AssertionError`), the bot opens an issue (label `auto-detected`)
   with the screenshot of the failure, and adds `@pytest.mark.xfail(reason="... <issue link>", strict=True, raises=AssertionError)` above the test.
3. It commits the new marks to a branch `bot/known-bugs-<run>` and opens a pull request.
4. The report is published on the report site (GitHub Pages), and a summary (totals, new bugs, the pull request) is e-mailed
   to the team with a button that opens the report (every night; in a manual run only when *send_email*
   is ticked). In a manual run on another branch the page is not updated, so the report is attached instead.

In the morning a person reviews the pull request: merge if the failures are real bugs in the site,
close it (and the issue) if a failure is a problem in the test. An error or timeout in the test is not
marked; a failing case of a parametrized test gets an issue but is marked by hand.
A pull request opened by the bot does not start the checks: close and reopen it to run them.

**Triage** (the person who owns the page): complete Priority, Severity, Finding type, steps,
root cause and suggested fix (the bot already added the screenshot), remove `needs-triage`, and add the issue link to the
test's `reason`.

**Manual bugs** (found without a test): *Issues -> New issue -> Bug report* - the same fields as
the bot's issues; Linked test = `Manual`.

## Design decisions
* Sign-in is done **once per session** and the session is re-used (`storage_state`), because
  DummyPay rate-limits sign-ins. The API client also signs in once per session.
* **UI or API - whatever is simpler.** Tests check the UI; the REST API is used only where it is
  simpler and more reliable: reading the expected values from the server (balances, totals, rates,
  transactions), preparing data (e.g. adding cards before the card-limit test) and deleting test
  cards / bank accounts before and after each test.
* Money is fictional; transfers are tiny (1 unit) between the two test users.
* `test_zz_sign_out.py` runs last and is the only test that signs out (as user2):
  signing out invalidates that user's other sessions.
* Exchange rates are real and change, so tests never hard-code amounts: the expected value is read
  from the server at test time and compared with what the page shows.
* Sign-up is **not** automated (per the instructor); the two test users are registered manually.

## Documents (`docs/`)
* `DummyPay_STP.pdf` - test plan.
* `DummyPay_STD.xlsx` - test cases of every page (one sheet per page, automated and manual), with a summary sheet.

## GitHub setup (code review protection)
1. Create the repo, push `main`, add team members under *Settings -> Collaborators*.
2. *Settings -> Branches -> Add rule* for `main`: require a pull request, require 1 approval,
   require review from Code Owners, require status check **tests**, block force pushes.
3. Edit `.github/CODEOWNERS` with the real usernames.
4. *Settings -> Secrets and variables -> Actions*: add `USER1_EMAIL`, `USER1_PASSWORD`, `USER2_EMAIL`, `USER2_PASSWORD`.
   The public API key from the assignment is used by default (override with `DUMMYPAY_ANON_KEY` if needed).
   The bug bot uses the built-in `GITHUB_TOKEN` (the workflow has `contents`, `issues` and `pull-requests: write`).
5. *Settings -> Actions -> General -> Workflow permissions*: tick **Allow GitHub Actions to create and approve pull requests**.
6. E-mail: add the secrets `MAIL_USERNAME` (a Gmail address that sends the summary), `MAIL_PASSWORD`
   (a Gmail *app password* of that account, not its normal password) and `MAIL_TO` (the team's addresses,
   separated by commas). Without them the summary is skipped.
7. Report site: *Settings -> Pages -> Build and deployment -> Source*: **Deploy from a branch**, branch `gh-pages`,
   folder `/ (root)` (the repo must be public). The branch is created by the first run on `main`.
