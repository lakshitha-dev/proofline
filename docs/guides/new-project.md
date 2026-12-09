---
title: Start a new project
parent: Guides
nav_order: 1
---

# Start a new project

Use this guide when the folder is empty or contains only a README.
It takes you from an empty folder to a first pull request.

## 1. Create the repository and set up

```bash
mkdir leave-app && cd leave-app && git init
claude
```

```text
/proofline:setup
```

With no code yet, setup skips the test command.
The test-engineer sets up the test harness during the first run.
Setup ends with the link to your project's Proofline Tracker. Keep it open.

## 2. Give it the first requirement

Write what a user should be able to do, not how to build it:

```text
/proofline:factory A web app where staff request leave and their manager approves or rejects it.
Stack: .NET 10 API, React front end, Postgres.
```

For a bigger idea, write a brief in a file such as `docs/briefs/leave.md` and pass that path instead:

```text
/proofline:factory docs/briefs/leave.md
```

## 3. Answer the questions

The first run asks the most questions, because there are no earlier answers to reuse.
The questions cover who the users are, how they sign in, where the app runs, its data, other systems and tenancy.

Each question offers options and a recommendation.
You can reply "take the recommendation" for most of them.
Project-wide answers are saved for later runs.

## 4. Approve the mockup

You get one link to a clickable mockup.
Ask for changes screen by screen until it is right.
Then say "approve".

See [The living mockup]({{ site.baseurl }}{% link concepts/living-mockup.md %}) for how changes are recorded.

## 5. Let it build

The run creates the project skeleton, writes the tests, builds in waves and verifies.
A *wave* is a group of tasks that can be built at the same time.

Watch progress on the tracker. Phases fill in, running agents tick, and the journal says what happened.

## 6. Sign the screens and open the pull request

You sign each built screen, then you open the pull request when asked.
Work happens on the branch `factory/<slug>`, never on `main`.

## 7. Record how to run the app

Once the app exists, record how to start it and where each screen lives.
Later runs then check that the app boots, and they match screens against their mockups.
See [Tell it how to run your app]({{ site.baseurl }}{% link guides/existing-project.md %}#run-your-app).

{: .note }
Keep the first requirement small, such as one or two screens. Each later requirement is its own run on top of the code the first one built.
