---
name: "TuneScope Design System"
description: "An editorial, precision-crafted dark design system for TuneScope, an AI-powered music genre classification platform."
---

## Overview

TuneScope is a commercial-grade music intelligence platform built for clarity, acoustic precision, and understated sophistication. The visual language draws from modern studio hardware and editorial audio software: deep charcoal surfaces, crisp hairline borders, generous negative space, and restrained accents of electric violet and soft cyan.

The interface serves both casual listeners curious about a track's genre and technical users inspecting how four machine learning models (KNN, SVM, Decision Tree, Logistic Regression) compare on Librosa-extracted audio features.

### Do's and Don'ts

- **Do** use generous whitespace, typographic hierarchy, and clean hairline borders (`#30333D`) to separate sections.
- **Do** use `tabular-nums` for all file sizes, durations, feature counts, and model agreement scores.
- **Do** use electric violet (`primary`) sparingly for primary actions and key focal highlights, and soft cyan (`secondary`) for system readiness and model agreement indicators.
- **Don't** add neon glow effects, heavy drop shadows, excessive glassmorphism (`backdrop-blur`), or decorative purple-to-cyan gradients.
- **Don't** use emojis anywhere in the UI; use crisp `Material Symbols Outlined` icons or custom minimal SVG waveforms.
- **Don't** invent model accuracy statistics, user counts, or calibrated probability confidence scores.

## Colors

The palette anchors on a deep charcoal ground (`#101114`) with stepped neutral surfaces (`#181A20` and `#20232B`) that create quiet depth without heavy shadows. Electric violet (`#9B8CFF`) marks primary interactions, while soft cyan (`#6EDBD2`) signals system readiness and model consensus.

```yaml
colors:
  primary: "#9B8CFF"
  on-primary: "#101114"
  primary-container: "#2E158C"
  on-primary-container: "#E5DEFF"
  secondary: "#6EDBD2"
  on-secondary: "#101114"
  secondary-container: "#003734"
  on-secondary-container: "#88F5EB"
  surface: "#101114"
  on-surface: "#F5F5F7"
  surface-container-low: "#181A20"
  surface-container: "#20232B"
  surface-container-high: "#282C36"
  on-surface-variant: "#A1A4B0"
  outline: "#30333D"
  outline-variant: "#242730"
  success: "#6EDBD2"
  on-success: "#101114"
  warning: "#EBC23A"
  on-warning: "#101114"
  error: "#FF897D"
  on-error: "#101114"
```

## Typography

TuneScope pairs **Manrope** for editorial display and section headings with **Inter** for clean, legible interface copy and **Spline Sans Mono** for technical metadata, file specs, and model metrics.

```yaml
typography:
  display-lg:
    fontFamily: "Manrope"
    fontSize: 56px
    fontWeight: 700
    lineHeight: 62px
    letterSpacing: -1.5px
  display-lg-mobile:
    fontFamily: "Manrope"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 38px
    letterSpacing: -0.75px
  display-md:
    fontFamily: "Manrope"
    fontSize: 44px
    fontWeight: 700
    lineHeight: 50px
    letterSpacing: -1.0px
  display-md-mobile:
    fontFamily: "Manrope"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Manrope"
    fontSize: 32px
    fontWeight: 600
    lineHeight: 38px
    letterSpacing: -0.5px
  headline-md:
    fontFamily: "Manrope"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-sm:
    fontFamily: "Manrope"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.15px
  body-lg:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 400
    lineHeight: 28px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0.15px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.25px
  mono-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "Spline Sans Mono"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0.2px
```

## Layout & Spacing

The application uses a centered **Fixed-Max-Width Grid** (`max-w-6xl`, 1152px) on desktop with generous horizontal padding (`24px` on mobile, `48px` on desktop) and a 12-column CSS Grid for structured sections. A strict 4px/8px spacing scale governs internal component rhythm and vertical section breathing room.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 64px
  page-margin: 24px
```

## Elevation & Depth

TuneScope relies on **tonal surface layering** and **crisp 1px hairline borders** (`outline`) rather than heavy drop shadows or frosted glass. Interactive cards sit on `surface-container` (`#20232B`) over `surface-container-low` (`#181A20`) or `surface` (`#101114`), with subtle border brightening on hover.

## Shapes

Corners are refined and architectural: small interactive chips and inputs use `8px`, primary cards and upload zones use `12px`, and pill badges or status indicators use `full`.

```yaml
rounded:
  sm: 6px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 20px
  full: 9999px
```

## Motion & Micro-interaction

Interactions are crisp, immediate, and understated. Hover and focus transitions resolve in `150ms`, while collapsible panels and analysis state transitions decelerate smoothly over `250ms`.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 250ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

TuneScope speaks with **clarity, precision, and restraint**. Copy is direct, technical without being intimidating, and honest about machine learning limitations.

- **Capitalisation:** Sentence case for headings, body copy, and descriptions; concise verb phrases for primary actions (`Analyze a Track`, `Browse Files`, `Analyze Track`, `Analyze Another Track`).
- **Terminology:** Always refer to the four models by their standard names (`KNN`, `SVM`, `Decision Tree`, `Logistic Regression`), and refer to the score strictly as `Model Agreement`, never `confidence` or `probability`.
- **Transparency:** Clearly state that Model Agreement represents the proportion of model votes supporting the final genre, not a probability that the prediction is correct.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Accordion** → `@components/accordion.html` — `accordion-single`, `accordion-group`
- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
