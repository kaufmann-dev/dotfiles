---
name: debloat
description: Remove dead code, pointless tests, and needless complexity from a whole project or a given change without losing anything useful. Use only when the user explicitly invokes this skill.
---

# Debloat

Make the project as small and simple as it can be while it still does everything useful it does now.
Work on the files or change the user names, otherwise on the whole project.

## What counts as bloat

Something is bloat when nobody would miss it: removing it changes nothing for the people who use or
maintain the project. That the user never asked for something does not make it bloat, and neither
does looking unusual. Look for:

- **Dead weight:** unused code, files, assets, dependencies, settings, and scripts; commented-out
  code; leftovers of earlier versions.
- **Pointless tests:** tests that cannot fail, repeat other tests, check the framework or a mock, or
  pin down trivial code or exact output nobody cares about.
- **Needless structure:** abstractions, wrappers, layers, and files that only pass things along;
  options with one real value; hand-written code that the platform or an existing dependency covers;
  the same logic in several places.
- **Needless caution:** handling for states that cannot occur, retries and fallbacks without a
  reason, security measures without a realistic threat.
- **Noise:** comments that restate the code, padded or outdated documentation, logging nobody reads.

## Work

1. Learn what the project does and how it is used, and run its checks so you know what already fails.
2. Before removing something, make sure it is really unused or pointless. Search for indirect uses
   too: configuration, routes, templates, dynamic imports, CI, deployment, and outside users of a
   published package. When the reason for odd code is unclear, check the Git history; it may fix a
   real problem.
3. Delete rather than rewrite. Where code is needed but too complicated, replace it with the simplest
   version that does the same. Fewer lines are not the goal if the result is harder to read.
4. Follow each removal through to everything that only existed for it.
5. Run the checks again and use the parts you simplified. Commit each kind of cleanup separately, and
   do not push.

Keep every feature that works, stored data, and tests that would catch a real mistake. If a whole
feature looks useless, or you cannot tell whether something is needed, leave it and ask about it in
the report.

## Report

Say briefly what you removed and why, how much smaller the project is in lines, files, and
dependencies, what you checked, and what you left for the user to decide.
