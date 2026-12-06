# Waznoun — brand kit (direction 01, "The Plumb")

وَزْنون · Waznoun — sales analytics for companies, Arabic-first, offline on Windows.

Everything here is free and openly licensed. No paid fonts, no stock images, no invented figures.

## What's in the box

```
logos/        mark, lockups, tiles, favicon (SVG + PNG, 16 → 1024)
tokens/       tokens.css + tokens.json (colour, type, spacing, radii, shadows)
fonts/        Alexandria, IBM Plex Sans Arabic, IBM Plex Sans, IBM Plex Mono + OFL licences
ui/kit.html   the interface system: buttons, inputs, cards, tables, charts, states, dark mode
report/       A4 report header + footer, print CSS, sample PDF
landing/      the redesigned landing page (RTL, Arabic first + English section)
social/       repo preview 1280×640, LinkedIn 1200×1200 and 1200×627, post drafts
```

## The name

وَزْنون · Waznoun — from the root وزن (weight). The promise is in the name: no number reaches a
report before it is weighed and reconciled. Arabic lockup uses the diacritic form وَزْنون; in running
Arabic text the plain وَزنون is fine.

## The idea

A plumb line with its weight. The line is precision; the diamond is the weight that holds the
judgement. It is not a drawing of a scale: it is the thing a scale is for. It reads at 16 px,
works in one colour, and turns into a watermark on a report cover.

## Using it

1. Copy `fonts/` and `tokens/tokens.css` into the app, and link the stylesheet.
2. Use the tokens (`var(--wz-brand)`, `var(--wz-ink)`, …) instead of hex codes.
3. Icon: `logos/waznoun-icon-optical.svg` for 16–24 px, `logos/waznoun-icon.svg` above that.
   The tile versions (`waznoun-tile-*.png`) are the Windows/Store app icon.
4. Reports: take the header and footer from `report/sample-report.html` (11 mm / 16 mm margins).
5. Landing page: `landing/index.html` (Arabic, RTL) and `landing/index-en.html` (English) are standalone; point the links at the live URLs.
6. English mirror: `brand-sheet-en.png`, `landing/desktop-en.png`, `landing/mobile-en.png` and the `social/*-en-*` images are the same assets with English copy and an LTR layout.

## Rules that keep it looking right

- Brass (`#C9A24B`) never carries small text: 2.1:1 on paper. For text use `#6B5320` (6.5:1).
- One accent per screen. If everything is highlighted, nothing is.
- Numbers are always Latin digits, tabular, left-to-right inside the Arabic layout.
- Never stretch, rotate, recolour or add a gradient to the mark. Clear space = the width of the diamond on all sides.

## Before publishing

- Links in both landing pages point at `github.com/AshrafSharif953/Waznoun` (repo renamed 6 Dec 2026).
- The online trial link points at `https://waznoun-app.onrender.com/`, which returned "Not Found" on 6 Dec 2026;
  check the Render service before publishing.
- The landing page must replace `docs/index.html` only after the app repo's own rename lands.
