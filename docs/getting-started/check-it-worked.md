---
title: Check it worked
parent: Getting started
nav_order: 4
---

# Check it worked

This page lists three quick checks that the install and the setup are complete.

## Three checks

1. Type `/plugin` in Claude Code. It lists **proofline** as enabled.
2. Run `/proofline:setup`. It ends with this line:

   ```text
   Ready: every required item is ok.
   ```

3. Type `/proofline:` in Claude Code. It lists these commands: `factory`, `setup`, `clarify`, `research`, `propose`, `plan`, `tests`, `build`, `verify`, `review`, `ship`.

## If a check fails

| Problem | Fix |
| --- | --- |
| `marketplace add` fails with a clone error | Check that git is installed and that the machine can reach github.com. |
| Doctor says **plugin hooks MISSING** | Restart Claude Code once. If that does not fix it, check that `/plugin` shows proofline as enabled. |
| Doctor says only `python3` is on PATH | Make `python` resolve, for example with `python-is-python3` or a symlink. The hooks call `python`. |
| `/proofline:` commands are missing after an update | Run `/plugin marketplace update proofline`, then restart. |

More problems and fixes are in [Troubleshooting]({{ site.baseurl }}{% link troubleshooting.md %}).

## Give it a first requirement

```text
/proofline:factory <requirement>
```

You can also pass a GitHub issue, such as `#42`, or the path to a brief file.

Choose a guide for the next step:

- [Start a new project]({{ site.baseurl }}{% link guides/new-project.md %})
- [Use it on an existing project]({{ site.baseurl }}{% link guides/existing-project.md %})
