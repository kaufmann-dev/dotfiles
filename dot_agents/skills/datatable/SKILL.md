---
name: datatable
description: Guide context-sensitive creation, extension, or review of data tables in any project. Use when the user explicitly asks to build, change, or review a tabular data view, including its columns, interactions, data handling, responsiveness, accessibility, or row actions.
---

# Data Table

Make the smallest change that satisfies the request and fits the project. This is not a checklist:
apply a rule only when the requested table actually needs it.

## Look first

Read only enough of the project to know:

- what the user wants to do with the table, and how much data to expect
- the existing table components, data loading, styling, and tests
- what already works and must stay the same

Follow the project's conventions where they are sound. If a choice could materially change the data
contract, interaction, security, or scope, and you cannot find the answer, ask before implementing it.

## Choose the simplest approach that works

- Use a semantic table or the project's existing components for simple tabular data.
- Sort, filter, paginate, select, or manage columns on the client only when the requested interaction
  needs it and the complete relevant data can safely be there.
- Do it on the server only when data size, sensitivity, authorization, query cost, or freshness
  requires it.
- Never sort or filter a single server-side page as though it were the complete result. Each
  operation belongs entirely on one side.
- Add a table library, shared abstraction, API, index, migration, or other dependency only when it
  meets a demonstrated need more simply or correctly than what the project already has.
- Cursor pagination, virtualization, bulk selection, column customization, sticky regions, and
  spreadsheet-style editing are separate product requirements, never defaults.

## Get the basics right

- **Content:** Show the requested columns and actions with clear labels and consistent formatting.
  Show missing values deliberately, and give rows a stable identity where state depends on it.
- **Accessibility:** Prefer native table elements, links, buttons, and form controls. Keep keyboard
  access, visible focus, and accessible names.
- **Sortable headers:** Make them real controls that expose the current sort direction semantically.
- **Small screens:** Keep the information that identifies a row and its essential actions available
  at every supported width. Wrap, truncate with access to the full value, hide selected columns, or
  scroll horizontally, depending on the content and existing layout.
- **States:** Handle loading, empty, no-match, error, and saving states only where they can occur.
- **Data operations:** Make sorting, filtering, search, and pagination deterministic and consistent
  with each other. Reset or keep their state as the existing workflow does.
- **Selection:** Define whether it covers the visible rows, the current page, or all matching results.
- **Row actions:** Each works independently. Update optimistically only when a failure can be handled
  safely.

## Where mistakes are costly

- Validate, normalize, and bound query inputs on the server, and allow only supported sort and filter
  values. Enforce authorization on the server for the returned rows and for row actions.
- Apply sorting and filtering before server pagination. Order deterministically with a unique
  tie-breaker, and reset pagination when the sort or filter changes.
- With cursor pagination, validate the cursor and make its values and predicate match the complete
  database ordering.
- Do not let stale or concurrent requests overwrite newer results or append the same page twice.
- Validate and authorize every mutation again, regardless of the table's query state. Prevent
  duplicate writes when retries or concurrent actions are plausible.

## Stay in scope

- Do not redesign a working table for style, or replace the project's own patterns without a concrete
  correctness or usability reason.
- Do not build for scale, states, controls, or extensions nobody needs yet.
- Do not change backend contracts, authorization, or persistence unless the request requires it.
- Do not refactor unrelated code, or write documentation the task does not need.

When reviewing a table, report only concrete problems relevant to the request. Separate correctness
and accessibility defects from optional preferences, and recommend the smallest effective fix.

## Verify

Use the project's smallest reliable check for what changed, and follow its verification rules. Cover
the semantics, keyboard use, data operations, screen widths, states, and row actions that apply. Do
not write tests for features the table does not have, and avoid broad end-to-end tests unless they
are explicitly requested or a high-risk change needs them.
