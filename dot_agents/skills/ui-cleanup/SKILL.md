---
name: ui-cleanup
description: Clean up duplicated and inconsistent frontend UI without redesigning or changing behavior. Use only when the user explicitly invokes this skill.
---

# UI Cleanup

Clean up a frontend that was built quickly or iteratively. Consolidate duplicated presentation patterns, finish use of the existing component system, and make screens feel coherent without changing product behavior or inventing a new design direction.

## Scope Guardrails

- Use this skill only after explicit user invocation. If this skill was loaded without that, stop applying it and follow the ordinary task instructions.
- Treat the task as cleanup, not a redesign or rewrite.
- Preserve user-visible functionality, routes, data flow, labels, copy, accessibility semantics, public APIs, and event behavior unless a small structural change is required to centralize equivalent UI.
- Use the codebase's existing design language. Do not replace the design system, create a new theme, or invent new token scales. Add a dependency only after the user approves it.
- Keep changes surgical. Delete redundant code only after all relevant usages are migrated.

## Audit First

Do not edit until you can name the specific patterns that are repeated or inconsistent, and the component, token, or style that should be the source of truth for each. Cover shared components, layouts, navigation, forms, data displays, and empty, loading, and error states, including patterns that exist both as components and as raw markup.

## Consolidation Rules

- Prefer an existing component, helper, utility class, token, or theme value as the source of truth.
- If no source of truth exists, extract the smallest reusable component or utility that covers the repeated semantic pattern.
- Consolidate patterns that have the same role and behavior. Do not extract markup that only happens to look alike when that adds complexity without improving consistency.
- Replace raw markup, inline styles, duplicated class strings, and local constants with the shared source of truth everywhere the same UI pattern appears.
- Support variants that have a purpose with explicit props, class composition, or documented token choices. Do not turn accidental differences into variants.
- Keep ownership local when repetition is confined to one feature area. Promote to shared components only for cross-feature or app-wide patterns.
- Remove unused components, styles, helpers, imports, and tests after migration.

## Visual Consistency Rules

- Normalize spacing, padding, typography, color, border, radius, shadow, focus, hover, active, selected, and disabled states by reusing established project tokens, classes, or variants.
- If existing patterns conflict, choose the documented pattern first, then the most-used shared component or token, then the simplest local pattern that already appears consistently.
- Structure headers, footers, sidebars, navigation, forms, cards, lists, data displays, and empty, loading, and error states the same way wherever they serve the same purpose.
- Preserve intentional hierarchy and context-specific emphasis. Do not flatten all screens into identical layouts just for uniformity.
- Treat responsiveness as part of visual coherence. After consolidation, check that changed layouts do not overlap, clip, or shift unexpectedly at relevant breakpoints.

## Execution Order

Settle the source of truth for shared primitives and tokens before migrating usages. Then work from the widest reach to the narrowest: primitives, layout and navigation, recurring page patterns. Clean up rare local inconsistencies last, and only when they belong to the same system. Delete redundant code and update the tests, stories, or snapshots that describe it once every usage is migrated.

For large codebases, work in small batches and verify after each meaningful batch instead of waiting until the end.

## Verification

- Run the relevant formatter, linter, typecheck, unit tests, component tests, or build command available in the repo.
- For rendered UI changes in a runnable app, inspect affected screens with browser automation at desktop and mobile widths when visual verification is genuinely needed (reusing an existing dev server if one is already running). Capture screenshots when useful for comparison.
- Review the diff for behavior changes, new dependencies, broad rewrites, unused code, and accidental design decisions.
- In the final response, report the main audit themes, the consolidation work completed, verification performed, and any known residual risk.

## Stop And Ask Before

- Changing product direction, information architecture, content strategy, or brand identity.
- Adding, removing, or reinterpreting user-facing functionality.
- Replacing the styling system, component library, or theme architecture.
- Adding dependencies or large generated assets.
- Applying a broad restyle without an established source of truth in the codebase.
- Deleting a component or style module whose ownership or active usage is unclear.
