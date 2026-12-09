---
title: Changelog
nav_order: 9
---

# Changelog

This page gives a one-line summary of each release. The current version is **1.9.1**.

The full text of every release is in [`CHANGELOG.md` on GitHub](https://github.com/lakshitha-dev/proofline/blob/main/CHANGELOG.md).
Releases are listed on the [GitHub releases page](https://github.com/lakshitha-dev/proofline/releases).

To move to the newest version, see [Updating]({{ site.baseurl }}{% link updating.md %}).

| Version | Date | What changed |
| --- | --- | --- |
| 1.9.1 | 9 December 2026 | **Setup work in one task.** A `config`, `setup`, `scaffold` or `docs` task may list up to four non-test files. The scorecard shows the first-try rate by task size. |
| 1.9.0 | 9 December 2026 | **Proof early.** Path first: the first route and the first screen exist in the early waves. Each API or browser test is mapped to a task that can pass it. Locators are counted in the approved mockup. |
| 1.8.2 | 8 December 2026 | **Faster builds.** A finished task runs only its own tests. Tests that need a running app run once per wave, at the checkpoint. |
| 1.8.1 | 7 December 2026 | **Fewer prompts.** The guard asks only for your decisions. Policy checks answer the agent with a reason. |
| 1.8.0 | 7 December 2026 | **The Proofline Tracker.** One live page per project, from setup to the last run. It replaces Mission Control. |
| 1.7.1 | 3 December 2026 | Research uses Context7 and the web only. The architecture page and diagrams match 1.7. |
| 1.7.0 | 3 December 2026 | **The living mockup.** One mockup and one link per requirement, with recorded feedback and a path for each way the mockup changes. |
| 1.6.0 | 3 December 2026 | **The factory is now Proofline.** Renamed from `fde-factory`. Setup, the machine check and one-phase commands were added. |
| 1.5.0 | 3 December 2026 | **Proof you can see.** Traceability, the evidence pack and the scorecard. |
| 1.4.0 | 3 December 2026 | **UI judged on the built app.** Design tokens, fidelity to the mockup, accessibility checks and the user-tester. |
| 1.3.0 | 3 December 2026 | **Tests you can trust.** Red for the right reason, flaky tests refused, the test lint and the quality gates. |
| 1.2.0 | 3 December 2026 | **Accuracy.** Micro-tasks of one file and at most 60 changed lines, each verified before it counts as done. |
| 1.1.0 | 2 December 2026 | **From requirement to approved mockup.** The clarify record, the proposal checks and the mockup brief. |
| 1.0.0 | 2 December 2026 | **The first release.** One requirement in, a tested pull request out, with scripts deciding when work may move on and a person approving every gate. |

## Settings that changed between versions

- **1.9.1.** `"task_limits": {"setup_files": 4}` is new. Set it to `1` to restore the one-file rule for setup tasks.
- **1.8.1.** A stored guard mode of `ask` that no person chose is read as the current default. A mode set with `guard-config` is kept as stored.
- **1.8.0.** `mission` is now an alias of `tracker`.
- **1.6.0.** Commands are `/proofline:<name>` and agents are `proofline:<role>`.
