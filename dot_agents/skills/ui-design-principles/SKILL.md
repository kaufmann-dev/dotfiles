---
name: ui-design-principles
description: Apply context-sensitive UI design guardrails. Use when creating, modifying, or reviewing interfaces. Preserve existing themes; apply personal visual defaults only to greenfield websites and applications or when explicitly requested.
---

# UI Design Principles

Use these principles as guardrails, not as a mandate to redesign. Preserve the existing interaction model, visual language, and information density unless the task or a concrete usability defect requires a change. Do not invent states, flows, components, abstractions, or design-system work unrelated to the request.

Prefer native platform behavior and the smallest change that fully solves the problem.

## Scope and precedence

- Treat a project as established when it already has a visual language, theme, design tokens, shared components, or implemented UI. A new page, feature, or component inside such a project is not greenfield.
- In an established project, follow its present theme and patterns. Do not restyle, audit, or rewrite existing UI to match the personal visual defaults below unless the user explicitly asks to apply them. Even then, limit changes to the requested scope unless the user requests a broader redesign.
- Apply the personal visual defaults when creating a genuinely new website or application without an established visual system. Also apply them when the user explicitly requests them for an existing project.
- Follow explicit product, brand, and user requirements. Preserve accessibility, usability, and correct state communication when applying any visual preference.

## Personal visual defaults

Apply these defaults only within the scope defined above:

1. **Use light rounding** — give surfaces and controls a small, consistent corner radius of `0.375rem` (rounded-lg in a shadcn-style scale; scaled variants for larger or smaller elements). Do not use pill shapes for buttons or other rectangular surfaces, and keep elements that tile edge to edge, such as list rows, square.
2. **Keep surfaces flat** — do not use box shadows. Use a visible outline or another static, non-shadow cue for keyboard focus.
3. **Use soft monochrome bases** — in light mode, use `#ffffff`, not cream or off-white, for the main background with slightly cool near-black text (`oklch(0.21 0.006 265)`). In dark mode, use a soft near-black background (`oklch(0.165 0.006 265)`) with off-white text (`oklch(0.94 0.004 265)`) and slightly lighter raised surfaces such as popovers (`oklch(0.215 0.007 265)`), instead of pure `#000000` and `#ffffff`.
4. **Use color functionally** — introduce color only when it helps users distinguish hierarchy, categories, states, actions, or groups. Keep the interface monochrome otherwise, and never rely on color alone to convey meaning.
5. **Keep every element purposeful** — omit elements and copy that are purely decorative or add no useful information or action. Avoid eyebrow headings, italic accent words in headlines, numbered section labels such as "01/02/03", monospace labels for non-code text, nonessential disclaimers, meaningless taglines, and stacks of buzzwords. Retain disclosures and guidance required for safe, correct, accessible, or lawful use.
6. **Use motion only for functional feedback** — keep hover, focus, pressed, page, and view state changes immediate. Do not add transitions, parallax, auto-moving content, decorative animation, or other motion that does not communicate useful information. Allow restrained motion when it clearly communicates an active process, such as a loading spinner or progress indicator. Give animated status indicators an accessible name, respect reduced-motion preferences, and prefer a static indicator when motion adds no useful information.
7. **Constrain single-line text** — when text must fit within a bounded component, truncate it with an ellipsis instead of allowing it to overflow, resize the component, or break the surrounding layout. Ensure flex and grid children can shrink as needed. Preserve wrapping where displaying the complete text is the purpose.
8. **Align the navbar with the main content** — give the navbar the same max width as the main content column and center it, so their left and right edges line up. Do not stretch the navbar across the full page width.
9. **Use Inter and JetBrains Mono** — unless specified otherwise, use Inter as the primary font and JetBrains Mono for monospace text.

## Accessibility

1. **Preserve native keyboard semantics** — use native interactive elements whenever possible. Make every control keyboard-reachable with a visible focus indicator, and support the standard keys for that control: for example, Enter activates links, while Enter and Space activate buttons. Keep focus order aligned with DOM order unless the interface has a deliberate, accessible alternative.
2. **Do not gate functionality by input method** — provide a click, tap, or keyboard path for hover affordances and gestures that require precision or multiple pointers. Allow hover to enhance an interaction without duplicating purely decorative effects.
3. **Do not use color as the only meaningful signal** — pair status and meaning with text, an icon, shape, pattern, or accessible name.
4. **Meet applicable contrast requirements** — target WCAG AA: 4.5:1 for normal text and 3:1 for large text. Provide 3:1 non-text contrast for visual information needed to identify controls, states, or meaningful icons; do not apply this requirement to decorative elements or redundant boundaries.
5. **Size targets for the interaction context** — favor targets around 44px for touch-primary interfaces. Dense pointer-primary interfaces may use smaller visible controls when targets remain at least 24px, have adequate spacing, and are comfortably operable. Separate destructive actions from likely confirmation actions.

## Responsive behavior

6. **Support the product's relevant viewport range** — use mobile-first construction when it fits the product, but preserve desktop-primary density and workflows for dashboards, editors, admin tools, and similar interfaces. Make those interfaces degrade gracefully on smaller screens without restructuring them solely to satisfy a mobile-first pattern.
7. **Choose an explicit overflow behavior when content can exceed its bounds** — wrap, truncate, scroll, paginate, or use an overflow menu according to the content and workflow. Do not add pagination or virtualization without evidence that the expected data scale requires it.
8. **Size full-height layouts to the visible viewport** — use `dvh` or `svh`, not `vh`, for app shells and other elements that must fit the screen, at every breakpoint. Mobile and tablet browsers resolve `100vh` to the height with their toolbars hidden, which pushes the bottom of the layout under the browser chrome; tablets get desktop breakpoints, so a fix scoped to a narrow-width media query misses them.

## States & data

9. **Implement states that can actually occur** — cover the reachable default, interaction, disabled, loading, error, and success states relevant to the component's lifecycle. Do not invent state or supporting logic merely to complete a checklist. Make asynchronous feedback timely and errors specific, human-readable, and recoverable.
10. **Handle realistic cardinality** — verify zero, one, typical, and plausible high-volume content according to product constraints. Do not treat all collections as unbounded.
11. **Use an empty state when absence could be confusing** — explain empty data-backed views and offer a next step when one exists. Allow a region to remain visually quiet when its emptiness is already clear or intentional.

## Hierarchy & consistency

12. **Reflect the workflow's actual hierarchy** — emphasize a primary action only when the screen genuinely has one. Keep peer actions visually equal when the workflow does not establish a single dominant choice.
13. **Reuse established patterns before creating new ones** — use shared components and tokens for repeated or system-level decisions. Allow justified component-local values; do not expand or refactor the design system unless the task benefits from it.
14. **Apply progressive disclosure selectively** — move genuinely infrequent or cognitively expensive options behind a secondary layer only when that improves the common workflow. Keep important and frequent functionality visible and preserve discoverability.

When reviewing, report only relevant failures. For each one, identify the element, provide concrete evidence of the problem, and recommend the smallest effective fix. Distinguish objective accessibility defects from contextual design preferences. In an established project, do not report departures from the personal visual defaults as failures unless the user asks for an evaluation against those defaults.
