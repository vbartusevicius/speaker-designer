<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-banner-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/readme-banner-light.svg">
    <img alt="Speaker Designer — Enclosure CAD, Dual-Scope Acoustics, Crossover PCB, and CNC" src="docs/assets/readme-banner-light.svg" width="100%">
  </picture>
</h1>

<p align="center">
  <strong>Design a real loudspeaker in your browser: cabinet, crossover, cutting files, and parts list.</strong><br>
  <sub>For DIY builders · 2-way, 3-way, and subwoofers · passive or DSP · runs on your own computer</sub>
</p>

<p align="center">
  <a href="https://github.com/vbartusevicius/speaker-designer/actions/workflows/ci-release.yml"><img src="https://github.com/vbartusevicius/speaker-designer/actions/workflows/ci-release.yml/badge.svg" alt="CI, Docker Hub &amp; Release"></a>
  <a href="https://hub.docker.com/r/valentas/speaker-designer"><img src="https://img.shields.io/badge/docker-valentas%2Fspeaker--designer-4aa8f0?logo=docker&amp;logoColor=white" alt="Docker Hub image: valentas/speaker-designer"></a>
  <img src="https://img.shields.io/badge/python-3.12-38c98a" alt="Python 3.12">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-e59326" alt="License: MIT"></a>
</p>

<p align="center">
  <a href="#start-it">Start it</a> ·
  <a href="#find-your-answer">Find your answer</a> ·
  <a href="#what-you-get">What you get</a> ·
  <a href="#limits-to-know-before-you-build">Limits</a> ·
  <a href="docs/troubleshooting.md">Troubleshooting</a> ·
  <a href="docs/api.md">API</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/design.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/design-light.png">
    <img alt="Design step: a 3-way tower on the left, its frequency response and off-axis curves in the middle, chosen drivers and design goals on the right" src="docs/screenshots/design-light.png" width="100%">
  </picture>
  <br>
  <sub>Drag a driver or a crossover point and the sound, the box and the parts list change with it.</sub>
</p>

## Start it

You need [Docker](https://docs.docker.com/get-docker/). Your own drivers and measurements are kept in the `userdata` folder.

**Quick start** (Intel, AMD and ARM computers, including Apple Silicon Macs)

```bash
docker run --rm -p 8000:8000 -v "$PWD/userdata:/srv/userdata" valentas/speaker-designer:latest
```

**To change the code, or to use the newest code:** build it from source.

```bash
git clone https://github.com/vbartusevicius/speaker-designer.git
cd speaker-designer
docker compose up -d --build
```

Open **http://localhost:8000**, pick **Bookshelf**, and press **Open CAD Workbench**. You should see a speaker and its frequency curve. If not, see [Troubleshooting](docs/troubleshooting.md).

## Find your answer

| I want to… | Go to |
|---|---|
| Fix an error or a page that does not open | [Troubleshooting](docs/troubleshooting.md) |
| Design my first speaker, step by step | [Design a speaker](docs/how-to.md#design-a-speaker) |
| Know what to buy first | [Buy parts in a safe order](docs/how-to.md#buy-parts-in-a-safe-order) |
| Load my crossover into miniDSP, CamillaDSP, Equalizer APO or Hypex | [Load the crossover into a DSP](docs/how-to.md#load-the-crossover-into-a-dsp) |
| Use my own driver or measurements | [Use your own measurements](docs/how-to.md#use-your-own-measurements) |
| Cut the wood or order CNC parts | [Cut the panels](docs/how-to.md#cut-the-panels) |
| Know how far to trust the result | [Accuracy](docs/how-it-works.md#accuracy) |
| Put it on a public server | [Host it publicly](docs/hosting.md#host-it-publicly) |
| Change settings, move or back up my data | [Hosting](docs/hosting.md) |
| Call it from a script | [API](docs/api.md) |
| Change the code | [Contributing](CONTRIBUTING.md) |

## What you get

| Step | You do | You get |
|---|---|---|
| **1. Start** | Pick a template or enter your space | Usable air volume and the deepest bass it allows |
| **2. Design** | Drag drivers, port and crossover points | Live sound, cone movement, port noise and impedance |
| **3. Build** | Download the files | Shopping list, wiring, DSP files, circuit board, cutting files |

**Less common features**

- **Off-axis sound:** how it sounds beside your seat and in the room, not only straight ahead.
- **Build spread:** how much normal driver and part differences change the result.
- **Measurement check:** finds common mistakes in uploaded measurement files.
- **Circuit board:** exported only after a check finds no short circuits and no open connections.
- **3D check:** an independent, slower calculation of the cabinet's effect on the sound.

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/start.png" alt="Start step with five templates, cabinet size, usable volume and deepest bass"><br><sub><b>Start:</b> what your space allows</sub></td>
    <td width="50%"><img src="docs/screenshots/build.png" alt="Shopping list grouped in buying order: drivers, wood, DSP, crossover parts"><br><sub><b>Build:</b> shopping list in buying order</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/dsp.png" alt="DSP settings table with high-pass, low-pass, gain and polarity per driver, and a download button"><br><sub><b>Active:</b> DSP settings and files</sub></td>
    <td width="50%"><img src="docs/screenshots/crossover-board.png" alt="Passive crossover shown as a circuit board and as a plywood board"><br><sub><b>Passive:</b> circuit board or plywood board</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/sheets.png" alt="All cabinet panels placed on a standard wood sheet"><br><sub><b>Wood:</b> panels placed on standard sheets</sub></td>
    <td width="50%"><img src="docs/screenshots/catalog.png" alt="Driver catalog with size, price, stock and a replace button"><br><sub><b>Drivers:</b> search, compare, replace</sub></td>
  </tr>
</table>

## Limits to know before you build

> [!IMPORTANT]
> Results are simulations. Buy the drivers first and measure them before you cut wood. Order passive crossover parts last, after measuring in the finished cabinet.

- **Driver sizes:** some are estimates, marked "Estimated — verify before CNC". Check the real part.
- **Prices:** the catalog has 1,300+ drivers and 550+ shop links, but only 21 drivers have a saved price. The **Recommended** list uses only those.
- **Shops:** links and shipping costs cover one shop, SoundImports (Netherlands), and EU countries.
- **Not supported:** horns, transmission lines, passive radiators and bandpass boxes.

More detail: [How it works](docs/how-it-works.md).

## Get help or contribute

- **Question or bug:** open a [GitHub issue](https://github.com/vbartusevicius/speaker-designer/issues). Attach your project file (**Save** button) so that others can see the same design, plus any driver of your own that it uses.
- **Code:** start with [CONTRIBUTING.md](CONTRIBUTING.md).
- **Licence:** [MIT](LICENSE). Most driver data comes from `driver-base`, under CC BY 4.0.
