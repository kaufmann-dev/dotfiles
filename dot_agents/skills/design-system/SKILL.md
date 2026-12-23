---
name: design-system
description: Give an app the user's personal design system, a flat monochrome look with one accent color, in whatever framework or library it uses. Use when the user explicitly asks for it, or when changing the interface of a project that already uses it, which its copied theme.css or its AGENTS.md shows. Never apply it to other projects.
---

# Design System

The user's own look, shared by many of their apps. The files in `assets/` hold its values. This
document says how to use them and how to bring them into an app.

It covers appearance only. Follow `ui-design-principles` as well, for accessibility, responsive
behavior, and states.

## When it applies

- The user asked for it, or the project already uses it. Otherwise stop: the app has a look of its own
  or none that the user chose.
- A project uses it if one of its stylesheets starts with the comment "Shared theme from the
  design-system skill", or if its `AGENTS.md` says so. The comment alone is enough.
- If the app has a look of its own and the user asked for this skill anyway, the design system replaces
  that look. Keep the logo, and use the brand's main color as the accent.

## Apply it to an app

1. **Find out how the app is styled:** its framework, component library, stylesheets, fonts, icons,
   and how it switches between light and dark.
2. **Copy the theme.** Put `assets/theme.css` next to the app's main stylesheet, unchanged. With
   Tailwind CSS 4, also copy `assets/theme.tailwind.css`. If the app has them already, replace them
   with the current versions.
3. **Connect it** as described for the app's stack below.
4. **Set the accent** only if the app should not have the default teal. See [Accent](#accent).
5. **Load the fonts** from the app itself, not from a font service: Inter and JetBrains Mono, for
   example from `@fontsource-variable/inter` and `@fontsource-variable/jetbrains-mono`.
6. **Restyle what exists** according to the rules below. Keep the app's features, layout, wording,
   and components. Remove the old theme, its variables, and its hard-coded colors, so that only one
   look remains.
7. **Look at it** in a browser, in light and dark, at desktop and phone width. Check that hover,
   focus, and selection are visible on every surface.
8. **Update the project's instructions.** Remove rules and a `DESIGN.md` that describe the old look. If
   there is an `AGENTS.md`, add this. Do not create one only for this, since the comment in `theme.css`
   already marks the project:

   ```markdown
   - The interface uses the `design-system` skill. `<path>/theme.css` is a copy from it: never edit
     it here. The app's own accent is in `<path>`.
   ```

When the project already uses the skill, a normal interface change needs only the rules below. Update
the copied files only when the user asks for the current version of the theme.

### By stack

- **shadcn (any framework):** the variable names already match. Delete the theme's `:root` and `.dark`
  blocks, the `@theme inline` block, `@custom-variant dark`, and the base rules that
  `theme.tailwind.css` replaces. Keep variables that only this app uses. Keep the components and their
  sizes, and change one only where it breaks a rule below. Usually these need it: the link button and
  the checked checkbox, radio button, and switch use `primary` instead of `brand`, and the overlays of
  dialogs, sheets, and drawers have their own color and blur instead of `bg-overlay`.
- **Tailwind CSS 4 without shadcn:** use the generated utilities, such as `bg-card`,
  `text-muted-foreground`, and `border-border`, instead of palette colors like `bg-zinc-900`.
- **Tailwind CSS 3:** import `theme.css` and map the same names in the Tailwind config. The colors are
  complete CSS values, so use `var(--card)`, not `hsl(var(--card))`.
- **Another component library:** set its theme variables or theme object from these variables. Do not
  override its components one by one where its theme can do it.
- **Plain CSS, Astro, or scoped styles:** import `theme.css` first, use its variables everywhere, and
  style the base elements once in the app's stylesheet.

Tailwind CSS 4 needs this order, with the app's own styles after it:

```css
@import "tailwindcss";
@import "./theme.css";
@import "./theme.tailwind.css";
```

### Light and dark

The theme is light unless `<html>` has the class `dark` or `data-theme="dark"`. Use the way the app
already has. An app that follows the system setting sets the class before the first paint. An app
with only one theme sets it in the markup.

### Accent

Set an accent in the app's own stylesheet, after the theme. Always set both themes, because a value
in `:root` alone would also replace the dark one:

```css
:root {
  --brand: #7253ed;
  --brand-foreground: #ffffff;
}

.dark,
[data-theme="dark"] {
  --brand: #a48bff;
  --brand-foreground: #0d0e11;
}
```

The focus ring, selection, and hovered links follow from it. `--brand` needs a contrast of 4.5:1 on
`--background` and `--card`, and with `--brand-foreground`. Do not change other values per app.

## Rules

### Color

- The interface is monochrome. `--brand` marks only links, focus, selection, and switched-on
  controls, such as a checked checkbox. It never decorates.
- Primary buttons use `--primary`, which is the text color, not the accent.
- `--success`, `--warning`, `--destructive`, and `--info` show a state, and `--chart-*` tell data
  series apart. Always add text or an icon.
- `--accent` and `--muted` are gray surfaces, as in shadcn. Do not mistake them for the accent color.
- Take every color from a variable. If the app needs another one, such as a category color, define it
  in the app's stylesheet for both themes.

### Surfaces

- Everything is flat: no shadows, gradients, glows, or glass effects. Separate areas with a 1px
  `--border` or with the next surface: `--background`, `--card`, `--popover`.
- Do not put a card inside a card. Prefer spacing and lines over boxes.
- Dialogs lie on `--overlay`.
- Round controls and surfaces with `--radius`, tags and checkboxes with two thirds of it, and dialogs
  with one and a half times. Keep list rows, table cells, and full-width bars square. No pills. Only
  avatars, status dots, radio buttons, and switches are round.

### Type and icons

- Inter for everything, JetBrains Mono only for code, commands, paths, and similar text.
- Body text is 14px in tools and dashboards and 16px for longer reading. Hints and tags are 12px,
  dialog titles 16px, and page titles 24px. Use weights 400, 500, and 600.
- Write labels and headings in sentence case. No uppercase labels, eyebrow headings, numbered
  section labels, or italic accent words.
- Use Lucide icons, 16px in controls and 18px in icon-only buttons, in the color of the text next to
  them. Do not draw icons by hand or use emoji as icons.

### Controls

- Buttons and fields are 40px high and 32px in dense areas. On touch screens they are at least 44px,
  and text in fields is at least 16px, because iOS zooms in otherwise.
- **Primary button:** `--primary` with `--primary-foreground`, weight 600, at most one per view.
  **Other buttons:** a 1px `--border`. **Icon buttons:** no border or background, `--muted-foreground`.
- **Destructive button:** `--destructive` as the text color. Fill it only in the final confirmation.
- **Fields:** `--background` with a 1px `--input` border and a label above. No number arrows.
- **Checkboxes, radio buttons, and switches:** when off, draw them with `--muted-foreground`, since
  `--input` is too faint to find them. When on, fill them with `--brand`.
- **Hover:** `--accent` for rows and quiet buttons. **Selected:** `--selected`, plus a check, a line,
  or weight.
- **Focus:** a 2px `--ring` outline. If a field sits inside a larger one, such as a search box with an
  icon, show it on the outer one only.
- **Tags and statuses:** a 12px label in the state's color on a 14% tint of it, or in `--foreground`
  on `--muted`.
- Without a component library, use native controls and style all they allow, including the opened
  list of a select (`appearance: base-select`, on devices with a mouse), scrollbars, and autofill.

### Restraint

- No transitions, parallax, or decorative animation. Changes are immediate. Only spinners and
  progress indicators move.
- Leave out decoration and filler: ornamental images, taglines, badges without information, and
  text that repeats what the screen already shows.
- Give the header the same width as the content below it. Apps that fill the window are the exception.

## Change the design system itself

When the user wants another value or rule for all apps, change it in this skill's source, not in an
app. Keep a contrast of at least 4.5:1 for text on every surface it is used on, in both themes. Then
name the projects that still have the old copy, if you know them, and update them only when asked.
