# Design and Build Standards for Mark's Web Apps

Use this brief to build a new app to the same standard as the Integrity Console, Mark's signed-in Next.js and FastAPI web app for Ukrainian procurement data. Everything below describes what that console actually does, with exact values taken from its source. Reuse the design system, the interaction patterns and the engineering habits. Do not reuse its subject matter: no procurement terms, no Ukrainian strings, no blue-and-yellow stripe.

The new app is a job-search tracker. Section 16 shows how each console pattern applies to it.

---

## 1. What Mark expects

1. **It looks designed, not generated.** Warm paper neutrals, a serif display face, hairline edges, soft depth and purposeful motion. It should never look like a stock component library, a Bootstrap admin template or a purple-gradient landing page.
2. **It is a real signed-in web app.** It has accounts, a sidebar, a command palette, light and dark themes, and it works on a phone. A feature is done only when Mark can sign in at `http://localhost:3000` and reach it from the sidebar. Never substitute Streamlit, a notebook or a static mockup.
3. **It is honest.** Never present a number you have not computed or the user has not entered. Label every number with where it came from. A score is a reason to look closer, never a probability of an outcome. Sample data is visibly labeled and can be removed in one click.
4. **It is verified, not asserted.** Typecheck, lint, Playwright on desktop and phone, and screenshots in both themes. Report results as "N passed, 0 failed", with the failures listed if there are any.
5. **It is plain in its writing.** Use American spelling and short, specific labels. Avoid hype words ("seamless", "powerful", "unlock", "supercharge"), and do not use emoji as icons.

---

## 2. Working rules for the build session

- **Platform:** Windows, PowerShell and the Git Bash tool. PowerShell blocks `npm.ps1`, so use `npm.cmd` and `npx.cmd`. Use Windows-safe paths.
- **Cold-resume file:** keep a `docs/PROJECT_STATE.md` with the current phase, the finished gates, open questions, blockers and the exact next command. Update it at every gate and before stopping.
- **Gates, not vibes:** plan, then scaffold, then build the shell and design system, then the features, then verify. Stop at each gate with what works, what changed and the next command. Between gates, keep going without asking permission for reversible in-scope work. Batch genuinely blocking questions into one ask.
- **Prefer scripts:** when a check needs more than about three related tool calls, write one script and print only the summary, such as `N / M checks passed` plus a line for each failure.
- **Secrets:**
  - Never hardcode, echo, log or commit credentials.
  - Generated dev credentials go in a git-ignored file (`var/dev_account.json`), never in chat.
- **Git:**
  - Commit locally at each gate.
  - Do not push anywhere unless Mark names his own repository.
  - Do not add AI attribution lines to commit messages.
- **Infrastructure:** add none without a demonstrated need. SQLite locally is enough. Recommend Postgres, Redis, a queue or hosting when it would help, but do not add them unasked.
- **Next.js 16 has breaking changes from what you may remember.** Read the guides in `node_modules/next/dist/docs/` before writing routing, caching or config code, and heed deprecation notices.

---

## 3. Stack

Match the console's stack. The versions below are the console's pins: use those, or the current stable release if a newer one exists.

| Layer | Choice | Version in console |
|---|---|---|
| Framework | Next.js App Router, React, TypeScript | next 16.4.6, react 19.3.0 |
| Styling | Tailwind CSS v4 (CSS-first `@theme`, no tailwind.config.js) via `@tailwindcss/turbopack` | 4.3.3 |
| Headless UI | `radix-ui` (Dialog, etc.) | 1.8.1 |
| Variants | `class-variance-authority`, `clsx`, `tailwind-merge` (a `cn()` helper) | 0.7.1 / 2.1.1 / 3.7.0 |
| Icons | `lucide-react` only | 1.74.0 |
| Data fetching | `@tanstack/react-query` | 5.108.0 |
| Motion | `motion` (import from `motion/react`) | 14.14.0 |
| Scroll scenes | `gsap` + ScrollTrigger, dynamically imported, for one pinned scroll story only | 3.15.1 |
| Charts | `echarts`, tree-shaken core with the canvas renderer | 6.1.0 |
| Network graphs (if needed) | `cytoscape` + `cytoscape-fcose` | 3.35.0 |
| Maps (if needed) | `maplibre-gl` + deck.gl overlay | 6.19.0 / 9.4.1 |
| Fonts | `next/font/google`: Inter (UI), Source Serif 4 (display), JetBrains Mono (ids, keys, code) | |
| API | FastAPI: routers (thin) → services (logic) → db; Pydantic schemas; `uv` for the venv | |
| App database | SQLite locally (`var/app.db`); PostgreSQL through an env URL when deployed | |
| Auth | scrypt password hashes (stdlib), HS256 JWT in an httpOnly SameSite=Lax cookie, roles | |
| Tests | Playwright (desktop 1440×900 and Pixel 7), pytest, ruff, `tsc --noEmit`, eslint | 1.65.1 |
| Types from API | `openapi-typescript` against FastAPI's `/openapi.json` | 7.13.0 |

**Drag and drop:** the tracker needs it for the pipeline board, and the console has none. Use `@dnd-kit/core` and `@dnd-kit/sortable` for their keyboard sensor and screen-reader announcements. Check the current version before installing.

---

## 4. Architecture

```
Browser ──▶ Next.js (:3000) ──/api/* rewrite──▶ FastAPI (:8000)
                                                 │ routers   validate input, check role, meter usage
                                                 │ services  one per feature area
                                                 └─▶ db/     SQLite locally, Postgres via env
```

- **Same origin:** the browser only talks to the Next.js origin. `next.config.ts` rewrites `/api/:path*` to FastAPI, so the session cookie is same-origin and the browser needs no CORS.
- **Client-side fetching:** every page fetches in the browser with React Query. Set `cacheComponents: false`, because hidden copies of earlier routes duplicated element ids and broke in-page anchors.
- **Config flags:** `poweredByHeader: false`, `devIndicators: false`, and `output: "standalone"` behind an env flag.
- **Security headers** on every route:
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: same-origin`
  - `X-Frame-Options: DENY`
  - `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- **Metadata:** `robots: { index: false, follow: false }` while the app is private.
- **Timing:** the API adds a `Server-Timing: app;dur=…` header to every response so performance tests can read the server time.
- **Server-side enforcement:** limits and permissions are enforced on the server, never only in the UI. Every query that touches user data filters by the owner (tenant isolation). Use parameterized SQL only.
- **Dev seed:** `scripts/seed_dev.py` creates a dev account with a generated password and writes it to the git-ignored `var/dev_account.json`. The first account on a fresh install owns the workspace.

---

## 5. Visual language

### 5.1 Character

An editorial data instrument: calm, warm, precise. Paper-like neutrals and near-black ink carry the page. There is one blue accent for action, the "you are here" state and the highlighted data series. Display headings are serif. Small uppercase tracked eyebrows label everything. Numbers are tabular. Depth comes from hairline rings and soft shadows, not heavy borders. Color is reserved for meaning.

Reference screenshot (dark theme, English): `C:\Users\markc\Downloads\ukraine\platform\docs\screens\xray_dark_en.png`.

### 5.2 Color tokens

Put these in `app/globals.css`. The neutrals and data colors are a validated dataviz palette with separate light and dark steps; reuse them as they are. Replace only the two decorative identity colors (`--brand-a`, `--brand-b`; the console's were Ukrainian blue and yellow) with the new app's own pair. Identity colors are **decoration only** and never encode data.

```css
@import "tailwindcss";
@custom-variant dark (&:where([data-theme="dark"], [data-theme="dark"] *));

:root {
  color-scheme: light;
  --page: #f4f3ee;  --surface: #fcfcfb;  --surface-2: #f0efe9;  --surface-3: #e8e6df;
  --line: #e1e0d9;  --line-strong: #c9c7bd;
  --ink: #0b0b0b;   --ink-2: #52514e;    --muted: #6e6d67;     --axis: #898781;  --grid: #e1e0d9;
  /* categorical series */
  --s1: #2a78d6; --s2: #eb6834; --s3: #1baf7a; --s4: #eda100; --s5: #e87ba4; --s7: #6250d6;
  /* status: fills and their readable text colors */
  --good: #0ca30c; --warn: #fab219; --serious: #ec835a; --crit: #d03b3b;
  --good-ink: #006300; --warn-ink: #7a5000; --crit-ink: #a62626; --none-ink: #6e6d67;
  /* diverging and sequential */
  --div-lo: #2a78d6; --div-mid: #f0efec; --div-hi: #e34948;
  --seq-1: #cde2fb; --seq-4: #3987e5; --seq-7: #0d366b;
  /* action */
  --accent: #1f5fae; --accent-ink: #ffffff; --focus: #2a78d6;
  /* identity: decoration only (choose the new app's pair) */
  --brand-a: …; --brand-b: …;
  --shadow-1: 0 1px 0 rgba(11,11,11,.04), 0 1px 2px rgba(11,11,11,.06);
  --shadow-2: 0 12px 32px -12px rgba(11,11,11,.18), 0 2px 6px rgba(11,11,11,.06);
  --ring: rgba(11,11,11,.1);
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #0d0d0d;  --surface: #1a1a19;  --surface-2: #21211f;  --surface-3: #2a2a27;
  --line: #2c2c2a;  --line-strong: #383835;
  --ink: #f0efec;   --ink-2: #c3c2b7;    --muted: #8f8e85;     --axis: #898781;  --grid: #2c2c2a;
  --s1: #3987e5; --s2: #d95926; --s3: #199e70; --s4: #c98500; --s5: #d55181; --s7: #9085e9;
  --good-ink: #2fc22f; --warn-ink: #fab219; --crit-ink: #f08a8a; --none-ink: #8f8e85;
  --div-lo: #3987e5; --div-mid: #383835; --div-hi: #e66767;
  --accent: #4d93e8; --accent-ink: #0b0b0b; --focus: #6da7ec;
  --shadow-1: 0 1px 0 rgba(255,255,255,.03);
  --shadow-2: 0 18px 40px -16px rgba(0,0,0,.6);
  --ring: rgba(255,255,255,.1);
}
@theme inline {
  --color-page: var(--page); --color-surface: var(--surface); --color-surface-2: var(--surface-2);
  --color-surface-3: var(--surface-3); --color-line: var(--line); --color-line-strong: var(--line-strong);
  --color-ink: var(--ink); --color-ink-2: var(--ink-2); --color-muted: var(--muted);
  --color-s1: var(--s1); --color-s2: var(--s2); --color-s3: var(--s3);
  --color-good: var(--good); --color-warn: var(--warn); --color-serious: var(--serious); --color-crit: var(--crit);
  --color-good-ink: var(--good-ink); --color-warn-ink: var(--warn-ink); --color-crit-ink: var(--crit-ink);
  --color-accent: var(--accent); --color-accent-ink: var(--accent-ink); --color-focus: var(--focus);
  --font-sans: var(--font-inter), ui-sans-serif, system-ui, sans-serif;
  --font-serif: var(--font-serif4), ui-serif, Georgia, serif;
  --font-mono: var(--font-jbm), ui-monospace, monospace;
  --shadow-1: var(--shadow-1); --shadow-2: var(--shadow-2);
}
```

**Tinted fills use `color-mix`, not new hex values.** For example, a "good" badge background is `color-mix(in oklab, var(--good) 12%, transparent)`, and text selection is `--s1` at 30%. Every tint therefore follows the theme automatically.

### 5.3 Typography

| Role | Spec |
|---|---|
| Hero headline | `font-serif`, 40px → 60px at `sm`, semibold, leading 1.02, tracking −0.025em |
| Page title (h1) | `font-serif`, 30px → 38px, semibold, leading 1.1, tracking −0.015em |
| Eyebrow above a title | 12px, medium, uppercase, tracking 0.14em, `text-muted` |
| Lede under a title | 15px, leading-relaxed, `text-ink-2`, max-w-3xl, one or two sentences |
| Panel title | 15px, semibold, tracking −0.01em; subtitle 13px `text-muted` |
| Body and table text | 13–13.5px for dense UI, 14–15px for reading |
| Sidebar group label | 10.5px, semibold, uppercase, tracking 0.14em, muted |
| KPI value | 28px → 32px, semibold, leading-none, tracking −0.03em, tabular numbers |
| Meta, captions, footers | 11–12px, `text-muted` |
| IDs, keyboard hints, code | JetBrains Mono, 10.5–12.5px |

Body text sets `font-feature-settings: "cv11", "ss01"`, antialiasing and `text-rendering: optimizeLegibility`. Give every number a `.num` class (`font-variant-numeric: tabular-nums`) so columns align.

### 5.4 Shape, depth, spacing

- **Edges:**
  - Use a 1px inset ring, not a border, on cards and controls: `.hairline { box-shadow: inset 0 0 0 1px var(--ring) }`.
  - Use real `border-line` borders only as dividers (header bottom, table rows, sidebar edge).
- **Radii:**
  - `rounded-lg` for buttons and controls.
  - `rounded-xl` for inputs in lists, tables and alerts.
  - `rounded-2xl` for panels and KPI tiles.
  - `rounded-3xl` for feature blocks.
  - `rounded-[28px]` for the hero.
- **Depth:** `shadow-1` at rest. Interactive tiles lift on hover: `hover:-translate-y-0.5 hover:shadow-2`, 200ms.
- **Control heights:**
  - `h-8` small, `h-9` default, `h-11` large.
  - Icon buttons are `h-8 w-8` or `h-9 w-9`.
  - The header is `h-16`.
- **Layout:**
  - Main column `max-w-[1440px]`, padding `px-4 sm:px-6 lg:px-8`, `py-6 lg:py-8`.
  - Vertical rhythm is `space-y-6` within a page and `space-y-10` between major blocks on the overview.
- **Grids:** `grid-cols-1 sm:grid-cols-2 xl:grid-cols-4` for KPI rows, with `gap-3`.

### 5.5 Signature details

- **Decorative stripe:** a 6px vertical stripe on the hero's left edge in the two identity colors, `linear-gradient(var(--brand-a) 0 50%, var(--brand-b) 50% 100%)`. It appears again on the sign-in screen.
- **Hero glow:** a blurred radial glow in `--s1` at 30% opacity, top right (`h-80 w-80 blur-3xl`).
- **Paper grain:** a 0.6px dot pattern on a 3px grid at about 5% ink, used on large dark brand surfaces. It is turned off under `forced-colors`.
- **Live dot:** a small green dot with a pulsing ring (1.8s), placed next to anything that is live or fresh ("Data to 17 Apr 2026"). Use it only when the data really is live.
- **The "why" callout:** one sentence of method under a figure. It has a 2px `--s1` left rule, a 6% `--s1` tint and `text-ink-2`. Every chart or score gets one: what it shows and how to read it.
- **Provenance tag:** a tiny uppercase pill on KPI tiles saying where the number came from. In the console the tags were `live` (green with a live dot), `research` (gray) and `reported` (amber), each with a tooltip.
- **Logo mark:** an inline SVG, 32×32, a rounded square in `--ink` with a simple glyph in `--page`. It inverts automatically with the theme. Draw a new mark for the new app.

---

## 6. App shell

- **Theme before paint:** an inline `<script>` in `<head>` reads `localStorage` (or `prefers-color-scheme`) and sets `<html data-theme>` before first paint, so the wrong theme never flashes. Set `suppressHydrationWarning` on `<html>`. Give `viewport.themeColor` light and dark values that match `--page`.
- **Providers:** a QueryClient with `refetchOnWindowFocus: false`, then a preferences provider, then `<MotionConfig reducedMotion="user">`.
- **Preferences:** stored in `localStorage` and read with `useSyncExternalStore`, so the server render hydrates cleanly. Wrap writes in try/catch for private browsing.
- **Sidebar** (desktop, `lg` and up):
  - Sticky and full height, `w-[248px]`, collapsing to `w-[68px]` with a `transition-[width] duration-300`. The collapsed state is saved.
  - Nav items are grouped under uppercase eyebrow labels.
  - Item: `h-9 rounded-lg px-2 text-[13.5px]` with a 16px lucide icon.
  - Active item: `bg-surface shadow-1 hairline text-ink` with `aria-current="page"`, plus a 3px accent bar on the left that slides between items (`motion.span layoutId="nav-on"`).
  - The flagship feature's icon is tinted `text-s1` when inactive.
  - Collapsed items show their label as a `title` tooltip.
  - A "Collapse" button sits at the bottom.
- **Mobile drawer** (below `lg`):
  - A hamburger opens a 280px drawer that slides in with a spring (`damping 30, stiffness 300`) over a 40% black scrim.
  - Choosing a link closes it.
- **Header:**
  - Sticky, `h-16`, translucent: `bg-[color-mix(in_oklab,var(--page)_86%,transparent)] backdrop-blur-md`.
  - It holds a search pill (`rounded-xl bg-surface hairline`, placeholder text and a `Ctrl K` kbd chip) that opens the command palette.
  - On the right: the data-freshness live dot, a theme toggle (Sun/Moon), and the user's name with org/plan in 11px muted text, then sign-out.
  - Items hide progressively at `sm`, `md` and `xl` so the header never wraps.
- **Command palette:**
  - Opened by Ctrl/⌘+K, or by `/` when not typing in a field.
  - A Radix `Dialog`: `top-[12vh]`, `w-[min(640px,calc(100vw-32px))]`, `rounded-2xl`, `shadow-2`, and an overlay of `bg-black/40 backdrop-blur-[2px]`.
  - A 56px input with the search query debounced 250ms against the API. Results come first (an icon, label and detail line for each), then matching pages.
  - ↑/↓ moves the selection, Enter opens it and Esc closes. The selected row shows a ↵ icon.
  - A footer line gives the key hints.
  - It has an sr-only `Dialog.Title` and `Description`.
- **Footer:** 11.5px muted, above a top border. It carries the app's one-sentence honesty statement and the copyright.
- **Skip link** to `#main` as the first focusable element.

---

## 7. Component library

Build these as small typed components in `components/ui/primitives.tsx` and a few feature folders. The class strings are the console's.

| Component | Behavior and styling |
|---|---|
| `Button` (CVA) | Variants: `primary` (`bg-accent text-accent-ink shadow-1 hover:brightness-110`), `secondary` (`bg-surface hairline hover:bg-surface-2`), `ghost`, `danger`. Sizes `sm h-8`, `md h-9`, `lg h-11 text-[15px]` and `icon h-9 w-9`. A `loading` prop shows a spinning `Loader2`. Pressing nudges it `active:translate-y-px`. Disabled is 50% opacity with no pointer events. |
| `ButtonLink` | The same look on a Next `Link`; external links open with `target="_blank" rel="noreferrer noopener"`. |
| `PageHeader` | Eyebrow, serif h1, lede and right-aligned actions; `mb-6`, wraps on small screens. |
| `Panel` | A card: `rounded-2xl bg-surface hairline shadow-1`, a header with title, subtitle and actions, and a `p-5` body. |
| `Kpi` | Big tabular value with an optional muted `compare` ("vs 1.1%"), a label, a `sub` line pinned to the bottom, and an optional provenance tag. Lifts on hover. |
| `CountUp` | Counts to the value when scrolled into view (1.1s). The exact formatted value is always in `aria-label`, and with reduced motion it shows the final value immediately. |
| `SourceTag` | The provenance pill (section 5.5). |
| `Why` | The method callout (section 5.5). |
| `Badge` | Tones: neutral, crit, warn, good, info. `rounded-full px-2.5 py-0.5 text-[12px]` on a 12–16% `color-mix` tint. |
| Status tile | A card with a 3px colored top rule, an uppercase 11.5px title, a state **word with an icon** (AlertTriangle, Eye, CheckCircle2, CircleDashed) in the state's ink color, a detail sentence, and an evidence line under a dashed divider. Never use color alone. |
| Status meter | A row of small rounded bars (`h-7 w-3.5`), one per check or stage and colored by state, that grow in with a 60ms stagger. A big serif count sits beside it ("2/8"). |
| `Field` | Label in 12px uppercase tracked muted text, then the control, then an optional hint. |
| `Input`, `Select` | `h-9 rounded-lg bg-surface px-3 hairline`; placeholder `text-muted`. |
| `Segmented` | `role="radiogroup"`, a `bg-surface-2` track; the selected option is `bg-surface shadow-1 hairline`. Use it for 2–6 options such as time windows or tabs. |
| `Switch` | `role="switch"`, a 36×20 track that turns accent when on, with a white knob moving over 200ms. |
| `Range` | A native range input with `accent-[var(--accent)]` and the formatted value shown to the right. |
| `Toolbar` | The filter strip above a table or chart: `rounded-2xl bg-surface p-3 hairline`, fields aligned to the bottom. |
| `DataTable<R>` | Typed columns (`label`, `align`, `render`, `value` for sort/filter/CSV, `href`). A text filter, a row count, and CSV download (UTF-8 BOM, properly escaped). Sortable headers with `aria-sort` and arrow icons. Pagination (15 rows, chevrons, "3 / 12"). Row hover tint, right-aligned tabular numbers, cells truncated at 22rem, link cells in `text-s1`, and a custom empty message. The table scrolls inside its own `rounded-xl hairline` box, never the page. |
| `EChart` | See section 9. |
| In-page contents (scrollspy) | On long detail pages, a sticky `w-44` "On this page" list at `xl` with a left rule. The active section is tracked with an IntersectionObserver (`rootMargin: -20% 0px -60% 0px`) and marked by a 2px accent bar that slides between items (`layoutId`). |
| Toast or inline confirmation | A short message after an action ("Saved to the workspace", "Report downloaded"), dismissed after 3.5s. |
| Report export | One click downloads a self-contained HTML (or CSV) report named `<kind>_<id>.<ext>`. |
| `Skeleton` | A shimmer gradient (`surface-2 → surface-3 → surface-2`, 1.6s linear) shaped like the content it replaces. |
| `Loading` | A spinner inside a pinging `--s1` halo with a label and `role="status"`. |
| `ErrorState` | `role="alert"` with a `data-app-error` attribute (tests look for it) on a crit tint: "status · detail" plus a **remedy** line saying what to do. |
| `Empty` | A `bg-surface-2` row with an Info or Check icon and one sentence that says what to do next. |

---

## 8. Motion

Motion explains change and rewards attention. It never blocks reading. Use one easing everywhere: `const EASE = [0.22, 1, 0.36, 1]`.

| Pattern | Spec |
|---|---|
| `Reveal` | Fade in from `y: 14` over 0.6s when 8% into the viewport; plays once. |
| `Stagger` | Children enter 0.07s apart (0.05s initial delay), each from `y: 12, scale: 0.985` over 0.55s. Used for KPI rows and tile grids. |
| `CountUp` | 1.1s to the value on entering the viewport. |
| `Swap` | When a filter changes, the content keyed by the filter state cross-fades from 0.35 to 1 opacity over 0.35s, so the user sees the result update. |
| Hero entrance | 0.7s fade and rise from `y: 16` on first load. |
| Shared-layout indicators | The sidebar active bar and the in-page contents bar move between items with `layoutId`. |
| Drawer | Spring, `damping 30, stiffness 300`; the scrim fades. |
| Charts | Initialize only when scrolled into view, so the entrance is seen. Animate 700ms on entry and 450ms on update with `cubicOut`. |
| Sign-in screen | The fact lines slide in from `x: -12`, 0.12s apart; the form rises from `y: 12`. |
| Pinned scroll story (overview only) | GSAP ScrollTrigger pins one explainer block (`start: "top top+=64"`, `end: "+=1100"`, `scrub: 0.4`). A progress bar fills, four steps step through (inactive steps at 0.28 opacity), and an inline SVG diagram changes with each step (stroke-dashoffset draws, fills and opacity cross-fade). Import GSAP dynamically and revert its context on unmount. |
| Ambient | Skeleton shimmer 1.6s and live-dot pulse 1.8s. Nothing else loops. |

**Reduced motion is required:**

- Set `<MotionConfig reducedMotion="user">`.
- Add a CSS `@media (prefers-reduced-motion: reduce)` block that sets every animation and transition to 0.001ms.
- Turn off ECharts animation (`animation: !reduce`).
- Replace the pinned story with static stacked cards.
- Have counters show their final value immediately.

**Print:** hide the sidebar, header and `.no-print`, use a white background, and force every scroll-revealed element visible (`opacity: 1; transform: none`).

---

## 9. Charts and data display

If the `dataviz` skill is available in the session, load it before writing chart code.

- **Tokens:** canvas charts cannot read CSS variables. A `useTokens()` hook reads the computed CSS variables into a plain object, recomputed when the theme changes. Every chart option is a function `(tokens) => option`, so charts re-theme instantly.
- **Shared chrome (`base(t)`):**
  - Transparent background; the app font at 12px in `ink-2`.
  - `grid: { left: 8, right: 16, top: 28, bottom: 8, containLabel: true }`.
  - Tooltip on the `page` color with a `line-strong` 1px border, `padding [8,10]`, a 10px radius, a soft shadow and `confine: true`.
  - Legend with `roundRect` 10×10 icons.
  - `aria: { enabled: true }`.
- **Recessive axes (`axis(t)`):** `line-strong` axis line, no ticks, 11px `muted` labels, `grid`-colored split lines. Axis names carry units ("bid, ₴", "per 1,000 lots").
- **Color for meaning:**
  - The series of interest is `--s1`. A contrasting "attention" series is `--s2`.
  - Context series are `--line-strong` gray. "Before" compared with "after" is gray beside color.
  - Ratios use the diverging palette, on a log scale around 1.
  - Intensity uses the sequential blue ramp: `#cde2fb #9ec5f4 #6da7ec #3987e5 #256abf #184f95 #0d366b`.
  - Heatmap labels switch to white on the dark steps.
- **Marks:**
  - Bars `barMaxWidth` 12–18 with radius `[0,4,4,0]` on horizontal bars, and direct value labels at the bar end instead of a gridline hunt.
  - Lines 2px with no symbols; light smoothing (0.25) and a fading area gradient only for sparklines.
  - Reference lines are dotted and muted, with a short label (for example a key date or the 1.0 baseline).
  - Heatmap cells have a 2px `surface` border with a 4px radius.
- **Every chart:**
  - A `role="img"` container with a specific `aria-label`.
  - A "table" toggle at the top right that swaps the chart for its data table.
  - A `ResizeObserver`; dispose on unmount.
  - Chart instances are created only after the container scrolls into view (`rootMargin: 0px 0px -10% 0px`).
  - Set an explicit height, usually 320px.
- **Numbers:**
  - Format with `Intl.NumberFormat` helpers (`num`, `pct`, `money`, `moneyShort` with k/M/bn, `ratio` with "×", `date` as "12 Mar 2026").
  - A missing value prints "–", never 0 and never "NaN".
  - Always show n next to a rate when n is small.
- **Heavy visuals** (maps, graphs): load with `next/dynamic` and `ssr: false`, showing a skeleton of the same height while loading.

---

## 10. Loading, empty, error, success

Every data view handles all four states. Tests check this.

- **Loading:**
  - Use a skeleton in the shape of the content for tiles and charts.
  - Use `Loading` with a label for whole panels.
  - Keep the previous data on screen during refetches (`placeholderData: keepPreviousData`) so filters never flash empty.
- **Empty:** one sentence saying what is missing and the next action ("No applications yet. Press Ctrl K and choose Add application.").
- **Error:** `ErrorState` shows the HTTP status, the server's `detail` and a `remedy`. The API returns `{ detail, remedy }` on every handled error.
- **Success:** an inline confirmation or toast, and the affected queries are invalidated so the page updates without a reload.

---

## 11. Copy and voice

- **Every page** has an eyebrow (the section group), a concrete serif title and a one-sentence lede saying what the page is for.
- **Labels** are short and literal ("Save case", "Watch", "Report", "Filter rows"). Use sentence case except for eyebrows and tile titles, which are uppercase via CSS, never typed in capitals.
- **Honesty statements** go in the footer and in the "why" callouts. The console's was "Every flag is a reason to look closer, not proof of guilt." The tracker needs its own equivalent (section 16).
- **Spelling:** American everywhere (color, organization, favorite, analyze).
- **No filler:** no "Welcome to your dashboard!", no exclamation marks, no emoji and no marketing adjectives. Lead with the fact.
- **Numbers** in copy are computed from data at render time, never typed into strings, unless they are fixed reference facts with a source.

---

## 12. Accessibility

- **Keyboard:**
  - A skip link and a visible `:focus-visible` ring (2px `--focus`, 2px offset, 6px radius).
  - Everything works from the keyboard: the palette, the segmented controls, the board's drag and drop (keyboard sensor), dialogs (focus trap via Radix) and table sorting.
- **ARIA:**
  - `aria-current="page"` on the active nav item; `aria-pressed` on toggles.
  - `role="radiogroup"`/`radio` on segmented controls and `role="switch"` on switches.
  - `aria-sort` on table headers; `role="status"` and `role="alert"` where they apply.
- **Status:** state is never color alone; it always has an icon and a word.
- **Charts and counters:** charts have labels and a table alternative. Counters carry the exact value in `aria-label`.
- **Contrast** is validated in both themes, which is why status text uses the `*-ink` tokens, not the fills.
- **Forced colors:** decorative textures are off under `@media (forced-colors: active)`.
- **Scrollbars:** thin and quiet (`scrollbar-width: thin; scrollbar-color: var(--line-strong) transparent`).

---

## 13. Responsive behavior

- Design for 1440×900 first, then make it right on a phone (Playwright's Pixel 7 profile).
- **The page never scrolls horizontally.** A test asserts `scrollWidth - clientWidth <= 1` on every page on mobile. Wide tables and charts scroll inside their own containers.
- Below `lg`, the sidebar becomes the drawer. KPI grids collapse from 4 columns to 2 to 1. Toolbars wrap. Header extras hide by breakpoint.
- Use `min-h-dvh` and `h-dvh`, not `vh`.

---

## 14. Data fetching, API and auth

- **`api<T>(path, { params, json, method })`:**
  - Prefixes `/api/v1`, sends cookies same-origin, and JSON-encodes bodies.
  - On error it throws `ApiError(status, detail, remedy)`.
  - On **401** it sends the browser to `/login?next=<current path>`.
- **`useApi<T>(path | null, params)`:**
  - React Query with key `[path, params]`.
  - A `null` path disables the query (use this for lazy tabs).
  - `staleTime` 5 minutes, `keepPreviousData`, and a retry only once and only on 5xx.
- **`useApiMutation(method, pathFn, invalidateKeys)`:** invalidates the listed query keys on success.
- **`useMe()`:** the signed-in user, org, role and plan; it drives the header and permission checks.
- **Sign-in and sign-up screen:**
  - A two-column split at `lg`. The left is a dark brand panel (`#0d0d0d`, paper grain, identity stripe, serif headline at 44px, and three or four mono "fact lines" with 32px rules that slide in). The right is a compact form (`max-w-sm`).
  - `?next=` is honored but only for same-site paths (it must start with `/`).
- **Roles:** owner > admin > member > viewer, if the app has more than one user. Limits and permissions are checked in the API.
- **Typed client:** generate TypeScript types from FastAPI's OpenAPI with `openapi-typescript`, so front and back cannot drift.

---

## 15. Testing and definition of done

A gate passes only when all of the following are true and reported with real output.

**API:**
- `pytest -q` covers unit tests (auth, permissions, tenant isolation, services) and contract tests that hit every endpoint and check shapes and invariants.
- `ruff check` is clean.

**Web:** `npm.cmd run typecheck` and `npm.cmd run lint` are clean.

**Playwright**, run against the production build (`next build` + `next start`) before calling the work finished. It needs two projects, desktop 1440×900 and Pixel 7, and covers:
- **Navigation:** the sidebar reaches every page; each has an `h1` with the expected text and `aria-current` on its link.
- **No errors:** no page errors or console errors (collect them, and ignore only third-party noise such as map tiles or extensions); no `[data-app-error]`.
- **Shell controls:** the collapsible sidebar works; the theme toggle switches and persists across a reload.
- **Mobile:** every page has no horizontal scroll; the drawer opens, navigates and closes; a full-page screenshot of each page is saved to `test-results/screens/`.
- **Motion:** scroll reveals fire; under `reducedMotion: "reduce"` nothing pins, counters show final values, and CSS animation durations are under 0.01s.
- **Workflows:** each core user path runs end to end (create, edit, move, export, delete) and the downloaded file name is checked.
- **Performance:** warm-cache time to first heading and to the main data response is checked against a budget per page, with results written to `test-results/perf.json`.

**Visual review:** look at the screenshots in both themes before reporting. Fix clipped text, overlaps, uneven gaps and anything that looks off.

**Report** in this form, with the real counts filled in: "API N passed, 0 failed; web typecheck and lint clean; Playwright N passed, 0 failed (desktop and mobile)". Quote any failures.

---

## 16. Applying this to a job-search tracker

This section is a proposal, not a fixed scope. Confirm it with Mark before building (see the kickoff prompt).

**Honesty line** (footer and "why" callouts): "Scores and rates here describe your own search history. They are not predictions of any employer's decision." Show n beside every rate. Under about 10 applications in a group, say "too few to compare" instead of showing a percentage.

**Provenance tags** (the console's `live`/`research`/`reported` become):
- `posting`: taken from the job posting the user saved.
- `you`: entered by the user.
- `computed`: derived by the app, with a tooltip saying how.

Never invent salary or market data. A salary shown is the posted range or the user's own figure, tagged.

**Status, always with an icon and a word:** Saved, Applied, Screening, Interviewing, Offer, Accepted, Rejected, Withdrawn, No response. Map them to the console's state styles: active stages in `s1`, offer and accepted as good, rejected as crit, no response as muted with a dashed icon.

| Console pattern | Tracker feature |
|---|---|
| Overview hero and KPI row with CountUp | **Search at a glance.** Serif headline ("Week 6 of your search"). KPIs: active applications, response rate (with n), interviews in the next 7 days, days since the last application. |
| Pinned scroll story | An optional first-run explainer of the tracker's loop (save, apply, follow up, prepare, decide), which becomes static cards under reduced motion. Use it on the overview only. |
| Charts with tokens | A stage funnel with conversion between steps; a calendar heatmap of applications per day; a sparkline of weekly applications against a goal; time-to-first-response bars. |
| Review queue (scored table) | **Needs a follow-up:** applications with no reply after N days (user-set), sorted by days waiting, with one-click "log follow-up". |
| Tender X-ray (detail page with scrollspy) | **Application file:** serif title (role at company); chips (location, remote/hybrid, posted range, source, date applied); a stage meter in place of the check bars; actions (Log activity, Set reminder, Export). Contents: Overview, Timeline, Contacts, Documents, Interview prep, Notes, Saved posting. |
| Status tiles | Interview rounds as tiles: round name, state word and icon, date, interviewer, and an "evidence" line with prep notes or the outcome. |
| DataTable with CSV | **Applications:** filter, sort, paginate, CSV export and CSV import. |
| Watchlists and alerts | **Companies I'm watching:** target companies with notes; a reminder when the user hasn't checked one in N weeks. |
| Network graph (Cytoscape) | **Contacts and referrals,** optional: people linked to companies and applications; a path from you through a contact to a role. |
| Workspace tabs (Segmented) | **Settings:** profile, weekly goal, custom stages, follow-up interval, data export (everything as JSON and CSV), delete all data. |
| Command palette | Jump to any application, company or contact; quick actions "Add application", "Log activity" and "New contact". |
| Report export | One-page HTML summary of an application, or of the whole search for a career coach. |
| New: pipeline board | A Kanban column per stage. Cards show a company monogram, role, days in stage and the next action. Drag and drop works by mouse and keyboard (dnd-kit), and cards glide to their new place (Motion `layout`). Each column shows its count. |
| New: saved posting | Paste the posting text (or the URL plus text) when saving; the app keeps a snapshot because postings disappear. Do not scrape job boards. Any fetch of a URL is user-initiated and optional. |
| New: documents | Resume and cover-letter versions; record which version went with each application. Insights can then compare response rates by version, with n shown. |
| New: interview calendar | Upcoming interviews and deadlines in a list and a month view; `.ics` export per event. |

**Privacy:**
- Data stays in the local database.
- No analytics or third-party calls by default.
- Email or calendar integrations only if Mark asks, and only with explicit consent screens.
- Export-all and delete-all are first-class features.

---

## 17. Reference files on this machine

If the build session runs on Mark's computer, it may read the console's source to copy patterns. Copy only design and infrastructure code, never procurement content.

```
C:\Users\markc\Downloads\ukraine\platform\apps\web\src\app\globals.css            tokens, base styles, utilities
C:\Users\markc\Downloads\ukraine\platform\apps\web\src\app\layout.tsx             fonts, theme-before-paint script
C:\Users\markc\Downloads\ukraine\platform\apps\web\src\components\shell\          app shell, nav, command palette, auth form
C:\Users\markc\Downloads\ukraine\platform\apps\web\src\components\ui\primitives.tsx
C:\Users\markc\Downloads\ukraine\platform\apps\web\src\components\motion\         Reveal, Stagger, CountUp, Swap, scroll story
C:\Users\markc\Downloads\ukraine\platform\apps\web\src\components\charts\echart.tsx
C:\Users\markc\Downloads\ukraine\platform\apps\web\src\components\data\data-table.tsx
C:\Users\markc\Downloads\ukraine\platform\apps\web\src\lib\                        api.ts, prefs.tsx, format.ts, cn.ts, color.ts
C:\Users\markc\Downloads\ukraine\platform\apps\web\e2e\                            Playwright helpers and specs
C:\Users\markc\Downloads\ukraine\platform\apps\web\next.config.ts                  rewrites, headers
C:\Users\markc\Downloads\ukraine\platform\docs\ARCHITECTURE.md                     decisions D1–D10
C:\Users\markc\Downloads\ukraine\platform\docs\screens\xray_dark_en.png            what "finished" looks like
```

**Never open or copy** `.env*`, `e2e\.auth\`, `apps\api\var\`, or anything under `~\.snowflake`. They hold session state or credentials.

---

## 18. What Mark does not want

- A default shadcn, Bootstrap or Material look; purple or rainbow gradients; glassmorphism everywhere; emoji icons.
- Status shown by color alone; charts without units or a table view; percentages on tiny samples without n.
- Spinners where a skeleton fits; layouts that jump when data arrives; pages that scroll sideways on a phone.
- Motion that ignores reduced-motion settings or delays reading.
- Lorem ipsum, invented metrics or fake testimonials. Sample data that is not labeled as sample data.
- "Done" without running the app signed in and reaching the feature from the sidebar.
- A Streamlit or notebook version in place of the web page.
- New infrastructure, paid services or deployments without asking.
- Pushing code anywhere, or committing secrets.
