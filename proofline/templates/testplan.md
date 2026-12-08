# Test plan: {{title}}

**Run:** {{run_id}}

Every AC has at least one test in phase `red`. A `red` test is written now, before any code, and must fail
until the code exists. A `with-task` test is a unit test the developer writes inside its task (test first),
used where a red test cannot compile yet. Test ids appear in the test's name so results can be matched.

| id | level | phase | AC | task | Given / when / then | file |
| --- | --- | --- | --- | --- | --- | --- |
| IT-1 | integration | red | AC-1 | T2 | Given ..., when ..., then ... | tests/... |
| E2E-1 | e2e | red | AC-1 | T4 | Given ..., when ..., then ... | e2e/... |
| UT-1 | unit | with-task | AC-2 | T3 | Given ..., when ..., then ... | tests/... |

Levels: `unit`, `integration`, `api`, `e2e`, `visual`. Security cases (401/403 per new endpoint, tenant
isolation) are ordinary rows tied to the AC they protect.
