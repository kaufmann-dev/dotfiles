---
name: revisit
description: Revisit a project built earlier by a weaker model and bring the whole of it to the standard you would have reached building it yourself from the start. Use only when the user explicitly invokes this skill.
---

# Revisit

A weaker model built this project. Make it what it would be if you had built it from the start: the
same purpose, done as well as you can do it. The existing code shows what the user wanted. It does
not show how it should be done, so do not take its structure, features, or interface as settled
just because they are there.

This covers the whole project, not only its code: whether it does its job, how it is to use, how it
looks, how it is built, and how it is documented. Finding bugs is part of the work, but a project
can be free of bugs and still be far from what you would have made.

## 1. Understand what it is for

- Read the documentation, agent instructions, and Git history to learn who uses the project, for
  what, and what the user asked for along the way. Later fixes and reversals often record
  a decision the user made; keep those decisions.
- Read the source itself, all of it when the size allows. In a large project, read the core paths
  completely and sample the rest.
- Run it and use it the way its user would, with realistic input: open the screens, run the
  commands, call the API. Many weaknesses only show in use. Use test data and never write to
  production data or live services.
- Run the existing checks and note what already fails.

If the project cannot be run, say why and continue from the code.

## 2. Compare it with what you would build

Before listing problems, decide how you would build this project today for the same user: its main
workflow, features, data model, architecture, dependencies, and interface. Then compare. Starting
from the existing code instead leads to small polish on a design you would not have chosen.

Look for gaps in:

- **Purpose:** the main task is incomplete, awkward, or solved only for the easy case; something
  the user would obviously expect is missing; features nobody needs get in the way.
- **Correctness:** wrong results, swallowed errors, lost data, unhandled realistic input, security
  holes, stubs and placeholders presented as finished.
- **Design:** the wrong data model or boundaries, several ways of doing one thing, hand-written
  code where the platform or an existing dependency does it better.
- **Bloat:** security measures without a realistic threat, handling for states that cannot occur,
  retries and fallbacks without a reason, abstractions with one use, options nobody sets, tests of
  trivial code, comments that restate the code, unused code, files, and dependencies. Delete these
  instead of tidying them, but first check that nothing uses them indirectly, such as configuration,
  dynamic imports, or CI, and that they do not guard against something that really happens.
- **Experience:** generic or inconsistent interface, unclear wording, missing feedback, unhelpful
  errors, slow common actions.
- **Upkeep:** outdated or abandoned dependencies, tests that assert nothing useful, important logic
  without tests, documentation that is wrong or padded.

For each gap, judge what closing it is worth to the user. Leave alone what you would have
written much the same way; different is not better, and a good part of the project may be fine.
Where the foundation is wrong, replace it instead of patching around it, up to rewriting a part
or the whole project when that is the simpler way to a good result.

## 3. Share the verdict, then start

Tell the user briefly what the project does well, what holds it back most, and what you will change,
in order. Then carry on without waiting for approval. Ask first only when a change would:

- remove or fundamentally change a feature the user may rely on;
- switch the language, framework, or database, or add a paid or external service;
- risk losing existing data, or need a migration that cannot be undone;
- break something outside the repository that depends on it, such as a published package, a public
  API, or links others use.

Put these into one question and continue with everything that does not depend on the answer.

## 4. Do the work

- Keep a task list of the planned changes and work through all of it. Start with the foundation,
  then behavior, then the interface, then documentation, so that later work is not redone.
- Before restructuring behavior that has no tests, record what it does now, with a test or saved
  output, so that you can tell an intended change from an accident.
- Finish each change everywhere it applies and remove what it replaces. Do not leave the old and
  the new way side by side.
- Existing user data and deployment configuration must keep working.
- Add a missing feature only when the project's purpose clearly calls for it. List other ideas in
  the report instead of building them.
- For an interface, follow `ui-design-principles`. Invoking this skill counts as an explicit request
  to apply its personal visual defaults, except where the project has a deliberate visual identity:
  a brand, a `DESIGN.md`, or a style the user asked for. The result should look carefully designed
  for this product, not merely tidied.
- Use `readme-md` and `agents-md` for those files when they need work.
- Commit each coherent change separately so that the user can review or revert it alone. This
  replaces the single commit at the end. Do not push or deploy.

## 5. Look at it again

When the list is done, run the project's checks, then use the project again from the start as its
user would, including the screens or commands you changed. Compare the result with what you set out
to build in step 2, not with the state you found. If you would still not be content to have made
it, fix what is missing and look again. Stop when only matters of taste remain.

## Report

Keep it short and write it for someone who has not followed the work:

- what is better now for the person using the project, most important first;
- what changed underneath, and any behavior that is now different;
- what you checked by running it, and what you could not check;
- open decisions, manual steps such as a deployment or migration, and ideas you did not build.
