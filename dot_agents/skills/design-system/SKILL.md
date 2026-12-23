---
name: design-system
description: Give an app the user's personal design system, a flat, soft look of filled, rounded shapes in gray with one accent color, in whatever framework or library it uses. Use when the user explicitly asks for it, or when changing the interface of a project that already uses it, which its copied theme.css shows. Never apply it to other projects.
---

# Design System

The user's own look, shared by many of their apps. The files in `assets/` hold its values. This
document says how to use them and how to bring them into an app.

If the app has a look of its own, replace it, but keep the logo and use the brand's main color as the
accent.

## Apply it to an app

1. **Find out how the app is styled:** its framework, component library, stylesheets, fonts, icons,
   and how it switches between light and dark.
2. **Copy the theme.** Put `assets/theme.css` next to the app's main stylesheet, unchanged. With
   Tailwind CSS 4, also copy `assets/theme.tailwind.css`. If the app has them already, replace them
   with the current versions.
3. **Connect it** as described for the app's stack below.
4. **Set the accent** only if the app should not have the default blue. See [Accent](#accent).
5. **Load the fonts** from the app itself, not from a font service: Inter and JetBrains Mono, for
   example from `@fontsource-variable/inter` and `@fontsource-variable/jetbrains-mono`.
6. **Rebuild every screen** according to the rules below. Keep the app's features and wording, but not
   its layout: new colors on old cards, sizes, and spacing do not give this look. Start with
   [Layout](#layout). Remove the old theme, its variables, and its hard-coded colors, so that only one
   look remains.
7. **Look at every screen** in a browser, in light and dark, at desktop and phone width. Check that
   edges line up from section to section, and that hover, focus, and selection are visible on every
   surface.
8. **Update the project's instructions.** Remove what describes the old look. If there is an
   `AGENTS.md`, add:

   ```markdown
   - The interface uses the `design-system` skill. `<path>/theme.css` is a copy from it: never edit
     it here. The app's own accent is in `<path>`.
   ```

When the project already uses the skill, a normal interface change needs only the rules below. Update
the copied files only when the user asks for the current version of the theme.

### By stack

- **shadcn (any framework):** the variable names already match. Delete the theme's `:root` and `.dark`
  blocks, the `@theme inline` block, `@custom-variant dark`, and the base rules that
  `theme.tailwind.css` replaces. Keep variables that only this app uses. Then change the components
  themselves, not each place that uses them, wherever they differ from the rules below. Usually these
  do:
  - Buttons and toggles are lower than 40px and not fully round. The `outline` button goes away: use
    `secondary`, and add a `soft` one with `bg-primary-soft text-primary-soft-foreground`.
  - Inputs and selects are outlined instead of filled with `bg-input`.
  - Cards, dialogs, sheets, and drawers have a border, and the last three use `popover` instead of
    `card`. Overlays have their own color and blur instead of `bg-overlay backdrop-blur-overlay`.
  - Badges use faint tints instead of the tag colors, and tabs sit in a gray box.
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
  --primary: #7253ed;
  --primary-foreground: #ffffff;
}

.dark,
[data-theme="dark"] {
  --primary: #a48bff;
  --primary-foreground: #0d0e11;
}
```

The soft buttons, the focus ring, selection, and hovered links follow from it. `--primary` needs a
contrast of 4.5:1 on `--background` and `--card`, and with `--primary-foreground`. Do not change other
values per app.

## Rules

### Layout

- **Fill, do not outline.** Things are set apart by space and by filled shapes. Lines are left for
  tables, the edge of menus and other floating layers, a short divider between groups of icon buttons,
  and the edge of a middle part that scrolls.
- **Never frame a group.** Items stand directly on the page below their heading, without a shared
  border or background around them. There are two ways to set them apart:
  - **Cards**, if every item is a thing of its own, as on a dashboard: each is filled with `--card`,
    without a border, and has 12px of space to the next, or 8px in a single column. Every section uses
    the same columns, so that the edges line up.
  - **A plain list**, if the items are read one after the other, as in a sidebar or a list of projects
    on a homepage: no backgrounds or lines, only space. In a navigation, the hovered or open entry is a
    filled shape.

  Only tables and lists that scroll by themselves, such as the files in a dialog, have a surface of
  their own.
- **A row** has the name on the left in weight 500, details below it or beside it in 12px
  `--muted-foreground`, and status, numbers, and actions on the right. Give rows an icon only if it
  tells them apart, and without a tile or circle behind it.
- **Cards with a logo**, such as links to websites or apps: the 20px logo stands in the middle of a
  filled shape at the left end of the card, 44px wide, as high as the card, without a gap, and with
  `--radius-card` on all four corners. The card does not get higher for it: 44px with one line. All
  ends are equally bright, and only their hue comes from the logo:
  - Fill the end with the gray `oklch(var(--logo-lightness) 0.004 265)`.
  - Copy `assets/logo-colors.js` into the app, unchanged. When the logo has loaded, set the result of
    `logoColors(image)` as the `background-image` of the end. Logos without a color stay gray. The
    logo has to come from the app's own origin.
  - When the card is hovered, set `--logo-lightness` on the end to `var(--logo-lightness-hover)`, so
    that the end changes with the card.
- **Headers and toolbars** lie on the page without a surface or line of their own. A header that stays
  in place while scrolling is filled with `--background`.
- **A form** is one `--card` panel, at most 640px wide, with 24px of padding: the title, the fields,
  and the buttons on the right, with the primary one last. **Dialogs** are built the same way, and only
  their middle part scrolls. On phones they fill the screen.
- Do not put a card inside a card.
- **Spacing is the same everywhere:** 16px inside cards, 12px between a heading and its content, 8px
  between controls, and 40px between sections. All sections share their left and right edge.
- **On phones** the buttons above a list share one row over the full width, with short labels. A row
  keeps its name, one line of details, and its actions, and all rows have the same height: leave out
  text that would be cut off after a few words. Neighboring round toggles keep a gap between their
  filled circles, even if their touch areas meet.
- **Sign-in and error pages** have no card: a 320px column in the middle of the page, aligned left,
  with the logo, the title, and one primary button over the full width.

### Color

- The interface is gray with one accent, `--primary`. It marks the main action and what you can
  follow or have switched on: the primary button, links, focus, checked controls, progress, and the
  icons of things that open, such as folders. Its soft version, `--primary-soft`, fills the actions
  beside the main one, the open tab, and selected things. The accent never decorates, but if a screen
  shows none of it, check whether its links and active controls are marked.
- Next to state colors, such as green and red icons on cards, the accent would look like another state.
  Links there are `--muted-foreground` and turn to `--foreground` when hovered, and pressed toggles stay
  gray.
- `--success`, `--warning`, `--destructive`, and `--info` show a state, and `--chart-*` tell data
  series apart. Every state has one hue for its text, icons, dots, and tags: green 160, amber 78, red
  25, and blue 260, all about equally strong. Other colors of the app keep away from these hues, so
  that a pink heart, for example, does not look like an error.
- `--accent` and `--muted` are gray surfaces, as in shadcn, not the accent color.
- Take every color from a variable. If the app needs another one, define it in the app's stylesheet
  for both themes. Tags of a category take any hue: `oklch(var(--tag-tone) 290)` with the text in
  `oklch(var(--tag-text-tone) 290)`. A card that is marked, such as a favorite, is `--card` with about
  6% of the color mixed in, not outlined in it.

### Surfaces and shapes

- Everything is flat: no shadows, gradients, or glows. The grays are steps, and what lies on a surface
  is at least one step further: `--background`, `--card`, `--muted`, `--accent`. Menus and other small
  floating layers are `--popover` with a 1px `--border`.
- Dialogs lie on `--overlay`, blurred with `--overlay-blur`. Nothing else is blurred.
- **Fully round:** buttons, icon buttons, toggles, tabs, the main search field, switches, and avatars.
  **`--radius`:** other fields, rows, and menu entries. **`--radius-card`:** cards and
  menus. **`--radius-dialog`:** dialogs and form panels. **`--radius-tag`:** tags, which are not pills,
  so that they do not look like buttons. Table cells and all that reaches from edge to edge are square.

### Type and icons

- Inter for everything, JetBrains Mono only for code, commands, paths, and similar text.
- Clear steps instead of many similar sizes: **14px** for names, labels, buttons, and values, **12px**
  for details, hints, and tags, **16px** in weight 600 for the heading of a section, and **18px to
  20px** in weight 600 for the title of a page, form, or dialog. The one figure a card is about, such as
  a time or a total, is 30px in weight 500, and the title of a sign-in or error page is 24px. Text for
  longer reading is 16px, with headings to match.
- Within one size, show importance with weight and `--muted-foreground`. Use weights 400, 500, and 600.
- Write labels and headings in sentence case. No uppercase labels, eyebrow headings, numbered section
  labels, or italic accent words.
- Numbers that change or stand in columns use `font-variant-numeric: tabular-nums`.
- Use Lucide icons, 16px in controls and 18px in icon-only buttons, in the color of the text next to
  them. Do not draw icons by hand or use emoji as icons.

### Controls

- Buttons and fields are 40px high, also in component libraries with smaller ones. Use 32px only
  inside rows, tables, and toolbars. On touch screens they are at least 44px, and text in fields is at
  least 16px, because iOS zooms in otherwise.
- **Primary button:** `--primary` with `--primary-foreground`, weight 600, at most one per view.
  **Actions beside it:** `--primary-soft` with `--primary-soft-foreground`. **Buttons that only lead
  somewhere or back**, such as Cancel, Settings, or Log out: `--secondary`. None has an outline.
- **Icon buttons and icon toggles:** no background until hovered, `--muted-foreground`, and a short
  line between groups that do different things.
- **Destructive button:** `--destructive-tag` with `--destructive-tag-foreground`. Fill it with
  `--destructive` only in the final confirmation. If every row has one, it is an icon in
  `--muted-foreground` until hovered.
- **Fields:** filled with `--input`, or `--accent` in menus and other `--popover` layers, without a
  border and with a label above. An invalid one has a 1px `--destructive` border. No number arrows.
- **Checkboxes, radio buttons, and switches:** when off, draw them with `--muted-foreground`, since
  a gray fill is too faint to find them. When on, fill them with `--primary`.
- **Toggles:** `--muted-foreground`, and when pressed `--foreground` on `--muted`.
- **Tabs:** a row of labels without a shared line or box. The open one is filled with `--primary-soft`.
- **Hover:** `--muted` for rows, cards that are links, and icon buttons, `--accent` for gray buttons,
  buttons on a hovered row, and entries of menus, `--primary-soft-strong` for soft buttons, and
  `--primary-strong` for the primary one.
- **Open entry of a navigation:** `--muted`, with its name in weight 600. **Selected items:**
  `--selected`, plus a check or weight.
- **Focus:** a 2px `--ring` outline, inside the edge on rows and with a gap of 2px on filled buttons. If
  a field sits inside a larger one, such as a search box with an icon, show it on the outer one only.
- **Tags and statuses:** a 12px label in weight 500 on its tag color, such as `--success-tag` with
  `--success-tag-foreground`, or in `--foreground` on `--muted` if it is neutral.
- **Tables:** 32px rows, 12px headings in weight 600, and `--border-soft` between the cells. Numbers
  are aligned right.
- **Empty lists and drop areas:** a dashed border on `--background`, with one sentence on what to do.
- Without a component library, use native controls and style all they allow, including the opened
  list of a select (`appearance: base-select`, on devices with a mouse) and autofill.

### Restraint

- No transitions, parallax, or decorative animation. Changes are immediate. Only spinners and
  progress indicators move.
- Leave out decoration and filler: ornamental images, taglines, badges without information, and
  text that repeats what the screen already shows.

## Change the design system itself

When the user wants another value or rule for all apps, change it in this skill's source, not in an
app. Keep a contrast of at least 4.5:1 for text on every surface it is used on, in both themes. Then
name the projects that still have the old copy, if you know them, and update them only when asked.
