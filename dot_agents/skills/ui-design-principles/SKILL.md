---
name: ui-design-principles
description: Apply context-sensitive UI design guardrails. Use when creating, modifying, or reviewing interfaces. Preserve existing themes; apply personal visual defaults only to greenfield websites and applications or when explicitly requested.
---

# UI Design Principles

These are guardrails, not a mandate to redesign. Make the smallest change that fully solves the problem, and prefer native platform behavior. Keep the existing interaction model, visual language, and information density unless the task or a concrete usability defect requires a change. Do not invent states, flows, components, abstractions, or design-system work the request does not need.

## Scope and precedence

- A project is **established** when it already has a visual language, theme, design tokens, shared components, or implemented UI. A new page, feature, or component inside it is not greenfield.
- In an established project, follow the existing theme and patterns. Do not restyle, audit, or rewrite existing UI to match the personal visual defaults below unless the user explicitly asks for them. Even then, stay within the requested scope unless the user asks for a broader redesign.
- Apply the personal visual defaults to a genuinely new website or application without an established visual system, and to an existing project when the user explicitly asks for them.
- Explicit product, brand, and user requirements come first. No visual preference may reduce accessibility, usability, or correct communication of state.

## Personal visual defaults

Apply these only within the scope above:

- **Light rounding:** give surfaces and controls a small, consistent base corner radius of `0.375rem`, scaled for larger or smaller elements. Do not use pill shapes for buttons or other rectangular surfaces. Keep elements that tile edge to edge, such as list rows, square.
- **Flat surfaces:** do not use box shadows; separate surfaces and overlays with borders or subtle surface contrast instead. Show keyboard focus with a visible outline or another static cue that is not a shadow.
- **Soft monochrome base:**
  - Light mode: `#ffffff` for the main background, not cream or off-white, with slightly cool near-black text (`oklch(0.21 0.006 265)`).
  - Dark mode: a soft near-black background (`oklch(0.165 0.006 265)`) instead of pure `#000000`, off-white text (`oklch(0.94 0.004 265)`) instead of pure `#ffffff`, and slightly lighter raised surfaces such as popovers (`oklch(0.215 0.007 265)`).
  - Borders and muted grays: derive them from the same cool neutral scale (hue `265`).
- **Functional color:** add color only when it helps users tell apart hierarchy, categories, states, actions, or groups. Otherwise stay monochrome.
- **Purposeful elements:** omit elements and copy that are purely decorative or add no useful information or action. Avoid eyebrow headings, italic accent words in headlines, numbered section labels such as "01/02/03", monospace labels for non-code text, nonessential disclaimers, meaningless taglines, and stacks of buzzwords. Keep disclosures and guidance required for safe, correct, accessible, or lawful use.
- **Functional motion only:** make hover, focus, pressed, page, and view changes immediate. Do not add transitions, parallax, auto-moving content, or decorative animation. Restrained motion is fine where it clearly shows an active process, such as a loading spinner or progress indicator; prefer a static indicator when motion adds nothing. Give animated indicators an accessible name and respect reduced-motion preferences.
- **Navbar aligned with content:** when the layout uses a centered content column, give the navbar the same max width and center it so that their left and right edges line up, instead of stretching it across the page. In full-width layouts such as dashboards, let it span the layout.
- **Fonts:** use Inter as the primary font and JetBrains Mono for monospace text, unless specified otherwise.

## Accessibility

- **Keyboard:** use native interactive elements whenever possible, and native elements or proven accessible primitives for dialogs, menus, and popovers. Every control is reachable by keyboard, has a visible focus indicator, and supports its standard keys: Enter activates links, Enter and Space activate buttons. Keep focus order aligned with DOM order unless the interface has a deliberate, accessible alternative.
- **Labels:** give form inputs visible labels that are programmatically associated with them, rather than relying on placeholders alone. A self-evident compact control, such as a search field with a search icon, may use just an accessible name.
- **Input methods:** offer a click, tap, or keyboard path for everything available on hover or through gestures that need precision or several pointers. Hover may enhance an interaction, and purely decorative hover effects need no equivalent.
- **Color:** never let color carry meaning alone. Pair it with text, an icon, shape, pattern, or accessible name.
- **Contrast:** target WCAG AA: 4.5:1 for normal text and 3:1 for large text. Visual information needed to identify controls, states, or meaningful icons needs 3:1; decorative elements and redundant boundaries do not.
- **Target size:** favor around 44px for touch-first interfaces. Dense pointer-first interfaces may use smaller visible controls when targets are at least 24px, adequately spaced, and comfortable to use. Keep destructive actions away from likely confirmation actions.

## Responsive behavior

- **Viewports:** support the range of screens the product is really used on. Build mobile-first when that fits. Dashboards, editors, admin tools, and similar interfaces keep their desktop density and workflows; make them degrade gracefully on small screens without restructuring them just to be mobile-first.
- **Overflow:** when content can exceed its bounds, choose deliberately whether to wrap, truncate, scroll, paginate, or use an overflow menu, based on the content and workflow. When text must fit a bounded component, truncate it with an ellipsis so it does not overflow, resize the component, or break the layout, and make sure flex and grid children can shrink; keep wrapping where showing the full text is the purpose, and keep the full text reachable when the hidden part matters. Add pagination or virtualization only when the expected amount of data requires it.
- **Full-height layouts:** use `dvh` or `svh`, not `vh`, for app shells and other elements that must fit the screen, at every breakpoint. Mobile and tablet browsers compute `100vh` with their toolbars hidden, which pushes the bottom of the layout under the browser chrome. Tablets get desktop breakpoints, so a fix limited to narrow widths misses them.

## States and data

- **States:** cover the default, interaction, disabled, loading, error, and success states that can actually occur, and do not invent others. Give timely feedback for asynchronous work, and make errors specific, readable, and recoverable.
- **Amount of data:** check zero, one, typical, and plausibly large amounts of content within the product's constraints. Not every collection is unbounded.
- **Empty states:** where missing content could confuse, explain it and offer a next step if there is one. A region may stay quiet when its emptiness is clear or intentional.

## Hierarchy and consistency

- **Hierarchy:** emphasize a primary action only when the screen really has one. Otherwise keep peer actions visually equal.
- **Reuse:** use existing shared components and tokens for repeated or system-level decisions. Justified local values are fine; expand or refactor the design system only when the task benefits from it.
- **Native controls:** keep native elements for their behavior, but do not leave the browser's default look visible in a styled interface. This applies to every project, for the controls you add or change, and it includes what opens: style dropdown lists, suggestions, checkboxes, radios, sliders, and date and file inputs with the project's tokens. For `select`, use `appearance: base-select` with `::picker(select)`; browsers without it fall back to their own list, which must still look tidy. Where the opened part cannot be styled, as with `datalist` or date pickers, use the project's component or a proven accessible primitive instead. Use the project's dialog instead of `alert`, `confirm`, and `prompt`. Only pickers of the operating system, such as for files or colors, may keep their own look. Check the opened state too, not only the closed control.
- **Progressive disclosure:** move options behind a second layer only when they are rarely used or hard to take in, and doing so improves the common workflow. Keep important and frequent functions visible and everything discoverable.

## Reviewing

Report only relevant failures. For each, name the element, give concrete evidence, and recommend the smallest effective fix. Separate objective accessibility defects from design preferences that depend on context. In an established project, departures from the personal visual defaults are not failures unless the user asks for a review against them.
