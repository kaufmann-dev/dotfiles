---
name: favicon-theming
description: Make favicons and other standalone SVG icons self-theming, converting fill- or stroke-based SVGs into files that adapt to light and dark mode through embedded CSS. Use when the user asks to make a standalone SVG icon theme-aware or dark-mode aware.
---

# Favicon Theming

Convert a standard SVG icon into a **self-theming** SVG: one file that renders in
a dark color in light mode and a light color in dark mode, with no external
stylesheet or JavaScript. Theming is driven entirely by an embedded `<style>`
block with a `prefers-color-scheme: dark` media query.

This is for **standalone** SVGs — favicons, README images, files opened directly,
or icons embedded via `<img>`/`<object>` — where no host page CSS applies. For an
icon inlined in HTML and themed by the page, prefer `currentColor` (see
*Alternative* below) instead of this skill.

## Scope Guardrails

- Preserve the icon's geometry exactly. The output must render identically to the
  original in light mode — same shapes, same `viewBox`, same size.
- Never invent or drop shapes. Convert only color paint; leave everything else.

## Core Technique

Set the paint property on the **`<svg>` root** in embedded CSS and let every child
shape inherit it. Do not give individual shapes an `id` and style them one by one.
This works for any number of shapes; the only edit they need is the removal of
their hardcoded colors.

- **Fill icons** (solid glyphs): theme the `fill` property.
- **Stroke icons** (outline glyphs — Lucide, Feather, Tabler; usually have
  `fill="none"` and a `stroke` color): theme the `stroke` property.
- **Mixed icons** (both filled and stroked parts): theme both `fill` and
  `stroke`.

## Procedure

1. **Detect the icon type.** If shapes carry a `stroke` color and/or the `<svg>`
   has `fill="none"`, treat it as a stroke icon. Otherwise treat it as a fill
   icon. If it has both colored fills and colored strokes, theme both properties.

2. **Strip color paint only.** Remove color paint declarations from the `<svg>`
   and every shape (`path`, `circle`, `rect`, `line`, `polygon`, `polyline`,
   `ellipse`, `g`): `fill="#..."`, `fill="black"`, `stroke="#..."`, and any
   `fill`/`stroke` inside an inline `style="..."`. **Do not remove:**
   - `fill="none"` — it is structural for stroke icons, not a color.
   - geometry attributes — `d`, `cx`, `cy`, `r`, `x`, `y`, `width`, `height`,
     `points`, etc.
   - stroke-shape attributes — `stroke-width`, `stroke-linecap`,
     `stroke-linejoin`, `stroke-dasharray`.
   - `xmlns`, `viewBox`, and the root `width`/`height`.

3. **Insert one `<style>` block** as the first child of `<svg>`.

4. **Set light then dark.** Set the default (light) color on the `svg` selector,
   then override it inside `@media (prefers-color-scheme: dark)`.

5. **Colors.** Default to light `#000000` and dark `#ffffff`. These are defaults —
   if the user names specific light/dark colors, use those instead.

## Templates

Fill icon:

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
  <style>
    svg { fill: #000000; }
    @media (prefers-color-scheme: dark) { svg { fill: #ffffff; } }
  </style>
  <path d="..." />
</svg>
```

Stroke icon (note the preserved `fill="none"` and stroke-shape attributes):

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
     stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <style>
    svg { stroke: #000000; }
    @media (prefers-color-scheme: dark) { svg { stroke: #ffffff; } }
  </style>
  <path d="..." />
  <circle cx="12" cy="12" r="3" />
</svg>
```

Mixed icon — theme both properties:

```xml
<style>
  svg { fill: #000000; stroke: #000000; }
  @media (prefers-color-scheme: dark) { svg { fill: #ffffff; stroke: #ffffff; } }
</style>
```

## Alternative: currentColor

When the icon is inlined in HTML and should follow the page's text color, skip the
embedded media query. Set the paint to `currentColor` (`fill="currentColor"` or
`stroke="currentColor"`) and let the surrounding CSS `color` drive it.

## Validation Checklist

Before finishing, confirm:

- Output is well-formed SVG (`xmlns="http://www.w3.org/2000/svg"`, balanced tags).
- Light-mode rendering is identical to the original — no shapes added or lost,
  geometry unchanged.
- Every previously colored element now inherits color from the root (no leftover
  hardcoded `fill`/`stroke` colors override the cascade).
- `fill="none"` and stroke-shape attributes are intact on stroke icons.
- The icon recolors when the color scheme switches (verify by opening the file
  and toggling the OS/browser dark mode).
