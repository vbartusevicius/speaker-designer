"""Spread band, cutting plan and off-axis model."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from app.design.confidence import spread
from app.design.offaxis import ORBITS, off_axis, sphere_weight
from app.design.sheets import EDGE_TRIM_MM, cutting_plan
from app.design.system import simulate_design
from app.design.tuner import tune
from app.physics.directivity import box_transfer

REFERENCE = json.loads((Path(__file__).parent / "data" / "bem_polar_reference.json").read_text())


def test_spread_band_surrounds_the_design_and_repeats():
    design = {"crossover": {"mode": "passive"}}
    a = spread(design, runs=20)
    assert a == spread(design, runs=20)
    nominal = np.array(simulate_design({**design, "sim": {"points": 160}})["curves"]["sum_smoothed"])
    low, high = np.array(a["low"]), np.array(a["high"])
    assert np.mean((nominal >= low - 0.3) & (nominal <= high + 0.3)) > 0.95
    f, width = np.array(a["f"]), high - low
    for band in ((60, 150), (600, 1500), (5000, 12000)):  # woofer, mid and tweeter must all vary
        assert 0.8 < np.median(width[(f > band[0]) & (f < band[1])]) < 4, band


def _panel(name: str, w: float, h: float, qty: int = 1, t: float = 18.0, **extra) -> dict:
    return {"name": name, "w": w, "h": h, "qty": qty, "t": t, "material": "MDF", **extra}


def test_cutting_plan_places_every_panel_once_without_overlap():
    parts = [_panel("side", 322, 900, 4), _panel("top", 244, 322, 4), _panel("front", 280, 900, 2), _panel("back", 244, 864, 2),
             _panel("chamber", 200, 220, 2, t=12), _panel("tube", 150, 75, 2, t=0), _panel("drill", 300, 300, template=True)]
    plan = cutting_plan(parts, kerf=4)
    placed = [p["name"] for s in plan["sheets"] for p in s["placed"]]
    assert sorted(placed) == sorted(["side"] * 4 + ["top"] * 4 + ["front"] * 2 + ["back"] * 2 + ["chamber"] * 2)
    for s in plan["sheets"]:
        for i, a in enumerate(s["placed"]):
            assert a["x"] >= EDGE_TRIM_MM and a["x"] + a["w"] <= plan["sheet_w"] - EDGE_TRIM_MM + 1e-6
            assert a["y"] >= EDGE_TRIM_MM and a["y"] + a["h"] <= plan["sheet_h"] - EDGE_TRIM_MM + 1e-6
            for b in s["placed"][i + 1:]:
                gap = max(a["x"] - b["x"] - b["w"], b["x"] - a["x"] - a["w"], a["y"] - b["y"] - b["h"], b["y"] - a["y"] - a["h"])
                assert gap >= plan["kerf"] - 1e-6


def test_cutting_plan_keeps_grain_and_names_panels_that_do_not_fit():
    tall = [_panel("tall", 300, 1500)]
    assert cutting_plan(tall)["sheets"] and cutting_plan(tall, rotate=False)["too_big"] == ["tall (300 x 1500 mm)"]
    with pytest.raises(ValueError):
        cutting_plan(tall, sheet_w=1e9)


@pytest.mark.parametrize("cabinet", sorted(REFERENCE))
def test_off_axis_model_follows_3d_bem(cabinet):
    ref = REFERENCE[cabinet]
    box, spot, freqs = ref["box"], ref["listener"], tuple(ref["freqs"])
    allowed_rms = {0: 1.0, 30: 1.0, 60: 1.0, 90: 1.6, 180: 2.5}
    for angle, limit in allowed_rms.items():
        a = math.radians(angle)
        at = 1000 * (spot["x"] + spot["dist"] * math.sin(a)), 1000 * spot["y"], 1000 * spot["dist"] * math.cos(a)
        errors = []
        for p in ref["pistons"]:
            h = box_transfer(freqs, box["w"] * 1000, box["h"] * 1000, p["x"] * 1000, p["y"] * 1000, 0.0, p["r"], (at,))[0]
            on_axis_distance = math.dist((p["x"], p["y"], 0), (spot["x"], spot["y"], spot["dist"]))
            errors.append(20 * np.log10(np.abs(h) * on_axis_distance) - np.array(p["polar_db"][str(angle)]))
        assert np.sqrt(np.mean(np.square(errors))) < limit, (cabinet, angle)


def test_sphere_weights_match_the_published_table():
    table = {0: 0.000604486, 10: 0.004730189, 40: 0.014989611, 80: 0.019477787, 90: 0.019629373}
    for angle, weight in table.items():
        assert sphere_weight(angle) == pytest.approx(weight, abs=1e-8) and sphere_weight(180 - angle) == sphere_weight(-angle)
    assert len(ORBITS) == len(set(ORBITS)) == 70


def test_off_axis_curves_agree_with_the_main_simulation_and_lose_treble_to_the_sides():
    r, o = simulate_design({}), off_axis({})
    f = np.array(o["f"])
    main = np.interp(np.log(f), np.log(r["curves"]["f"]), r["curves"]["sum_smoothed"])
    assert np.sqrt(np.mean((main - np.array(o["on_axis"])) ** 2)) < 1.0
    directivity = np.array(o["directivity"])
    assert -1 < np.mean(directivity[f < 150]) < 3 and np.mean(directivity[f > 8000]) > 5
    assert -2 < o["in_room_slope_db_oct"] < 0
    with pytest.raises(ValueError):
        off_axis({"system": "sub"})


def test_tuning_does_not_make_the_listening_window_worse():
    design = {"crossover": {"f_mt": 4500, "f_wm": 300}}
    before, after = off_axis(design), off_axis(tune(design, max_evals=60)["design"])
    assert after["window_deviation_db"] <= before["window_deviation_db"] + 0.1
