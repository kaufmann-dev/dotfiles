---
name: double-check
description: Go over a project that is already good and fix what an earlier agent missed, including bugs, unfinished parts, wrong documentation, and bloat, without redesigning it. Use only when the user explicitly invokes this skill.
---

# Double-check

This project is already good and the user likes it. An earlier agent may still have missed things.
Find those and fix them, and leave the rest as it is.

Treat the features, structure, dependencies, look, and wording as decided. The question is not how
you would have built it, but whether something in it is wrong, unfinished, or useless. Finding little
or nothing is a good result; never make changes just to have something to show.

Work through to the end without stopping. Do not ask questions, wait for approval, or hand decisions
back to the user: make the call yourself, and say in the report what you chose where it matters.

## 1. Get to know it

- Read the documentation, agent instructions, and Git history to learn what the project is for and
  what was decided on purpose.
- Read the source itself, all of it when the size allows. In a large project, read the core paths
  completely and sample the rest.
- Run the existing checks and note what already fails.
- Run the project and use it the way its user would, including unusual but realistic input. Use test
  data and never write to production data or live services. If it cannot be run, say why and continue
  from the code.

## 2. Look for what was missed

- **Bugs:** wrong results, swallowed errors, lost data, races, realistic input or states nobody
  handled.
- **Security:** holes someone could realistically use, exposed secrets, missing access checks.
- **Unfinished parts:** stubs, placeholders, features that only work in the easy case, changes made
  in one place but not in the others that needed them.
- **Rough edges in use:** missing feedback, unhelpful errors, unclear wording, broken layouts,
  inaccessible controls, one screen or command behaving unlike the rest.
- **Upkeep:** documentation that no longer matches the project, dependencies that are abandoned or
  have known vulnerabilities, important logic without tests.
- **Bloat:** things nobody would miss, because removing them changes nothing for the people who use
  or maintain the project. Looking unusual does not make something bloat.
  - Dead weight: unused code, files, assets, dependencies, settings, and scripts; commented-out
    code; leftovers of earlier versions.
  - Pointless tests: tests that cannot fail, repeat other tests, check the framework or a mock, or
    pin down trivial code or exact output nobody cares about.
  - Needless structure: abstractions, wrappers, and layers that only pass things along; options with
    one real value; hand-written code that the platform or an existing dependency covers; the same
    logic in several places.
  - Needless caution: handling for states that cannot occur, retries and fallbacks without a reason,
    security measures without a realistic threat.
  - Noise: comments that restate the code, padded documentation, logging nobody reads.

## 3. Make sure it is real

Before changing anything, confirm the problem:

- For a bug, reproduce it, or trace the exact path from a realistic trigger to the wrong result.
- For something to remove, search for indirect uses too: configuration, routes, templates, dynamic
  imports, CI, deployment, and outside users of a published package.
- When the reason for odd code is unclear, check the Git history; it may fix a real problem.

Drop matters of taste and anything you would only have written differently.

## 4. Fix it

- Make the smallest change that fully solves the problem, in the style of the code around it, and
  make it everywhere the problem occurs.
- Delete bloat rather than rewriting it, along with everything that only existed for it. Where code
  is needed but too complicated, replace it with the simplest version that does the same. Fewer lines
  are not the goal if the result is harder to read.
- Add a test when a fixed bug could realistically come back unnoticed.
- Commit each fix or kind of cleanup separately so that the user can review or revert it alone. Do
  not push or deploy.

Fix every confirmed problem, including when that means replacing a dependency, changing the data
model, or changing how something works or looks. Settle the unclear cases like this:

- Several fixes are possible: take the simplest one that fits the project.
- You cannot tell whether something is needed: keep it.
- A fix could lose existing data or break something outside the repository: do it in a way that
  avoids this, such as an additive migration or a compatible interface. If there is none, leave it
  and state the problem in the report.
- Adding features, removing ones that are used, and rebuilding the foundation are not part of this
  skill. If the foundation itself is wrong, say so in the report and name the `revisit` skill.

## 5. Check your own changes

Run the checks again and use the parts you changed. Read the complete diff once more: every change
must fix a problem you confirmed, and nothing else may behave differently.

## Report

Keep it short:

- what you fixed, most important first, and what each problem meant for the user;
- what you removed;
- what you checked by running it, and what you could not check;
- confirmed problems you did not fix, and why. State them as facts, not as questions or offers.

If you found nothing worth changing, say so plainly.
