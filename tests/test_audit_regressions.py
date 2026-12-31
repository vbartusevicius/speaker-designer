"""One regression test per defect found in the December 2026 audit."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.design import bem, catalog, drivers_db
from app.design.files import write_text_atomic
from app.design.pcb_router import check_copper
from app.design.spice import equivalent, wired_together, z_equivalent
from app.design.system import simulate_design
from app.design.xoboard import layout_crossover_boards, universal_pcb_gerber_zip
from app.main import app
from app.physics.crossover import _part
from app.physics.enclosure import Box, simulate

c = TestClient(app)

BOOKSHELF = {"mode": "free", "outer_w": 240, "outer_h": 390, "outer_d": 300, "wall_t": 18, "baffle_t": 18}
TWO_WAY = {"woofer": {"id": "dayton-rs150-8", "count": 1}, "mid": None, "tweeter": {"id": "sb-sb26adc-c000-4"}}
TOWER = {"mode": "free", "outer_w": 280, "outer_h": 1200, "outer_d": 340, "wall_t": 18, "baffle_t": 18}
CUSTOM = {"id": "my-w", "brand": "Me", "model": "W1", "role": "woofer", "nominal_mm": 200, "price_eur": 10, "Re": 6, "Le_mH": 0.5,
          "Fs": 30, "Qms": 4, "Qes": 0.4, "Vas_L": 50, "Sd_cm2": 210, "sens_db": 88, "Z_nom": 8, "outer_d_mm": 220,
          "cutout_d_mm": 185, "depth_mm": 90}


def _parts(design: dict) -> dict[str, dict]:
    res = c.post("/api/export/parts", json=design)
    assert res.status_code == 200, res.text
    return {p["name"]: p for p in res.json()}


# ---- crossover PCB ---------------------------------------------------------------
@pytest.mark.parametrize("design", [
    {}, {"cabinet": BOOKSHELF, "drivers": TWO_WAY},
    {"cabinet": TOWER, "drivers": {"woofer": {"id": "dayton-rs225-8", "count": 2}}},
    {"crossover": {"f_wm": 160}}, {"crossover": {"zobel": False}},
], ids=["default", "bookshelf", "tower", "low-crossover", "no-zobel"])
def test_pcb_copper_has_no_shorts_and_no_open_nets(design):
    r = simulate_design({**design, "crossover": {**design.get("crossover", {}), "mode": "passive"}})
    for split in ("single", "per_driver"):
        for board in layout_crossover_boards(r, split)["boards"]:
            assert board["tracks"] and check_copper(board) == [], (split, board["name"])


def test_copper_check_finds_a_short_and_a_cut_net_and_blocks_the_export():
    r = simulate_design({"crossover": {"mode": "passive"}})
    board = layout_crossover_boards(r, "single")["boards"][0]
    a, b = board["terminals"][0], next(t for t in board["terminals"] if t["net"] != board["terminals"][0]["net"])
    shorted = copy.deepcopy(board)
    shorted["tracks"].append({"net": a["net"], "x1": a["x"], "y1": a["y"], "x2": b["x"], "y2": b["y"], "w": 3.5, "layer": "F.Cu"})
    assert any("too close" in p for p in check_copper(shorted))
    assert any("not fully connected" in p for p in check_copper({**board, "tracks": [], "vias": []}))
    with pytest.raises(ValueError, match="cannot be routed safely"):
        universal_pcb_gerber_zip({**board, "copper_problems": ["A is too close to B"]})


# ---- wood ------------------------------------------------------------------------
def test_free_standing_panels_reassemble_to_the_simulated_inside():
    design = {"cabinet": {**BOOKSHELF, "wall_t": 22}, "drivers": TWO_WAY}
    g, p = simulate_design(design)["geometry"], _parts(design)
    side, top, back, front = p["Side panel"], p["Top / bottom panel"], p["Back panel"], p["Front baffle LEFT"]
    assert back["t"] == 22
    assert side["w"] - back["t"] == pytest.approx(g["int_d"]) and top["h"] == side["w"]
    assert side["w"] + front["t"] == pytest.approx(g["outer_d"])
    assert top["w"] + 2 * side["t"] == pytest.approx(g["outer_w"]) and back["w"] == g["int_w"]


@pytest.mark.parametrize("back", ["replace_inside", "replace_outside", "solid"])
def test_rear_port_hole_lines_up_with_the_port(back):
    design = {"cabinet": {"back": back}, "box": {"type": "vented", "port": {"location": "rear"}}}
    r = simulate_design(design)
    g, port = r["geometry"], r["design"]["layout"]["positions"]["port"][0]
    panel = next(p for n, p in _parts(design).items() if n.startswith("Back "))
    hole = next(f for f in panel["features"] if f["label"] == "port1")
    from_right = g["open_x"] + g["int_w"] - port["x"]
    centred = (panel["w"] - g["int_w"]) / 2, (panel["h"] - g["int_h"]) / 2
    assert hole["y"] == pytest.approx(port["y"] - g["open_y"] + centred[1], abs=0.02)
    assert hole["x"] == pytest.approx(g["baffle_w"] - port["x"] - g["open_x"] + centred[0], abs=0.02)
    assert from_right > 0


@pytest.mark.parametrize("location", ["rear", "bottom"])
@pytest.mark.parametrize("url,system", [("/api/simulate", {}), ("/api/sub/simulate", {"system": "sub"})])
def test_slot_port_is_refused_where_it_cannot_be_cut(url, system, location):
    res = c.post(url, json={**system, "box": {"type": "vented", "port": {"shape": "slot", "location": location}}})
    assert res.status_code == 400 and "slot port" in res.json()["detail"]


@pytest.mark.parametrize("location,panel", [("bottom", "Bottom drilling template"), ("rear", "Back panel")])
def test_sub_port_always_gets_its_holes(location, panel):
    design = {"system": "sub", "box": {"type": "vented", "port": {"location": location}}}
    port = c.post("/api/sub/simulate", json=design).json()["port"]
    holes = [f for f in _parts(design)[panel]["features"] if f["op"] == "through"]
    assert port["shape"] == "round" and len(holes) == port["count"]


def test_sub_port_is_tuned_for_the_air_left_after_the_port():
    from app.physics.port import tuning_hz
    r = c.post("/api/sub/simulate", json={"box": {"type": "vented", "fb": 25.5}}).json()
    port, vols = r["port"], r["volumes"]
    fb = tuning_hz(vols["net_L"] * (1 + 0.2 * r["geometry"]["fill"]), port["area_cm2"], port["leff_mm"])
    assert fb == pytest.approx(25.5, abs=0.05)
    assert any(i["label"] == "Port tube" for i in vols["items"])


# ---- input and storage -----------------------------------------------------------
@pytest.mark.parametrize("bad", [{"cutout_d_mm": None}, {"Qms": 0}, {"Fs": -1}, {"Vas_L": None}, {"role": "horn"},
                                 {"id": 'x"><img src=x onerror=alert(1)>'}, {"shop": {"url": "javascript:alert(1)"}}])
def test_bad_custom_driver_is_refused_and_not_stored(bad, tmp_path, monkeypatch):
    store = tmp_path / "c.json"
    monkeypatch.setenv("CUSTOM_DRIVERS_PATH", str(store))
    res = c.post("/api/drivers", json={**CUSTOM, **bad})
    assert res.status_code == 400 and next(iter(bad)) in res.json()["detail"]
    assert not store.exists() and c.get("/api/drivers").status_code == 200


def test_price_check_only_fetches_catalog_shop_links(monkeypatch):
    asked: list[str] = []
    monkeypatch.setattr(catalog, "fetch_live_price", lambda url, force=False: asked.append(url) or {"price_eur": 1.0})
    assert c.get("/api/catalog/price", params={"url": "http://127.0.0.1:9911/internal"}).status_code == 400
    known = min(drivers_db.shop_urls())
    assert c.get("/api/catalog/price", params={"url": known}).status_code == 200 and asked == [known]


@pytest.mark.parametrize("design", [
    {"sim": {"points": 60000}}, {"cabinet": {"inner_w": 1e6}}, {"cabinet": {"inner_w": -5}},
    {"cabinet": {**BOOKSHELF, "outer_d": 30}}, {"drivers": {"woofer": {"id": "dayton-rs225-8", "count": 500}}},
    {"box": {"type": "vented", "port": {"count": 10000}}},
])
def test_oversized_requests_are_refused(design):
    assert c.post("/api/simulate", json=design).status_code == 400


def test_foreign_currency_is_not_stored_as_euro():
    html = '<script type="application/ld+json">{"@type":"Product","offers":{"price":"100","priceCurrency":"GBP"}}</script>'
    with pytest.raises(ValueError, match="GBP"):
        catalog.parse_shop_html("https://shop.example/x", html)


def test_failed_write_keeps_the_old_file(tmp_path, monkeypatch):
    target = tmp_path / "data.json"
    write_text_atomic(target, "old")

    def full_disk(self: Path, text: str) -> int:
        self.touch()
        raise OSError("disk full")
    monkeypatch.setattr(Path, "write_text", full_disk)
    with pytest.raises(OSError):
        write_text_atomic(target, "new")
    assert target.read_text() == "old" and [p.name for p in tmp_path.iterdir()] == ["data.json"]


def test_broken_price_cache_is_kept_aside(tmp_path):
    path = tmp_path / "prices.json"
    path.write_text('{"half')
    cache = catalog.PriceCache(lambda: path)
    cache.put("https://a", {"price_eur": 1})
    assert json.loads(path.read_text()) == {"https://a": {"price_eur": 1}}
    assert (tmp_path / "prices.json.broken").read_text() == '{"half'


def test_curated_price_sync_updates_the_file(tmp_path, monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import sync_drivers
    path = tmp_path / "drivers.json"
    path.write_text(json.dumps({"drivers": [{"curated": True, "price_eur": 1, "shop": {"url": "https://shop.example/x"}}]}))
    page = ('<script type="application/ld+json">{"@type":"Product","offers":{"price":"42.5","priceCurrency":"EUR",'
            '"availability":"InStock"}}</script>')
    monkeypatch.setattr(sync_drivers, "DRIVERS_PATH", path)
    monkeypatch.setattr(sync_drivers, "fetch_text", lambda url, timeout=0: page)
    assert sync_drivers.sync_curated_prices(delay=0) == (1, 0)
    assert json.loads(path.read_text())["drivers"][0]["price_eur"] == 42.5
    assert sync_drivers.electrical_q({"qts": 0.4, "qms": 4.0}) == pytest.approx(0.4444, abs=1e-3)


# ---- BEM -------------------------------------------------------------------------
def _bem_request(side_m: float = 0.3) -> dict:
    return {"box": {"w": side_m, "h": side_m, "d": side_m}, "freqs": [100.0]}


def test_only_one_bem_job_starts_and_old_jobs_are_dropped(monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(bem, "JOBS", {str(i): {"status": "done"} for i in range(50)})
    monkeypatch.setattr(bem, "solve", lambda req, progress: release.wait(10))
    outcomes: list[str] = []

    def start() -> None:
        try:
            bem.start(_bem_request())
            outcomes.append("started")
        except bem.BemBusy:
            outcomes.append("busy")
    threads = [threading.Thread(target=start) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    release.set()
    assert sorted(outcomes) == ["busy"] * 7 + ["started"] and len(bem.JOBS) == bem.KEPT_JOBS


def test_bem_refuses_a_mesh_that_would_fill_memory():
    with pytest.raises(ValueError, match="too large"):
        bem.start({**_bem_request(2.0), "freqs": [1200.0]})


def test_bem_formulation_matches_the_pulsating_sphere():
    import bempp.api
    from bempp.api.operators.boundary import helmholtz, sparse
    from bempp.api.operators.potential import helmholtz as hpot
    grid = bempp.api.shapes.regular_sphere(3)
    a, r, f = 1.0, 5.0, 100.0
    k = 2 * np.pi * f / bem.C
    p1, dp0, eta = bempp.api.function_space(grid, "P", 1), bempp.api.function_space(grid, "DP", 0), 1j / k
    lhs = 0.5 * sparse.identity(p1, p1, p1) - helmholtz.double_layer(p1, p1, p1, k) + eta * helmholtz.hypersingular(p1, p1, p1, k)
    rhs = -1 * helmholtz.single_layer(dp0, p1, p1, k) - eta * (
        0.5 * sparse.identity(dp0, p1, p1) + helmholtz.adjoint_double_layer(dp0, p1, p1, k))
    g = np.full(grid.number_of_elements, 1j * 2 * np.pi * f * bem.RHO)
    surface = np.linalg.solve(bem.dense(lhs), bem.dense(rhs) @ g)
    pt = np.array([[r], [0.0], [0.0]])
    p = (hpot.double_layer(p1, pt, k).evaluate(bempp.api.GridFunction(p1, coefficients=surface))
         - hpot.single_layer(dp0, pt, k).evaluate(bempp.api.GridFunction(dp0, coefficients=g))).ravel()[0]
    exact = bem.RHO * bem.C * a / r * (-1j * k * a) / (1 - 1j * k * a) * np.exp(1j * k * (r - a))
    assert abs(p - exact) / abs(exact) < 0.03


# ---- crossover parts -------------------------------------------------------------
@pytest.mark.parametrize("wiring", ["parallel", "series"])
def test_spice_load_of_two_woofers_matches_the_simulator(wiring):
    woofer = drivers_db.require("dayton-rs225-8")
    f = np.geomspace(20, 500, 60)
    spice = z_equivalent(wired_together(equivalent(woofer, 30.0), 2, wiring), f)
    sim = simulate(woofer, Box("sealed", 60.0, fill=0.0), f, n=2, wiring=wiring).zin
    one = z_equivalent(equivalent(woofer, 30.0), f)
    assert np.allclose(spice, one / 2 if wiring == "parallel" else one * 2)
    assert np.max(np.abs(np.abs(spice) / np.abs(sim) - 1)) < 0.25


def test_coil_advice_is_possible_to_follow():
    assert _part("W-L1", "L", 12.255e-3, "series", "woofer")["use_value"] == 12.0
    assert "unwind" in _part("W-L1", "L", 13.5e-3, "series", "woofer")["build"]
    too_big = _part("W-L1", "L", 25e-3, "series", "woofer")["build"]
    assert "unwind" not in too_big and "second coil in series" in too_big


def test_layout_check_without_positions_is_a_clear_error():
    res = c.post("/api/layout/check", json={})
    assert res.status_code == 400 and "layout.positions" in res.json()["detail"]


def test_price_sync_imports_without_numpy():
    """The release workflow runs scripts/sync_drivers.py on a plain Python with nothing installed."""
    code = "import sys; sys.modules['numpy'] = None; from app.design.catalog import parse_shop_html"
    root = Path(__file__).resolve().parent.parent
    run = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
