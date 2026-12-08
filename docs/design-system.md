# Cineverity Design System — Astryx Luxury Redesign

Foundation: **Meta Astryx** (`@astryxdesign/core` + `@astryxdesign/theme-gothic`,
MIT) — dark-only Gothic theme (deep blue-gray surfaces, Fustat body type,
display headings) customized with the Cineverity gold identity. Setup follows
the Astryx Next.js guide: pre-built CSS imports in `app/globals.css`
(fonts → reset → astryx.css → gothic theme.css), `Theme` + `LinkProvider`
in `app/providers.tsx`. The CLI-generated guide lives in `frontend/AGENTS.md`.

## Identity layer (over Astryx tokens)

`globals.css` overrides Astryx custom properties (`--color-accent` → brand
gold `#e8b64a`, on-accent stays near-black) and adds the Cineverity layer:

- **Surfaces**: `.glass` (blurred gradient glass, hairline borders, deep
  shadows), `.gold-ring` (gold edge + glow), aurora conic-gradient hero
  panels with slow rotation, film-grain-free vignette.
- **Type**: gold-gradient display text (`.gold-text`, shimmer animation),
  letter-spaced `.eyebrow` labels with gold rules.
- **Motion** (`lib/motion.tsx`): `Reveal` (IntersectionObserver fade/rise,
  staggered delays), `CountUp` (eased numbers), `AnimatedBar` (fills on
  view), animated SVG gauges in score components, page-in transitions,
  typing dots, pulsing status dots, hover lift + gold glow on cards.
  All motion respects `prefers-reduced-motion`.

## Astryx components in use

Button (primary gold / secondary / destructive), TextInput (labels,
clear, loading), Card, Badge (band/status semantics), Banner (errors),
Skeleton (loading rows), Spinner, Table (dashboard), Theme/LinkProvider.
Charts remain Recharts, recolored to the gold gradient; complex data
visuals (gauges, CI bars) are custom SVG/CSS for animation control.

## Page map (full rewrite)

| Surface | Treatment |
|---|---|
| Home | Aurora hero, floating logo medallion, glass search (Astryx TextInput+Button), animated stats, 4-step how-it-works, S1–S12 signal chips, feature cards, CTA band |
| Analyze / Run | Animated risk gauge, band badges, platform cards with bars + CIs, stage timeline with status dots, review explorer with evidence panel |
| Dashboard | Astryx Table (status/band badges, gold risk), luxury empty state, skeleton loading |
| New analysis | 3-step wizard stepper, source-plan cards with enabled/disabled badges |
| Compare | CI interval bars, delta badges, glass table |
| Settings | Org/key cards, one-time key reveal panel, destructive revoke |
| Login | Brand-medallion aurora card, magic-link flow, dev-token hint |
| Chat | Aurora hero, glass composer, streaming reply + typing dots |
| Methodology / Benchmark | Editorial glass sections, gold metric rows with bars, signal table |
| Status | Pulsing component dots + badges, live refresh (30s) |
| Public report | Aurora report header, big gold risk numeral, per-platform rows, right-of-reply form |
| Legal | Hero band + glass editorial sections |
| Chrome | Sticky glass header, gold-gradient wordmark, luxury footer, glass command palette (⌘K with arrow navigation), glass consent dock |

## Rules kept

- No `NEXT_PUBLIC_*` secrets; browser still talks only to the server proxy.
- All API contracts, SSE/polling behavior, i18n keys, and test-asserted
  strings preserved; heading hierarchy kept axe-clean.
- Liquid-glass reserved for chrome/surfaces; data tables stay flat and
  legible over the glass.

## Refinement pass (pitch black + micro-interactions)

- **Pitch black**: Astryx surface tokens overridden to `#000` body /
  `#0a0a0b` cards; softened color washes; vignette + ultra-subtle film
  grain overlay (`body::after`, SVG turbulence, pointer-transparent).
- **Scroll progress**: gold bar at viewport top (`ScrollProgress`).
- **Nav**: gold underline grows on hover; active route underlined via
  `usePathname` (`nav-active`).
- **Cursor spotlight**: delegated pointer tracking sets `--mx/--my` on
  hovered `.glass` surfaces; radial gold wash follows the cursor
  (`SpotlightEffect`, `prefers-reduced-motion` aware).
- **Button shine**: diagonal light sweep on hover for legacy
  `.btn-primary` and Astryx `.astryx-button`; press-scale on chips/buttons.
- **Home marquee**: infinite platform/signal ticker (pauses on hover,
  edge-faded masks).
- **Route transitions**: `app/template.tsx` page-in animation on every
  navigation; table rows stagger-fade; candidate posters zoom on hover.
- **404**: luxury "Lost reel" not-found page.
- Smooth scrolling, antialiased text, gold focus rings throughout.
