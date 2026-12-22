---
name: favicon-theming
description: Make favicons and other standalone SVG icons self-theming, converting fill- or stroke-based SVGs into files that adapt to light and dark mode through embedded CSS. Use when the user asks to make a standalone SVG icon theme-aware or dark-mode aware.
---

# Favicon Theming

Convert an SVG icon into a **self-theming** SVG: one file that looks like the original in light mode
and switches to a light color in dark mode, without an external stylesheet or JavaScript.

This is for **standalone** SVGs, where no CSS from a page applies: favicons, README images, files
opened directly, and icons embedded with `<img>` or `<object>`. For an icon inlined in HTML, do steps
1 and 2 only and let the page's CSS `color` drive it.

## Technique

Set `color` on the `<svg>` root in an embedded `<style>` block, override it in a
`prefers-color-scheme: dark` media query, and replace every color in the icon with `currentColor`.
This works the same for filled, outlined, and mixed icons.

Do not set `fill` or `stroke` on the root in CSS. CSS overrides the root's `fill="none"` attribute, so
outlined shapes would fill in and filled shapes would gain an outline.

## Procedure

1. Replace each `fill` and `stroke` color with `currentColor`, in attributes, inline `style`, and
   existing `<style>` rules. Leave `none`, `url(...)`, and everything that is not a color as it is:
   geometry, `viewBox`, `width`, `height`, and attributes such as `stroke-width`.
2. A shape without any `fill`, on itself or a parent, is drawn black by default. If the icon has such
   shapes, add `fill="currentColor"` to the root. Never do this when the root has `fill="none"`.
3. Insert the `<style>` block as the first child of `<svg>`.
4. Use the icon's original color in light mode and `#ffffff` in dark mode, unless the user names other
   colors. If the original is too light to see on a light background, use `#000000` in light mode and
   the original in dark mode.

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">
  <style>
    svg { color: #1d4ed8; }
    @media (prefers-color-scheme: dark) { svg { color: #ffffff; } }
  </style>
  <circle cx="8" cy="12" r="6" stroke="currentColor" stroke-width="1" />
  <rect x="15" y="8" width="7" height="7" fill="currentColor" />
</svg>
```

**Icons with several colors:** `currentColor` would merge them into one. Give each color its own class
in the `<style>` block instead, with the original values in light mode. In dark mode, change only the
colors that would be hard to see, and keep neighboring shapes distinguishable.

## Check

- The SVG is well-formed and has `xmlns="http://www.w3.org/2000/svg"`.
- In light mode it looks identical to the original, unless the light color was changed on purpose.
- In dark mode every part is visible, and no shape was added, lost, filled in, or outlined.

Compare both modes by rendering the file when a browser is available.
