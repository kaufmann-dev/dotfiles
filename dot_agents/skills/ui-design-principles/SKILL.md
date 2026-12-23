---
name: ui-design-principles
description: Apply context-sensitive UI design guardrails to any app, whatever its look. Use when creating, modifying, or reviewing interfaces. Covers finding or choosing a visual direction, hierarchy, accessibility, responsive behavior, and states, and preserves the design a project already has.
---

# UI Design Principles

These are guardrails, not a mandate to redesign. Make the smallest change that fully solves the problem, and prefer native platform behavior. Keep the existing interaction model, visual language, and information density unless the task or a concrete usability defect requires a change. Do not invent states, flows, components, abstractions, or design-system work the request does not need.

They apply to every app and prescribe no particular look. Explicit product, brand, and user requirements come first, but no visual preference may reduce accessibility, usability, or correct communication of state.

## Find the look first

- **The project uses the `design-system` skill:** load that skill too and take the look from it. A stylesheet with the comment "Shared theme from the design-system skill" shows this, and so does a note in `AGENTS.md`. Search for the comment, because the note is often missing.
- **The project has its own look:** follow it. Most projects do not describe it anywhere, so a missing `DESIGN.md` does not mean that there is none. Read it from the code: theme and tokens, shared components, and a few finished screens, preferably running. Where a `DESIGN.md` exists, use it too, but trust the code where they differ. A new page, feature, or component inside the project is not a fresh start. Do not restyle, audit, or rewrite existing UI beyond the request.
- **A new app without a look:** choose one that fits its purpose and users, as described below. Use `design-system` only when the user asks for it. Untouched styling from a generator or component library is not a chosen look.

## Choose a look for a new app

- Decide from the product: what people do in it, how often, on which devices, and what should stand out. A tool used all day needs calm and density; a page that introduces something needs a clear message and room.
- Define a small set of values before building screens, and use nothing else: text and surface colors, one accent, state colors, a type scale, spacing steps, and a corner radius. Cover light and dark if the app has both.
- Pick one or two distinct ideas, such as a typeface, a color, or a layout, and keep the rest quiet. Avoid the generic look that comes from defaults: gradient headlines, a grid of identical cards with icons, glass effects, and decorative badges.
- Keep the choice in the code, as named tokens and shared components, so that later work follows it.

## Hierarchy and consistency

- **Hierarchy:** emphasize a primary action only when the screen really has one. Otherwise keep peer actions visually equal.
- **Purpose:** every element and sentence should inform, guide, or let someone act. Leave out filler, and keep the disclosures and guidance needed for safe, correct, accessible, or lawful use.
- **Color:** use it to show hierarchy, category, state, or action, with the same meaning everywhere.
- **Motion:** use it to explain a change or show an active process, never to delay someone. Respect reduced-motion preferences, and give animated indicators an accessible name.
- **Alignment:** line up elements that belong together, including the header with the content below it, unless the layout deliberately fills the window.
- **Reuse:** use existing shared components and tokens for repeated or system-level decisions. Justified local values are fine; expand or refactor the design system only when the task benefits from it.
- **Progressive disclosure:** move options behind a second layer only when they are rarely used or hard to take in, and doing so improves the common workflow. Keep important and frequent functions visible and everything discoverable.

## Accessibility

- **Keyboard:** use native interactive elements whenever possible. Every control is reachable by keyboard, has a visible focus indicator, and supports its standard keys: Enter activates links, Enter and Space activate buttons. Keep focus order aligned with DOM order unless the interface has a deliberate, accessible alternative.
- **Input methods:** offer a click, tap, or keyboard path for everything available on hover or through gestures that need precision or several pointers. Hover may enhance an interaction, and purely decorative hover effects need no equivalent.
- **Color:** never let color carry meaning alone. Pair it with text, an icon, shape, pattern, or accessible name.
- **Contrast:** target WCAG AA: 4.5:1 for normal text and 3:1 for large text. Visual information needed to identify controls, states, or meaningful icons needs 3:1; decorative elements and redundant boundaries do not.
- **Target size:** favor around 44px for touch-first interfaces. Dense pointer-first interfaces may use smaller visible controls when targets are at least 24px, adequately spaced, and comfortable to use. Keep destructive actions away from likely confirmation actions.

## Responsive behavior

- **Viewports:** support the range of screens the product is really used on. Build mobile-first when that fits. Dashboards, editors, admin tools, and similar interfaces keep their desktop density and workflows; make them degrade gracefully on small screens without restructuring them just to be mobile-first.
- **Overflow:** when content can exceed its bounds, choose deliberately whether to wrap, truncate, scroll, paginate, or use an overflow menu, based on the content and workflow. Add pagination or virtualization only when the expected amount of data requires it.
- **Single-line text:** when text must fit a bounded component, truncate it with an ellipsis so that it does not overflow, resize the component, or break the layout. Make sure flex and grid children can shrink. Keep wrapping where showing the complete text is the purpose.
- **Full-height layouts:** use `dvh` or `svh`, not `vh`, for app shells and other elements that must fit the screen, at every breakpoint. Mobile and tablet browsers compute `100vh` with their toolbars hidden, which pushes the bottom of the layout under the browser chrome. Tablets get desktop breakpoints, so a fix limited to narrow widths misses them.

## States and data

- **States:** cover the default, interaction, disabled, loading, error, and success states that can actually occur, and do not invent others. Give timely feedback for asynchronous work, and make errors specific, readable, and recoverable.
- **Amount of data:** check zero, one, typical, and plausibly large amounts of content within the product's constraints. Not every collection is unbounded.
- **Empty states:** where missing content could confuse, explain it and offer a next step if there is one. A region may stay quiet when its emptiness is clear or intentional.

## Reviewing

Report only relevant failures. For each, name the element, give concrete evidence, and recommend the smallest effective fix. Separate objective accessibility defects from design preferences that depend on context. Judge the look against the project's own design, never against the user's `design-system` unless the project uses it.
