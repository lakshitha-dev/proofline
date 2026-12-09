---
title: Home
layout: home
nav_order: 1
description: Proofline is a software factory that runs inside Claude Code as a plugin. It takes a requirement to a tested pull request with evidence.
permalink: /
---

# Proofline
{: .fs-9 }

Every change ships with its proof.
{: .fs-6 .fw-300 }

[Get started]({{ site.baseurl }}{% link getting-started/index.md %}){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[See a worked example]({{ site.baseurl }}{% link guides/worked-example.md %}){: .btn .fs-5 .mb-4 .mb-md-0 }

---

This page says what Proofline is, who it is for and how it works. It then points you to the page to read next.

## What it is

Proofline is a software factory that runs inside Claude Code as a plugin.
You give it a requirement.
It returns a tested pull request with the evidence that the change works.

The requirement can be a chat message, a GitHub issue or a brief file.
A *brief* is a short document that describes what you want built.

Three ideas hold it together:

- **Claude does the work** through 11 role agents: analyst, researcher, architect, designer, test-engineer, developers, reviewers and more.
- **Python scripts decide when work may move on.** A model cannot talk its way past a gate.
- **You make the decisions that matter.** You answer the open questions, approve a clickable mockup, sign each built screen and open the pull request.

A *gate* is a point where the work stops until a check passes or a person approves.
Every approval is Claude Code's own permission prompt, so a model can never approve for you.

## Who it is for

Proofline is for people who build software with Claude Code and want each change to arrive with its tests and its evidence.
It works on a new project and on a project that already has code and tests.

You need Claude Code, Python 3.10 or later and git.
See [Prerequisites]({{ site.baseurl }}{% link getting-started/prerequisites.md %}) for the full list.

## How it works

![The stages from requirement to pull request, with two human gates: approve the mockup, then sign the UI and open the PR]({{ "/images/requirement-to-pr.png" | relative_url }})

A requirement moves through these stages:

1. **Intake.** Proofline reads the requirement and checks it for injected instructions.
2. **Clarify.** It asks you numbered questions. Each question has options and a recommendation.
3. **Research.** It checks the current documentation for the libraries it will use.
4. **Proposal and mockup.** It writes a proposal and builds one clickable mockup. You approve it. This is gate 1.
5. **Atomic tasks.** It splits the work into small tasks, one file each.
6. **Tests first.** It writes the tests before the code. The tests must fail first.
7. **Build.** Developers build the tasks in waves, one commit per task.
8. **Verify.** It runs every test, compares the built screens with the mockup and uses the app as a person would.
9. **Review.** Two review passes run on a different model from the one that built the code.
10. **Hand-off.** You sign each built screen and open the pull request. This is gate 2.

Each stage moves on only when a script accepts its evidence.
Read [The pipeline and its phases]({{ site.baseurl }}{% link concepts/pipeline.md %}) for the detail.

## Where to go next

| You want to | Read |
| --- | --- |
| Install Proofline and set up a project | [Getting started]({{ site.baseurl }}{% link getting-started/index.md %}) |
| Start a project from an empty folder | [Start a new project]({{ site.baseurl }}{% link guides/new-project.md %}) |
| Use it on code you already have | [Use it on an existing project]({{ site.baseurl }}{% link guides/existing-project.md %}) |
| See one feature go from request to pull request | [A worked example]({{ site.baseurl }}{% link guides/worked-example.md %}) |
| Understand the ideas behind it | [Concepts]({{ site.baseurl }}{% link concepts/index.md %}) |
| Look up a command, a flag or a setting | [Reference]({{ site.baseurl }}{% link reference/index.md %}) |
| Fix a problem | [Troubleshooting]({{ site.baseurl }}{% link troubleshooting.md %}) |
| Know what it does not do | [Known gaps and limits]({{ site.baseurl }}{% link known-gaps.md %}) |
