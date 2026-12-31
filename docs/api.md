# API

The browser app uses this API, and you can too. No key is needed. A list you can try out is at `http://localhost:8000/docs` while the app runs.

- [Simulate a design](#simulate-a-design)
- [Download a file](#download-a-file)
- [Rules](#rules)
- [All routes](#all-routes)

> [!NOTE]
> The API can change between versions. Pin a [dated image](hosting.md#update-to-a-new-version) if you build on it.

## Simulate a design

Send only what differs from the default design:

```bash
curl -s localhost:8000/api/simulate \
  -H 'Content-Type: application/json' \
  -d '{"cabinet": {"mode": "free", "outer_w": 280, "outer_h": 900, "outer_d": 340}}'
```

The answer holds:

| Field | Content |
|---|---|
| `metrics` | Main results, for example `woofer_f3_hz` and `deviation_db` |
| `curves` | Frequencies in `f`, and one list per curve |
| `warnings` | Problems to solve before you build |
| `design` | The complete design with every automatic choice filled in |
| `dsp` | Filter settings per output (active designs) |

See every field you can set: `curl -s localhost:8000/api/defaults`.

## Download a file

```bash
curl -s localhost:8000/api/export/zip \
  -H 'Content-Type: application/json' \
  -d '{}' -o speaker_project.zip
```

| Format | You get | Works for |
|---|---|---|
| `zip` | The whole project | All |
| `dxf` | All panels, or one with `?part=` | All |
| `svg` | One panel: the left front, or another with `?part=` | All |
| `cutlist`, `build`, `cnc_note` | Cut list, build sheet, CNC order note | All |
| `dsp` | DSP files | Active designs, subwoofers |
| `xo_gerber_zip`, `xo_kicad_pcb` | Circuit board | Passive designs |
| `xo_board_svg`, `xo_board_dxf` | Plywood board | Passive designs |

- **Panel names** for `part` come from `POST /api/export/parts`, for example `?part=Front%20baffle%20LEFT`.
- **Passive design:** send `{"crossover": {"mode": "passive"}}`. The default is active.
- **Board formats** also take `?split=auto`, `single` or `per_driver`.

## Rules

- **Units:** sizes in mm, volumes in litres, frequencies in Hz.
- **Baffle positions:** measured from the bottom left corner of the left speaker, seen from the front.
- **Errors:** `400` wrong input or unknown driver, `403` read-only server, `404` not found, `422` missing or wrong field, `429` 3D check busy. The reason is in `detail`.
- **Subwoofer:** set `"system": "sub"` in the design.

## All routes

"Design" means the same body as in [Simulate a design](#simulate-a-design). 🔒 marks routes that [read-only mode](hosting.md#host-it-publicly) blocks.

### Simulate and tune

| Route | Body | Does |
|---|---|---|
| `POST /api/simulate` | Design | Full simulation |
| `POST /api/tune` | Design | Tunes the crossover |
| `POST /api/maximize` | Design | Tunes positions, port and crossover. Takes several seconds. |
| `POST /api/confidence` | Design | Range from driver and part differences |
| `POST /api/offaxis` | Design | Sound beside the seat and in the room |
| `POST /api/spice` | Design | Checks a passive crossover with ngspice |
| `POST /api/bem/start` | Design | Starts the 3D check, returns its `id` |
| `GET /api/bem/{jid}` | – | Progress and result of the 3D check |
| `POST /api/sub/simulate` | Subwoofer design | Subwoofer simulation |

### Find a starting point

| Route | Body | Does |
|---|---|---|
| `GET /api/defaults` | – | Default design and cabinet |
| `POST /api/potential` | `{"cabinet": {…}}` with its sizes | What a cabinet size allows |
| `POST /api/optimize` | `{"cabinet": {…}, "budget_eur_pair": 600}` | Best driver sets for a cabinet and budget |
| `POST /api/reverse` | `{"woofer": "<id>", "tweeter": "<id>"}` | Cabinet for chosen drivers |
| `POST /api/sub/reverse` | `{"woofer": "<id>"}` | Cabinet for a subwoofer driver |

### Cabinet, port and board

| Route | Body | Does |
|---|---|---|
| `POST /api/cabinet` | Cabinet | Inside sizes and volume |
| `POST /api/layout/check` | `{"design": {…}}`, the `design` that `/api/simulate` returned | Checks driver positions |
| `POST /api/port/options` | Design | Compares ports |
| `POST /api/xo/board` | Design | Passive crossover board |
| `POST /api/sheets` | `{"design": {…}, "sheet_w": 2440, "sheet_h": 1220, "kerf": 4}` | Places panels on wood sheets |
| `POST /api/export/parts` | Design | Panel list as JSON |
| `POST /api/export/{fmt}` | Design | [One file](#download-a-file) |

### Drivers, measurements and prices

| Route | Body | Does |
|---|---|---|
| `GET /api/drivers` | – | All drivers |
| `POST /api/drivers` 🔒 | Driver | Adds your own driver |
| `DELETE /api/drivers/{driver_id}` 🔒 | – | Deletes your own driver |
| `GET /api/drivers/{driver_id}/replacements` | – | Similar drivers |
| `GET /api/drivers/{driver_id}/measurements` | – | Uploaded files and their check |
| `POST /api/drivers/{driver_id}/measurements/{kind}` 🔒 | `{"text": "<file content>"}` | Uploads a file. `kind` is `frd` or `zma`. |
| `DELETE /api/drivers/{driver_id}/measurements/{kind}` 🔒 | – | Deletes a file |
| `GET /api/driver-base/search` | `?q=` | Searches the catalog |
| `POST /api/driver-base/import` 🔒 | `{"id": "<id>"}` | Saves a catalog driver with its shop price |
| `GET /api/catalog/price` | `?url=` | Price of one catalog driver |
| `POST /api/drivers/fetch-prices` 🔒 | `{"ids": []}` | Refreshes prices |
| `POST /api/landed-cost` | `{"<id>": 2}` | Cost with VAT and shipping per country |

### Server

| Route | Does |
|---|---|
| `GET /api/health` | `{"ok": true}` when the app runs |
| `GET /api/config` | Whether the server is read-only |
