# Contributing

Bug reports, new shops, better physics and clearer docs are all welcome.

- [Report a bug](#report-a-bug)
- [Set up the code](#set-up-the-code)
- [Run the checks](#run-the-checks)
- [Find the file to change](#find-the-file-to-change)
- [Add a shop, export format or speaker type](#add-a-shop-export-format-or-speaker-type)
- [Change the docs](#change-the-docs)
- [How a release is made](#how-a-release-is-made)

## Report a bug

Look in [Troubleshooting](docs/troubleshooting.md) first. Then open an [issue](https://github.com/vbartusevicius/speaker-designer/issues) and attach your project file (**Save** button).

## Set up the code

**With Docker** (nothing else to install)

```bash
docker compose up -d --build
```

The code is copied into the image, so repeat this command after a change.

**With Python 3.12** (reloads when you save a Python file)

```bash
python3.12 -m venv .venv
.venv/bin/pip install poetry==2.5.1
.venv/bin/poetry install
.venv/bin/uvicorn app.main:app --reload
```

Open `http://localhost:8000`. The crossover check also needs `ngspice` (`brew install ngspice` or `apt install ngspice`).

The frontend has no build step. With the Python setup, edit `app/static/` and reload the page.

## Run the checks

| Check | With Docker | With Python |
|---|---|---|
| Tests, 2 to 3 minutes | `docker compose exec speaker-calc pytest -q` | `.venv/bin/pytest -q` |
| Types | `docker compose exec speaker-calc mypy app` | `.venv/bin/mypy app` |
| Docs | `python3 scripts/check_docs.py` | `python3 scripts/check_docs.py` |

While you work, run one file by adding its name, for example `.venv/bin/pytest -q tests/test_physics.py`.

Every pull request runs all three. If you change a screen, also check that the browser console shows no errors and that nothing is wider than a phone.

## Find the file to change

| To change | Look in |
|---|---|
| Box, port, crossover or edge calculations | `app/physics/` |
| How a whole speaker is simulated | `app/design/system.py`; subwoofer: `sub.py` |
| Tuning and driver suggestions | `app/design/tuner.py`, `optimizer.py` |
| DSP files | `app/design/dsp.py` |
| Panels, DXF, project ZIP | `app/design/export.py`; sheet layout: `sheets.py` |
| Crossover board | `app/design/xoboard.py`, `pcb_router.py` |
| Measurements and their checks | `app/design/measurements.py` |
| Driver data and shop prices | `app/design/drivers_db.py`, `catalog.py`, `app/data/` |
| API routes and request checks | `app/main.py`, `app/schemas.py` |
| Pages and charts | `app/static/js/`: `start.js`, `design.js`, `build.js`, `charts.js` |
| Colours and layout rules | [Design system](docs/design/ui-ux-brand-system.md), `app/static/style.css` |

[AGENTS.md](AGENTS.md) has the detailed rules for units, safety checks and data files. It is written for coding agents but helps people too.

## Add a shop, export format or speaker type

| To add | Write | Register it with |
|---|---|---|
| Shop | A class with `name`, `matches()` and `parse()` in `app/design/catalog.py` | `register_price_provider()` |
| Export format | A function that returns the file, wrapped in `ExportSpec`, in `app/design/export.py` | `register_exporter()` |
| Speaker type | A class with `kind`, `simulate()` and `reverse()` in `app/design/systems.py` | `register_system()` |

A new shop also needs drivers whose `shop.url` points to it. The delivered-cost estimate supports one shop only (`app/design/landed.py`).

Copy the nearest example in the same file and add a test. People build from exported files, so the test must read the file back and compare it with the design.

## Change the docs

- **One page, one job:** tasks in [how-to](docs/how-to.md), errors in [troubleshooting](docs/troubleshooting.md), facts in [API](docs/api.md) and [hosting](docs/hosting.md), background in [how it works](docs/how-it-works.md).
- **Headings** start with the words a reader looks for.
- **New setting, route or error message:** add its line in the same change. `scripts/check_docs.py` fails if a setting or route is missing.
- **Changed screen:** replace the picture in `docs/screenshots/` (1440 × 900 pixels).
- **Claude Code users:** ask for the `docs-reviewer` agent.

## How a release is made

A push to `main` starts `.github/workflows/ci-release.yml`. It refreshes the driver catalog, runs the checks, publishes the Docker image as `latest` and with a date tag, and attaches `drivers.json` to a GitHub release.

It needs the repository secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.
