---
name: autofixer
description: Coordinate a bounded audit-fix-verify loop that automatically mutates code and gives every audit to a fresh-context subagent, asking first only for actions that cannot be undone from the repository. Use only when the user explicitly invokes this skill.
---

# Autofixer

Repeat audit, fix, and verify until two audits in a row find nothing, or a stop condition applies.

You are the coordinator. You decide the scope, judge every finding, keep the state, and decide when
to stop. Give every audit to a newly spawned subagent with fresh context, so that earlier conclusions
cannot influence it. Make a fix yourself when it takes a handful of edits in code you have already
traced, and give a larger one to a newly spawned fixer. Run audits and fixes one at a time, never
concurrently: the workspace must stay stable so that each change can be attributed.

Do not commit during the loop, even if other instructions call for automatic commits. This keeps
diffs attributable and the user's earlier changes intact. Commit only if the user explicitly asks.

## Set up

1. Read all applicable instructions and set the audit scope. If the user gave none, audit the whole
   repository for concrete defects, highest risk first.
2. Record the state of the working tree so that you can recognize and preserve the user's existing
   changes.
3. Find out which verification commands are available and which operations are prohibited or require
   approval.
4. If fresh subagents are unavailable, stop and report `Blocked`.
5. Keep a ledger in your own context only. Do not create a ledger file, audit document, script, or
   subagent definition.

The ledger holds:

- accepted, rejected, and unresolved findings, each identified by affected behavior, root cause, and
  location, not only by wording or line number
- repair attempts per root cause and completed repair rounds
- verification results
- the number of consecutive clean audits
- what the audits covered, and material limitations
- risky actions performed
- the workspace state needed to see what changed between audits

## Risky fixes

Before making or delegating a fix, check whether it is risky.

- **Ask first** when it would do something that cannot be undone from the repository: delete or
  overwrite data, use credentials, or change anything outside the repository, such as a database,
  service, or deployment. An action the user already approved in this task needs no second approval.
  While approval is pending, leave the finding unresolved and continue with findings that do not
  depend on it. When nothing else is left to do, stop, report `Blocked`, and ask for all pending
  approvals together.
- **Proceed without asking** for everything that stays in the repository, including dependency
  updates, major migrations of the code, and broad rewrites. Record it in the ledger as a risky action
  and include it in the report.

Proceeding without asking does not lift any other limit. Missing tools or permissions, verification,
fresh subagents, the user's scope, the stop conditions, and stricter budgets from the user or harness
all still apply. If a fix cannot be done safely for another reason, leave the finding unresolved and
continue only with safe findings that do not depend on it. The final outcome is then `Blocked`, never
`Converged`.

## The loop

### 1. Audit

Spawn a new auditor. Give it only:

- the repository and audit scope
- the applicable repository instructions
- the verification operations it may use
- the requirement to report concrete defects only

Do not tell it about earlier findings, rejections, attempted fixes, or your own conclusions.

Each finding must state the evidence and location, a realistic trigger, the concrete impact, why
existing handling is insufficient, the direction of a minimal fix, the confidence, and the
verification performed. The audit must also state what it covered and its limitations. Preferences,
speculative refactors, unsupported concerns, and low-confidence claims do not count as findings.

If an audit is malformed or materially incomplete, retry once with a new auditor. If the retry fails
the same way, stop and report `Blocked`.

### 2. Judge the findings

Trace every finding in the code yourself, then mark it `accepted`, `rejected`, or `needs evidence`.

- Accept a finding only if it has a realistic trigger, a concrete impact, and support from an
  authoritative contract, an established invariant, a test expectation, or incorrect behavior you
  observed directly.
- `needs evidence` means unresolved. Never treat it as accepted or as clean.
- Merge findings that are symptoms of the same root cause.
- Reuse an earlier rejection only when it is the same finding and neither the relevant code nor the
  authoritative contract has changed.

An audit is **clean** when no finding is accepted or `needs evidence`, required verification passes,
and no material unverified area remains that could reasonably invalidate the result. Count
consecutive clean audits. Reset the count to zero when a finding is accepted or `needs evidence`, or
when the repository changes between the audits.

### 3. Fix

Each repair round handles one batch, by default a single accepted root cause. You may combine up to
three when they are either:

- **independent:** separate causes, with changes and behavior that can be told apart and verified
  separately, or
- **closely coupled:** one focused change is the simplest correct fix, and separate fixes would
  duplicate work or cause unnecessary churn.

Do not combine findings when any of them is `needs evidence`, the expected changes are broad or
risky, the fixes may conflict over the same behavior, or you cannot say in one sentence why the batch
is safe.

Make a small fix yourself, within the limits listed here. For a larger batch, spawn one new fixer and
give it only:

- the accepted findings, with the required behavior for each
- the relevant scope and repository instructions
- what must be verified for each finding
- the requirement to preserve unrelated and existing changes, leave its changes uncommitted, and not
  fix unrelated check failures that already existed
- which actions still need approval, and the requirement to stop and report back instead of taking them

Do not pass on the auditor's proposed implementation. Every fix is the smallest correct one, with
focused tests where appropriate and updates to existing documentation only where directly affected.
For a batch of several findings, record which files and tests belong to which finding.

### 4. Verify

Review the diff. It may address only the batch and behavior the fix necessarily affects, and it must
preserve unrelated and existing changes. Then run focused checks for each finding and the relevant
broader checks.

The round counts as a failed attempt for every root cause that survives: there is no relevant diff,
verification fails, or the defect is still there. If a combined batch fails, split it in the next
round unless the failure shows that its findings are more tightly coupled than assumed.

After every repair attempt, go back to step 1 with a new auditor.

## Stop conditions

### Converged

Report `Converged` only when two consecutive audits were clean, the repository did not change between
them, and no accepted, `needs evidence`, or blocked finding remains. Rejected findings do not prevent
convergence. Say that this holds for the inspected scope; never claim that the repository is free of
defects.

### Checkpoint reached

After every five completed repair rounds, stop, report `Checkpoint reached`, summarize progress, and
ask permission for exactly five more. Never start another block of five without it.

### Blocked

Report `Blocked` when:

- the same root cause survives two repair attempts
- fixes oscillate, keep reintroducing an earlier accepted defect, or make no measurable progress
- two consecutive audits are malformed or materially incomplete
- only findings that wait for approval are left
- a fix cannot be done safely for another reason
- concurrent or unattributable workspace changes make it unsafe to tell the fixes from the user's
  changes
- unresolved findings or material verification gaps prevent convergence

## Report

Every final or checkpoint report includes:

- the outcome: `Converged`, `Checkpoint reached`, or `Blocked`
- accepted findings that were fixed
- rejected findings, each with a short reason
- unresolved or blocked findings, and the approvals they need
- verification performed and its results
- what the audits covered, and limitations
- completed repair rounds
- risky actions performed
- remaining changes in the working tree, separating the user's earlier changes where possible
