# Test strategy

Tests are written **before** code, from the approved acceptance criteria, and they must fail first.
After the red gate the red tests are frozen: developers make them pass and never edit them.

## Test ids
Every test case in `testplan.md` has an id, and the **id appears in the test's name**. That is how
`test_results.py` matches results to the plan.

| Level | Id | Proves | Usual tool |
| --- | --- | --- | --- |
| unit | UT-n | one function or rule | xUnit, Vitest/Jest, pytest |
| integration | IT-n | a request through the real app and database | xUnit + WebApplicationFactory, Supertest, pytest + httpx |
| api | API-n | status codes and contract per endpoint (200/400/401/403/404/409) | same as integration |
| e2e | E2E-n | a user journey in the browser | Playwright Test in Edge |
| visual | VIS-n | the built screen matches the approved mockup | Playwright Test screenshots + checks |
| property | PBT-n | a rule holds for every generated input, not just the examples | fast-check, Hypothesis, FsCheck |

## Choose the right level
- `[UI]` ACs need at least one E2E or VIS test.
- Rules and data need IT/API tests. Add UT tests only for logic with many cases.
- `[RULE]` ACs (a calculation, validation or parser) need a **property** row (`PBT-n`, level `property`):
  state the invariant ("for any start <= end, days >= 1") and let the library generate inputs. When it
  fails, the shrunk input goes back to the developer as the bug report.
- Every endpoint an `api` task provides gets rows for **401** (no sign-in) and **403** (wrong role), and,
  when the proposal mentions tenants, an **other-tenant** row. `check_testplan` enforces this from the
  task's `Provides:` routes. Mark a deliberately open endpoint `(public)` in `Provides:` to skip it.
- Every edge case (EC-n) gets a row.

## Red for the right reason
Red tests must **run and fail because the behaviour is missing**. `tests_red` reads each failure message
and refuses a red test that fails because the harness is broken:

| Refused | Looks like |
| --- | --- |
| it does not compile | `error CS0246`, `error TS2304`, `SyntaxError` |
| an import fails | `ModuleNotFoundError`, `Cannot find module`, `Could not load file or assembly` |
| the app is not running | `ECONNREFUSED`, `Connection refused` |
| the browser is not installed | `Executable doesn't exist` |
| a fixture or setup step failed | `failed on setup`, `"beforeEach" hook` |

Accepted: assertion failures, a 404 from a route that does not exist yet, a locator that is not found,
`NotImplementedException`. So in the red phase:
- Test through public surfaces that already exist: HTTP routes (a new route returns 404 → the test fails),
  pages (a missing button → the locator times out → the test fails).
- In compiled languages, do not reference types that don't exist yet. A unit test that needs a new type
  is a `with-task` row: the developer writes it first inside the task.
- Never make a red test fail on purpose (`Assert.Fail`, `expect(false)`); it must fail because the
  behaviour is missing.

## .NET (xUnit)
- Integration tests use the project's fixture: `[Collection(PortalCollection.Name)]`, a primary
  constructor `(PortalFixture portal)`, `portal.As("sandra")` for a signed-in client, and the `Flow` helpers.
- Name: `IT_3_AC_2_Submitting_a_valid_enquiry_creates_one_lead`.
- Command preset: `factory.py tests-config --preset dotnet --target tests/OneFirm.Tests` (writes TRX).

## Node (Vitest or Jest)
- Name: `it('UT-4 AC-1: rejects an end date before the start date', …)`.
- Presets: `--preset vitest` or `--preset jest` (needs `jest-junit`).

## Python (pytest)
- Name: `def test_it_2_ac_1_manager_approves_request():`.
- Preset: `--preset pytest --target tests`.

## Playwright Test (E2E and visual)
When it is missing, the orchestrator installs it in the red phase (`npm i -D @playwright/test`) and the
test-engineer writes this config (Edge is installed, so no
browser download is needed):

```ts
import { defineConfig, devices } from '@playwright/test';
export default defineConfig({
  testDir: './e2e',
  testMatch: /.*\.spec\.ts/,
  retries: 0,              // a retry hides a flaky test; the factory runs tests several times itself
  failOnFlakyTests: true,
  use: { baseURL: process.env.WEB_URL ?? 'http://localhost:3000', trace: 'on-first-retry', screenshot: 'only-on-failure' },
  projects: [{ name: 'edge', use: { ...devices['Desktop Edge'], channel: 'msedge' } }],
  webServer: { command: 'npm run dev', url: 'http://localhost:3000', reuseExistingServer: true, timeout: 120_000 },
});
```
Preset: `factory.py tests-config --preset playwright --dir web`.

Rules (from playwright-pro's golden rules):
- Locate by role and name: `page.getByRole('button', { name: 'Submit request' })`. No CSS or id selectors
  unless nothing else works.
- A locator you act on must match one element. `getByLabel` and `getByText` match part of a text and ignore
  case, so `getByLabel('Email')` also matches "Email subject". Prefer a role with a name, add `exact: true`,
  or scope to the region (`page.getByRole('dialog').getByLabel('Email')`). Before the freeze, `set tests_red`
  counts each page-level locator with fixed text in every state of the approved mockup and reports the ones
  that match more than once or nowhere (`locator-check.json`). If the test's own data makes a reported
  locator unique, say so on its line: `// locator-ok: <reason>`; the evidence pack lists it.
- Never `waitForTimeout`; use web-first assertions (`await expect(locator).toBeVisible()`). The test lint
  refuses it.
- One behaviour per test; each test sets up its own data.
- Name: `test('E2E-2 AC-3: a manager approves a pending request', async ({ page }) => { … })`.
- Mock only external services, never your own API.

**Visual (VIS-n)**: `await expect(page).toHaveScreenshot('scr-1-empty-390.png', { maxDiffPixelRatio: 0.01,
animations: 'disabled', mask: [page.getByTestId('today')] })` at 1440, 768 and 390 wide. Mask what changes
by itself (dates, avatars). When a named person signs the UI review, the `*-snapshots/` baselines freeze:
changing the look afterwards needs `reopen`.

## Screens: states, keyboard, accessibility
- **States.** Each `STATE: SCR-n | <state> | #anchor` in the brief needs an e2e or visual row that names
  `SCR-n/<state>` in its Given / when / then. Reach the state the way a user would (no data, a routed
  error response, a slow response for loading), never through a test-only switch in the app.
- **Keyboard.** Each screen needs an e2e row naming it and the keyboard: Tab order follows reading order,
  focus is visible, Enter/Space activate, Escape closes overlays, no focus trap.
- **axe.** Scan each screen and state at 1440, 768 and 390 with `@axe-core/playwright` (WCAG 2.2 AA tags) and
  write each result to `<reports>/<SCR-n>-<state>-<width>.json`:
  ```ts
  const r = await new AxeBuilder({ page }).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();
  fs.writeFileSync(`e2e/a11y/SCR-1-empty-${w}.json`, JSON.stringify(r));
  expect(r.violations.filter(v => ['serious','critical'].includes(v.impact!))).toEqual([]);
  ```
  axe finds about half of accessibility problems; the keyboard rows and the aria snapshot
  (`toMatchAriaSnapshot`) cover part of the rest.
- **Fidelity and the inspector** are not tests you write: `factory.py ui-check` opens the approved mockup and
  the built screen at each width with `scripts/fidelity.mjs`, compares visible text, actions by role and
  name, and where blocks sit (score ≥ the floor, default 0.8), and runs the taste inspector on the built
  screens (0 FAIL). Configure where the app runs once: `factory.py ui-config --url http://localhost:3000
  --route SCR-1=/leave [--storage-state e2e/.auth/user.json]`.
- **Performance.** With `@lhci/cli` installed: `"lighthouse": {"cmd": "npx lhci collect --url=…",
  "reports": ".lighthouseci", "budget": {"performance": 0.9, "accessibility": 0.95, "lcp_ms": 2500,
  "cls": 0.1, "tbt_ms": 200, "js_kb": 350}}`.

## Test lint
`quality.py testlint` runs on the red tests at `tests_red` and on a task's `with-task` tests at `task done`.
It refuses:
- a test with no assertion (it cannot fail, so it proves nothing);
- an assertion on a constant (`expect(true).toBe(true)`, `Assert.Fail`, `assert False`);
- fixed sleeps (`waitForTimeout`, `time.sleep`, `Thread.Sleep`, `Task.Delay`);
- focused or skipped tests (`.only`, `.skip`, `fit`, `[Fact(Skip=...)]`, `@pytest.mark.skip`).

## Flaky tests
`tests_red` and `review` run the suite `flaky_runs` times (default 3). A test whose result changes between
runs of the same code is refused as flaky: make it deterministic (own data, web-first waits, a fixed
clock). The Playwright preset passes `--retries=0` so a retry cannot hide it.

## Frozen tests
- Red tests and the test plan are frozen at `tests_red`.
- A task's `with-task` tests are frozen at its `task done`, so a later task cannot weaken them. Give each task
  its own `with-task` test file: the test plan check refuses a file shared by two tasks.
- Unfreezing needs a human: `factory.py reopen tests --by <name> --reason "..."`.

## Quality gates (review)
Passing tests are not yet tests that prove. Task 0 adds the project's tools as dev dependencies (the human
approves them with the task list), and before tests are red the orchestrator records them:

```
factory.py quality-config --json '{
  "coverage": {"report": "coverage/coverage.cobertura.xml", "min_line": 80, "min_branch": 70},
  "mutation": {"cmd": "npx stryker run --incremental", "report": "reports/mutation/mutation.json", "min": 70},
  "security": [{"cmd": "semgrep scan --sarif -o semgrep.sarif", "report": "semgrep.sarif"}],
  "flaky_runs": 3, "revert_sample": 2}'
```

| Gate | Reads | Refuses when |
| --- | --- | --- |
| coverage | Cobertura XML (coverlet, coverage.py) or lcov (c8, istanbul), written by the test commands | line or branch coverage of the changed lines is under the minimum |
| mutation | Stryker's mutation-testing-report JSON, or a summary `{"killed", "survived"}` (mutmut) | the score on the changed files is under the minimum; the surviving mutants are listed so the test-engineer can write tests that kill them |
| security | SARIF from Semgrep, Gitleaks, osv-scanner or CodeQL | any `error`-level finding, or a `security-severity` of 7 or more |
| revert check | the project's test commands, in a throwaway git worktree | a task's red tests still pass with that task's commit reverted (checks the last `revert_sample` leaf tasks) |
| a11y | axe JSON results the e2e tests wrote, `{"a11y": {"reports": "web/e2e/a11y"}}` | a serious or critical violation, or a screen with no result |
| lighthouse | Lighthouse result JSON (`lhci collect`) | a score under the budget, or LCP, CLS, TBT or JS bytes over it |

**Installed means required.** When Task 0 has added Stryker or mutmut, `@axe-core/playwright` or `@lhci/cli`,
`tests_red` refuses until its gate is recorded.

Coverage and mutation look at the files of done code tasks; setup, config, scaffold and migration tasks are
proven by the ACs instead. The gates are frozen with the tests: `quality-config` is refused once tests are
red. A gate that is not configured is a warning, not a pass; it shows in the PR.

## Running and judging
- `factory.py set tests_red` lints the red tests, runs every configured command `flaky_runs` times, then
  requires: every red id found, every red test **failing for the right reason**, every existing test
  **passing**, and the same result on every run.
- `factory.py task done T3` requires the tests mapped to T3 to pass and its `with-task` tests to lint.
- `factory.py checkpoint` between waves: the app boots (smoke) and every test of the tasks done so far
  still passes, with no regression in existing tests. A task in a later wave waits for it.
- `factory.py set review` requires every planned test to pass on every run, no regressions, every task
  done, and the quality gates.
- Results land in `.factory/runs/<id>/test-results*.json`.
