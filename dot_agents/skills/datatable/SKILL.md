---
name: datatable
description: Guide context-sensitive creation, extension, or review of data tables in any project. Use when the user explicitly asks to build, change, or review a tabular data view, including its columns, interactions, data handling, responsiveness, accessibility, or row actions.
---

# Data Table

Make the smallest change that satisfies the request, using the project's own table components, data
loading, and styling. Apply only the rules this table needs. If a choice would materially change the
data contract, interaction, security, or scope and the project does not answer it, ask first.

## Approach

- Use a semantic table or the project's components for simple data. Add a library, API, index, or
  shared abstraction only for a demonstrated need the project cannot already meet.
- Each operation runs entirely on the client or entirely on the server. Use the client when all
  relevant data can safely be there; use the server when data size, sensitivity, authorization, query
  cost, or freshness requires it. Never sort or filter a single server page as if it were everything.
- Cursor pagination, virtualization, bulk selection, column customization, sticky regions, and
  spreadsheet-style editing are separate product requirements, never defaults.

## Interface

- Use clear labels and consistent formatting, show missing values deliberately, and give rows a stable
  identity where state depends on it.
- Use native table elements and controls, with keyboard access, visible focus, and accessible names.
  Sortable headers are real controls that expose the current direction semantically.
- On every supported width, keep the information that identifies a row and its essential actions
  available. Wrap, truncate with access to the full value, hide columns, or scroll horizontally.
- Handle loading, empty, no-match, error, and saving states where they can occur.
- If rows can be selected, define whether that means the visible rows, the page, or all matches.
- Row actions work independently. Update optimistically only when a failure can be handled safely.

## Data

- Sort and filter before paginating on the server. Order by a unique tie-breaker as well, and reset
  pagination when the sort or filter changes. Otherwise keep table state as the existing workflow does.
- With cursor pagination, validate the cursor and make it match the complete database ordering.
- Validate and bound query inputs on the server, and allow only supported sort and filter values.
- Authorize returned rows and every row action on the server, regardless of the query state.
- Do not let slow or concurrent requests overwrite newer results or append the same page twice, and
  prevent duplicate writes on retries.

## Scope

Do not redesign a working table for style, refactor unrelated code, or change backend contracts,
authorization, or persistence unless the request requires it.

In a review, report only concrete problems relevant to the request, separate defects from
preferences, and recommend the smallest effective fix. After a change, run the project's smallest
reliable check for the behavior you touched.
