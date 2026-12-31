# Speaker Designer — CAD Workbench UI/UX & Brand System (SSOT)

This document is the single source of truth for Speaker Designer's visual language, color tokens, spatial architecture, acoustic plotting grammar, and offline-safe component rules.

---

## 1. Brand & Spatial Paradigm: Full-Bleed CAD Workbench

- **Archetype:** Precision acoustic CAD & control-room workbench (*Shapr3D / Figma* direct-manipulation spatial canvas paired with *FabFilter Pro-Q* spectrum clarity and *Genelec GLM* Dark/Light dual-theme discipline).
- **Zero-CDN / Offline-First:** System UI sans (`system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`) + tabular monospace (`ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`, `font-variant-numeric: tabular-nums`), local vendored `/vendor/plotly.min.js`, and inline `1.5–2.0 px` stroke SVGs (`currentColor`). No external font or icon CDNs.
- **Step 2 Movable Dual-Scope CAD Workbench (`#step-design`):**
  - **Movable, Resizable & Collapsible Columns (`#wb-flex`):** All 3 workbench panes (`CAD`, `Acoustics`, `Inspector`) support drag-and-drop column reordering via `⋮⋮` handles, capture-phase `mousedown`/`touchstart` vertical splitter resizing (double-click to reset) + horizontal Dual-Scope plot splitter (`#plot-h-splitter`), and collapse-to-36 px rail — persisted in `localStorage` (`sp-wb-order`, `sp-wb-widths`, `sp-wb-collapsed`, `sp-dual-ratio`).
  - **CAD Pane (`.wb-cad`):** Edge-to-edge `16 × 16 px` dot-grid canvas with tactile `Gaps`/`Screws` toggle switches, layout reset, and crisp bottom switcher (`Front Baffle` / `3D & Sections` — balanced 2-column grid for Isometric 3D, Side Section, and Top Section). Both **round pipes** and **rectangular slot ports** are directly clickable on the front baffle SVG.
  - **Acoustic Analyzer Pane (`.wb-analyzer`):** Maximized vertical plot stack defaulting to **2× Dual-Scope** (top ~58% pinned On-Axis Sound Response + bottom ~42% live coupled Limit Scope: `Port` / `Xmax` / `Imp` / `Max SPL` / `Box F3` / `Delay` / `Diff` / `Off-axis`), toggleable to **1× Single-Scope**. Includes a compact 34 px telemetry/action bar, quiet `N notes` popover, docked 1-line bottom delta/Undo status bar (collapses to `0 px` when idle; never floats over curves), per-driver `S` (Solo) / `M` (Mute) / `Ø` (Polarity) chips, live Test Power scrubber, `Pin A/B` ghost reference, and **draggable `f_wm` / `f_mt` / physically-clamped `fb` tuning handles** overlaid directly on Plotly.
  - **Contextual Inspector Pane (`.wb-inspector`):** Independently scrollable right rail with always-accessible **Bass Port** card (works for Front, Bottom, Rear, or Sealed) opening the **Selected · Bass Port** editor (`Round pipe` / `Flared kit` / `Rect slot` / `Sealed`, placement `Front`/`Bottom`/`Rear`, quick diameter presets `Auto / 50 / 70 / 90 / 110 / 125 mm`, custom exact `Inner Ø` / `Count` / `Slot width` / `fb`, 1-click **Auto-fit inside box**, and inline `/api/port/options` comparison), active driver cards, design goals / subwoofer controls, and collapsible advanced tuning.
- **Step 3 Build & Export — Passive Crossover PCB & Plywood Studio (`#step-build`):**
  - Displays **Universal Multi-Pitch 2 oz Copper PCB** (pure white vector silkscreen strictly clear of pads/holes, separate `Drill_PTH.xln`/`Drill_NPTH.xln`, stitching vias, IPC-2221 ampacity audit, KiCad `.kicad_pcb`) side-by-side with **1:1 Plywood / MDF Board** (`1:1 SVG`, `CNC DXF`), auto-sized to fit inside the cabinet back/side wall with a **`1 Board` | `Per Driver`** toggle and unified component refs (`W-L1`, `M-C1`, `T-L1`).

---

## 2. Calibrated Color Token Sheet (Balanced Dark + Low-Glare Light)

Both themes are deliberately calibrated away from harsh extremes:
- **Dark mode** uses a comfortable charcoal-graphite ladder (`L ≈ 11%–22%`), avoiding pitch-black voids.
- **Light mode** uses a calm matte cool-stone architectural ladder (`L ≈ 84%–95%`), avoiding glaring `#ffffff` walls.

### Neutral Surface Ladder & Chrome

| Token | Dark (`[data-theme="dark"]`) | Light (`[data-theme="light"]`) | Role |
|---|---|---|---|
| `--bg` | `#181c23` | `#dde2e8` | Primary canvas & CAD dot-grid backdrop |
| `--surface` | `#20252f` | `#e8ecf1` | Top bar, docked inspector, filmstrip, modals |
| `--surface-2` | `#272d39` | `#f1f4f7` | Elevated cards, driver rows, buttons |
| `--surface-3` | `#303847` | `#d5dce4` | Hover states, active segmented thumbs |
| `--well` | `#14181f` | `#cfd7e0` | Recessed inputs, toggle tracks, segmented wells |
| `--hud` | `rgba(32, 37, 47, 0.90)` | `rgba(232, 236, 241, 0.92)` | Translucent floating CAD HUD pills |
| `--line` / `--line-strong` | `rgba(255,255,255,0.09)` / `0.17` | `rgba(15,23,42,0.11)` / `0.21` | Hairlines & interactive borders |
| `--grid-dot` | `rgba(255,255,255,0.11)` | `rgba(15,23,42,0.15)` | 16 px CAD canvas dot-grid |
| `--ink` / `--ink-2` / `--ink-3` | `#e8edf5` / `#a5b1c2` / `#717e92` | `#18202c` / `#4b586a` / `#707e92` | 3-tier ink hierarchy |

### Semantic Accents & Acoustic Channels

Accents are strictly separated: **Brand Action (`--acc`)** never collides with **Selection/Links (`--acc-2`)**, **Woofer (`--w`)**, or **Fault (`--bad`)**.

| Token | Dark | Light | Role |
|---|---|---|---|
| `--acc` / `--acc-ink` | `#e59326` / `#14171d` | `#c46812` / `#ffffff` | Primary CTA, active step/tab accent, CAD selection ring |
| `--acc-2` | `#4aa8f0` | `#1269b0` | Links, focus rings, toggle switches, contextual selection highlight |
| `--ok` | `#38c98a` | `#137a4e` | Pass / in-stock / `±2 dB` target tolerance band |
| `--warn` | `#ee8c3e` | `#b45309` | Caution / thermal limit / tight clearance web |
| `--bad` | `#f06565` | `#c22e2e` | Fault / port chuffing / low impedance / baffle overlap |
| `--sum` | `#f2be4c` | `#18202c` | **Hero** summed frequency-response curve (`2.8 px`) |
| `--w` / `--m` / `--t` / `--p` | `#5ba4f5` / `#38c98a` / `#f27488` / `#b985f5` | `#1f64c2` / `#137a4e` / `#c82b47` / `#7439c8` | Woofer / Midrange / Tweeter / Bass Port channels |
| `--bem` | `#34d1e2` | `#0c7c94` | 3D BEM acoustic verification overlay |

### CAD & Blueprint Material Tokens

All SVGs (`app/static/js/svg.js`) and Plotly charts (`app/static/js/charts.js`) resolve live tokens via `themeTokens()` in `app/static/js/state.js` so switching Dark ↔ Light immediately re-renders every baffle, section, isometric 3D cutaway, wiring schematic, CNC panel blueprint, and acoustic chart with zero hardcoded light hexes.

---

## 3. Interaction & Ergonomics Guardrails

1. **Theme Persistence:** Stored in `localStorage` (`sp-theme`, default `'dark'`), applied via `document.documentElement.dataset.theme`, with `color-scheme` and thin theme-matched scrollbars (`scrollbar-width: thin`).
2. **De-noised Severity System:** Routine states (`up to date`, `XO tuned`, `Ready`) use a quiet 6 px indicator dot; saturated `--warn` / `--bad` fills appear only on real acoustic or mechanical issues.
3. **Tactile Controls:** Binary options use `.toggle-chk` pill switches; `<select>` elements use custom CSS chevrons; `[hidden] { display: none !important; }` is enforced globally.
4. **No Raw Control Unicode:** Navigation, theme, undo, reset, download, and close actions use crisp inline SVGs; never bake `"✓ "` pseudo-elements into segmented buttons.
5. **Responsive & Print Safety:** Zero horizontal overflow (`scrollWidth <= innerWidth`) across desktop and mobile viewports; `@media print` switches Step 3 Build & Export to clean white-paper print output.
