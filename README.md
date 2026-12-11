<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-banner-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/readme-banner-light.svg">
    <img alt="Speaker Designer — Enclosure CAD, Dual-Scope Acoustics, Crossover PCB, and CNC" src="docs/assets/readme-banner-light.svg" width="100%">
  </picture>
</h1>

<p align="center">
  <strong>Design a real loudspeaker — enclosure, crossover, CNC files, and EU parts list.</strong><br>
  <sub>For DIY builders and acoustic engineers · 2-way, 3-way, and subwoofers · metric (<code>mm</code>, <code>L</code>, <code>Hz</code>, <code>dB</code>, <code>€</code>) · offline-first</sub>
</p>

<p align="center">
  <a href="https://github.com/vbartusevicius/speaker-designer/actions/workflows/ci-release.yml"><img src="https://github.com/vbartusevicius/speaker-designer/actions/workflows/ci-release.yml/badge.svg" alt="CI, Docker Hub &amp; Release"></a>
  <a href="https://hub.docker.com/r/valentas/speaker-designer"><img src="https://img.shields.io/badge/docker-valentas%2Fspeaker--designer-4aa8f0?logo=docker&amp;logoColor=white" alt="Docker Hub image: valentas/speaker-designer"></a>
  <img src="https://img.shields.io/badge/python-3.12-38c98a" alt="Python 3.12">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-e59326" alt="License: MIT"></a>
</p>

<p align="center">
  <a href="#try-it-in-60-seconds">Try in 60s</a> ·
  <a href="#why-speaker-designer">Why It Exists</a> ·
  <a href="#the-3-step-workflow">3-Step Tour</a> ·
  <a href="#driver-catalog">Driver Catalog</a> ·
  <a href="#how-it-works">How It Works</a> ·
  <a href="#developer--hosting-docs">Develop &amp; Host</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/design.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/design-light.png">
    <img alt="Speaker Designer CAD Workbench showing front baffle layout, 2x Dual-Scope SPL and port velocity plots with draggable fb and crossover handles, and contextual Bass Port inspector" src="docs/screenshots/design-light.png" width="100%">
  </picture>
  <br>
  <sub><em>Step 2 CAD Workbench (Dark &amp; Low-Glare Light) — drag drivers on the baffle, drag <code>fb</code> / <code>f_wm</code> / <code>f_mt</code> handles on live Dual-Scope plots, and tune ports in one place.</em></sub>
</p>

---

## Try It in 60 Seconds

Run the published Docker image (tagged `YYYY.MM.DD.HHMM` and `latest`):

```bash
docker run --rm -p 8000:8000 valentas/speaker-designer:latest
```

Open **`http://localhost:8000`**, pick **Floorstander**, **Bookshelf**, or **Subwoofer**, and click **Open CAD Workbench** — your live baffle CAD and acoustic scopes load immediately with zero external CDN dependencies.

<details>
<summary><strong>Build from source &amp; run tests with Docker Compose</strong></summary>

```bash
docker compose up -d --build          # open http://localhost:8000
docker compose exec speaker-calc pytest -q
```

</details>

---

## Why Speaker Designer

| Common DIY friction | What Speaker Designer does instead |
|---|---|
| **Disconnected tools** — box calculators, crossover spreadsheets, and CAD drawings drift out of sync. | **Coupled CAD + acoustics** — drag drivers on the baffle or tune `fb` / `f_wm` / `f_mt` handles directly on the plots; SPL, port air speed, Xmax, and impedance update together. |
| **Unbuyable driver databases** — vintage or out-of-stock parts break builds halfway through. | **1,312 real drivers, 559 EU shop links** — live SoundImports / Audiophonics EUR prices and stock checks, plus ranked mechanical + acoustic drop-in replacements. |
| **Simulations without build files** — translating curves into wood cuts and circuit boards is error-prone. | **Workshop-ready build pack** — `ngspice`-checked E12/E24 crossovers, 2 oz Gerber/KiCad PCBs, 1:1 plywood templates, layered CNC DXF panels, and a pair BOM. |

---

## The 3-Step Workflow

### 1. Start — Space, Preset, or Drivers

Pick a starting template (**Bookshelf**, **Floorstander**, **Built-in space**, **Subwoofer**, or **From drivers**) and inspect usable air volume, deepest ported/sealed bass reach, and compatible drivers before placing a single cutout.

### 2. Design — Movable 3-Pane CAD Workbench

- **Customizable workspace (Dark + Low-Glare Light):** Reorder `CAD`, `Acoustics`, and `Inspector` panes via drag-and-drop, resize column widths and the `2× Dual-Scope` vertical split, or collapse any pane to a slim rail.
- **Direct manipulation & live scopes:** Drag or arrow-nudge drivers on the baffle; drag `⇔ f_wm`, `⇔ f_mt`, and physically clamped `⇔ fb` handles directly on the frequency plots; solo/mute/invert (`S` / `M` / `Ø`) individual drivers, scrub test power (`5–200 W`), and **Pin A/B** ghost curves.
- **First-class bass port & coupled optimizer:** Click any front round/slot port or the Inspector **Bass Port** card (Front, Bottom, Rear, or Sealed) to change port geometry, pick standard diameters (`Auto / 50 / 70 / 90 / 110 / 125 mm` or custom), auto-fit inside the box, or compare options. **Optimize** tunes layout (including off-center column shifts), port, and crossover together; **BEM** runs an on-demand 3D boundary-element check.

### 3. Build & Export — Four Manufacturing Tabs

- **Shopping list:** Complete pair BOM with EU shop links, stock badges, and cost totals.
- **Wiring & crossover studio:** Unified `W-L1` / `M-C1` / `T-L1` schematic, `ngspice` verification with real E12/E24 parts and vented/sealed RLC loads, plus side-by-side **Universal Multi-Pitch 2 oz Copper PCB** (`Drill_PTH.xln`, `Drill_NPTH.xln`, vector `F_SilkS.gto`, KiCad `.kicad_pcb`) and **1:1 Plywood SVG/DXF** in `1 Board` or `Per Driver` mode.
- **CNC & panels:** Layered panel DXF, 1:1 SVG cutting templates, and cut-list CSV.
- **Checklist & summary:** 3D damping view, build verification checks, and one-click project ZIP export.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/start.png" alt="Step 1 Start screen with five cabinet presets, dimensions, and usable volume and bass reach preview"><br>
      <sub><strong>Step 1 · Start</strong> — Presets, cabinet volume &amp; deepest bass reach</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/build.png" alt="Step 3 Build and export view displaying complete 3-way passive crossover schematic and Download project ZIP button"><br>
      <sub><strong>Step 3 · Build &amp; Export</strong> — Schematic, PCB/plywood studio &amp; CNC files</sub>
    </td>
  </tr>
</table>

---

## Driver Catalog

- **1,312 normalized drivers** from `driver-base` (CC BY 4.0) with full Thiele-Small and physical frame parameters.
- **559 EU shop links** (SoundImports NL / Audiophonics) including **21 curated EU-priced defaults**, live **Fetch EU prices** / **Check €** stock lookup, and custom driver or FRD/ZMA measurement upload.
- **Drop-in replacements:** One click ranks mechanical cutout + acoustic compatibility matches whenever a driver is out of stock.

<p align="center">
  <img src="docs/screenshots/catalog.png" alt="Drivers catalog modal showing 1,312 drivers, 559 EU shop links, live EUR prices, stock indicators, and Replace buttons" width="840">
</p>

---

## How It Works

```mermaid
flowchart LR
    A["1. Space & Goals<br/>volume · bass reach · budget"] --> B["2. Driver Catalog<br/>1,312 T/S · 559 EU links"]
    B --> C["3. Coupled Solver<br/>baffle · port · crossover"]
    C --> D["4. Verification<br/>3D BEM · ngspice E12/E24"]
    D --> E["5. Build Pack<br/>DXF · 1:1 SVG · Gerber/KiCad · BOM"]
```

1. **Model the cabinet & drivers:** Thiele-Small alignments, Helmholtz port geometry, and baffle edge diffraction run continuously as you move drivers or resize walls.
2. **Co-optimize & verify:** Auto-tune passive or active crossovers with real E12/E24 components, validate electrical transfer in `ngspice`, and optionally check cabinet radiation up to 1.2 kHz via 3D `bempp-cl`.
3. **Export manufacturing artifacts:** Generate matched CNC panel DXFs, 1:1 drill/cut templates, crossover PCB Gerbers / KiCad files, and a shopping list from the exact same model.

### Physics & Verification Engines

| Engine | Licence | Purpose |
|---|---|---|
| **Internal acoustic solver** (`app/physics/`) | MIT | T/S alignments (sealed `Qtc`, `QB3`, numerical vented sweep), Helmholtz ports, first-order edge diffraction, passive/active crossovers, complex summation |
| **bempp-cl** (`app/design/bem.py`) | MIT | On-demand 3D Burton-Miller BEM cabinet verification up to 1.2 kHz (1 job at a time per server) |
| **ngspice** (`app/design/spice.py`) | BSD | Passive crossover AC verification using buyable E12/E24 BOM parts + vented Helmholtz / sealed RLC driver loads, plus downloadable `.cir` netlist |
| **driver-base** (`app/data/drivers.json`) | CC BY 4.0 | Normalized manufacturer T/S & physical driver parameters |

> [!IMPORTANT]
> **Simulation & CNC Verification Scope:** Acoustic simulations are small-signal and anechoic (real in-room bass output will be stronger). Any driver frame dimensions flagged *"Estimated — verify before CNC"* must be checked against the manufacturer's mechanical drawing before cutting panels.

---

## Developer & Hosting Docs

<details>
<summary><strong>Syncing drivers, live EU prices &amp; CI/CD releases</strong></summary>

- **In the UI:** Open **Drivers → Fetch EU prices** to refresh live EUR prices & stock from SoundImports JSON-LD / Audiophonics microdata (cached in `userdata/price_cache.json`), or click **Check €** on any individual driver card.
- **Via CLI (or inside Docker):**
  ```bash
  python scripts/sync_drivers.py             # update app/data/drivers.json from driver-base + SoundImports sitemap
  python scripts/sync_drivers.py --prices    # also refresh live EUR prices & stock for curated drivers
  ```
- **GitHub CI/CD (`.github/workflows/ci-release.yml`):** Syncs `app/data/drivers.json`, runs `mypy app` + `pytest -q` inside the Poetry Docker image (`DEV=1`), publishes `valentas/speaker-designer:<YYYY.MM.DD.HHMM>` + `:latest` to Docker Hub (requires `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` secrets), and attaches `drivers.json` to the GitHub Release.

</details>

<details>
<summary><strong>Local development (Python 3.12 + Poetry)</strong></summary>

```bash
python3.12 -m venv .venv
.venv/bin/pip install poetry==2.5.1
.venv/bin/poetry install
.venv/bin/pytest -q
```

</details>

<details>
<summary><strong>Public read-only hosting (<code>READ_ONLY=1</code>)</strong></summary>

```bash
READ_ONLY=1 docker compose up -d
```

- Projects stay in the visitor's browser (`localStorage` + JSON Save/Open); no user data is stored on the server.
- `READ_ONLY=1` disables mutating driver, batch-price, and measurement endpoints for shared public instances.

</details>

<details>
<summary><strong>Repository structure</strong></summary>

| Path | Role |
|---|---|
| `app/physics/` | Thiele-Small alignments, enclosure/port physics, baffle diffraction, passive/active crossovers |
| `app/design/` | Coupled optimizer, crossover tuner, 3D BEM (`bempp-cl`), `ngspice`, PCB/plywood studio (`xoboard.py`), DXF/SVG exporters, driver catalog & price providers |
| `app/static/js/` | Zero-CDN vanilla ES module CAD Workbench, Plotly Dual-Scope charts, and Build/Export studio |
| `app/data/drivers.json` | Unified driver catalog (1,312 drivers, curated EU defaults + `driver-base` CC BY 4.0) |
| `scripts/sync_drivers.py` | CLI to refresh `drivers.json` and live EU shop prices/stock |
| `docs/design/` | UI/UX & calibrated Dark/Light brand token specification ([ui-ux-brand-system.md](docs/design/ui-ux-brand-system.md)) |
| `tests/` | `pytest` physics, API, and crossover PCB/board test suites |

</details>

---

## License & Contributing

MIT — see [LICENSE](LICENSE). Bundled `driver-base` catalog data in `app/data/drivers.json` is licensed under CC BY 4.0.

Bug reports, new EU shop providers, and acoustic improvements are welcome via [GitHub Issues](https://github.com/vbartusevicius/speaker-designer/issues) and pull requests. Prebuilt catalog snapshots are published on [GitHub Releases](https://github.com/vbartusevicius/speaker-designer/releases).
