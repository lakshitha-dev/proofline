---
title: Concepts
nav_order: 4
has_children: true
---

# Concepts

These pages explain the ideas behind Proofline. Read them when you want to know why the factory behaves as it does.

| Page | What it explains |
| --- | --- |
| [The pipeline and its phases]({{ site.baseurl }}{% link concepts/pipeline.md %}) | The stages a requirement moves through, and what each one produces. |
| [Human gates]({{ site.baseurl }}{% link concepts/human-gates.md %}) | The decisions only a person can make, and how the factory knows a person made them. |
| [The living mockup]({{ site.baseurl }}{% link concepts/living-mockup.md %}) | One mockup at one link, from the first draft to the signed screens. |
| [Atomic tasks and tests first]({{ site.baseurl }}{% link concepts/atomic-tasks.md %}) | Why tasks are one file and 60 lines, and why tests come before code. |
| [Evidence]({{ site.baseurl }}{% link concepts/evidence.md %}) | The tracker, the evidence pack and the scorecard. |
| [The learning loop]({{ site.baseurl }}{% link concepts/learning-loop.md %}) | How a mistake becomes a lesson that later runs receive. |

## The one rule behind all of them

A model judges. A script decides.

Claude proposes each step. A Python script, `factory.py`, checks the evidence and decides whether the run may move on.
When the script refuses, the cause must be fixed. The gate cannot be argued with or worked around.
