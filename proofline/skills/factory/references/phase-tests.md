# Phase: Tests first (red)

Run mode of `/proofline:tests`, and step 5 of the full `/proofline:factory` run. The run is at `tasks_ready`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

1. **Harness first.** Red tests need a runner, so set it up now, before any task is built. If Playwright
   Test (or the unit framework) is missing, ask the human once, then install it yourself (for example
   `npm i -D @playwright/test` in `web/`). The test-engineer writes `playwright.config.ts`. Then record the
   commands: `F tests-config --preset dotnet --target <test project>`, `--preset playwright --dir web`,
   or `vitest`, `pytest`, `jest`. Make the test commands also write a coverage report (coverlet, c8,
   coverage.py).
   **Quality gates.** Task 0 adds the test-quality tools as dev dependencies (Stryker or mutmut, and a SARIF
   scanner such as Semgrep, Gitleaks or osv-scanner), listed in tasks.md so the human approves them with the
   tasks. Record them now, before tests are red (they freeze with the tests):
   `F quality-config --json '{"coverage": {...}, "mutation": {...}, "security": [...]}'`
   (format in `references/test-strategy.md`). A gate left out is a warning in the PR, not a pass.
2. Dispatch **proofline:test-engineer** (phase red) to write `testplan.md` and the red tests, following
   `references/test-strategy.md`.
3. `F set tests_red`. The script lints the red tests (no assertion, constant asserts, fixed sleeps,
   `.only`/`.skip`), runs the suite 3 times, and requires every red test to **fail for the right reason**
   (not a compile error, failed import, refused connection or broken fixture), every existing test to
   **pass**, the same result on every run (no flaky tests), and every AC covered: `[RULE]` ACs by a
   property test, each non-public endpoint by 401/403 (and other-tenant) rows. The red tests and the test
   plan are then frozen, and the spec and red tests are committed on the run branch `factory/<slug>`,
   together with the test harness they need (`playwright.config.*`, `vitest.config.*`, `jest.config.*`,
   `pytest.ini`, `conftest.py`, `e2e/support/`, `tests/support/`, `tests/helpers/`, `package.json` and the
   lockfile). A later edit to the harness shows as scope drift for the reviewer.
   **Before the tests run, the same gate checks two more things.**
   - The mapping: each `api` test is mapped to a task that can reach a route and each browser test to a task
     that can reach a `ui` task. A test mapped where it cannot pass is refused; one task holding most of the
     API and browser tests is a warning.
   - The locators: every page-level locator with fixed text is counted in each state of the approved mockup,
     with the project's own Playwright (`specs/<c>/locator-check.json`). A locator that matches more than one
     element, or none, is a warning in the output: send the list to the test-engineer and run the gate again,
     since after the freeze only a person can reopen a test. `"locator_check": "refuse"` in the project
     config makes a double match stop the gate; `"off"` skips the check. A check that could not run says so
     and the gate goes on.
