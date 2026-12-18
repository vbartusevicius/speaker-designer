"""Tests for physical crossover board & universal multi-pitch 2-oz copper PCB generation."""
from __future__ import annotations

import copy
import io
import re
import zipfile

from app.design import xoboard
from app.design.export import project_zip
from app.design.system import DEFAULT_DESIGN, simulate_design


def _passive_design(cab: dict | None = None, drivers: dict | None = None) -> dict:
    d = copy.deepcopy(DEFAULT_DESIGN)
    d["crossover"]["mode"] = "passive"
    if cab:
        d["cabinet"].update(cab)
    if drivers:
        d["drivers"] = drivers
    return simulate_design(d)


def test_single_board_fits_standard_enclosures():
    cases = [
        ("fit", None, None),
        ("tower", {"mode": "free", "outer_w": 280, "outer_h": 900, "outer_d": 340, "wall_t": 18, "baffle_t": 18},
         {"woofer": {"id": "dayton-rs225-8", "count": 2}, "mid": {"id": "dayton-rs150-8"}, "tweeter": {"id": "sb-sb26adc-c000-4"}}),
        ("bookshelf", {"mode": "free", "outer_w": 240, "outer_h": 390, "outer_d": 300, "wall_t": 18, "baffle_t": 18},
         {"woofer": {"id": "dayton-rs150-8", "count": 1}, "mid": None, "tweeter": {"id": "sb-sb26adc-c000-4"}}),
    ]
    for name, cab, drvs in cases:
        r = _passive_design(cab, drvs)
        out = xoboard.layout_crossover_boards(r, "auto")
        assert out["available"], name
        assert out["split_mode"] == "single" and out["single_fits"], (name, out["boards"][0]["board_w"], out["boards"][0]["board_h"])
        assert out["stats"]["fits_back"], name


def test_compact_cabinet_auto_splits_per_driver():
    r = _passive_design()
    # Shrink interior walls to a compact 3-way enclosure where 1 combined board (~406 mm) cannot fit,
    # while 3 per-driver boards fit cleanly in 3D with zero collisions
    r["geometry"]["int_w"] = 250.0
    r["geometry"]["int_h"] = 340.0
    r["geometry"]["int_d"] = 270.0
    r["port"] = None
    r["chamber"] = None
    r["design"]["layout"]["positions"] = {
        "woofer": [{"x": 125.0, "y": 115.0}],
        "mid": {"x": 125.0, "y": 240.0},
        "tweeter": {"x": 125.0, "y": 310.0},
    }
    out = xoboard.layout_crossover_boards(r, "auto")
    assert out["available"] and out["split_mode"] == "per_driver" and out["auto_split"]
    assert len(out["boards"]) == 3
    assert out["placement_3d"]["all_ok"], out["placement_3d"]["collisions"]
    assert all(b["stats"]["fits_back"] for b in out["boards"])


def _boxes_overlap(a: tuple[float, float, float, float, float, float],
                   b: tuple[float, float, float, float, float, float], eps: float = 0.05) -> bool:
    return (
        a[0] < b[1] - eps and a[1] > b[0] + eps
        and a[2] < b[3] - eps and a[3] > b[2] + eps
        and a[4] < b[5] - eps and a[5] > b[4] + eps
    )


def test_passive_crossover_displaces_air_volume_and_active_does_not():
    d_act = copy.deepcopy(DEFAULT_DESIGN)
    d_act["crossover"]["mode"] = "active"
    r_act = simulate_design(d_act)
    assert r_act["crossover_placement"] is None
    assert not any("Crossover" in it["label"] for it in r_act["volumes"]["items"])
    assert r_act["damping"]["xo_cutout_walls"] == []

    r_pas = _passive_design()
    cp = r_pas["crossover_placement"]
    assert cp is not None and cp["all_ok"]
    assert 0.30 <= cp["volume_pcb_L"] <= 1.2
    assert cp["volume_ply_L"] > cp["volume_pcb_L"]
    xo_items = [it for it in r_pas["volumes"]["items"] if "Crossover" in it["label"]]
    assert len(xo_items) == 1 and xo_items[0]["L"] < -0.25
    assert r_pas["volumes"]["net_L"] < r_act["volumes"]["net_L"]
    assert r_pas["damping"]["xo_cutout_walls"] and "resistors" in r_pas["damping"]["xo_note"]


def test_no_3d_collisions_with_port_mid_chamber_drivers_or_walls_across_configs():
    configs = [
        ("bookshelf-front-round", {"mode": "free", "outer_w": 240, "outer_h": 390, "outer_d": 300, "wall_t": 18, "baffle_t": 18},
         {"woofer": {"id": "dayton-rs150-8", "count": 1}, "mid": None, "tweeter": {"id": "sb-sb26adc-c000-4"}},
         {"location": "front", "shape": "round"}),
        ("bookshelf-front-slot", {"mode": "free", "outer_w": 240, "outer_h": 390, "outer_d": 300, "wall_t": 18, "baffle_t": 18},
         {"woofer": {"id": "dayton-rs150-8", "count": 1}, "mid": None, "tweeter": {"id": "sb-sb26adc-c000-4"}},
         {"location": "front", "shape": "slot"}),
        ("bookshelf-rear-round", {"mode": "free", "outer_w": 240, "outer_h": 390, "outer_d": 300, "wall_t": 18, "baffle_t": 18},
         {"woofer": {"id": "dayton-rs150-8", "count": 1}, "mid": None, "tweeter": {"id": "sb-sb26adc-c000-4"}},
         {"location": "rear", "shape": "round"}),
        ("tower-3way", {"mode": "free", "outer_w": 280, "outer_h": 900, "outer_d": 340, "wall_t": 18, "baffle_t": 18},
         {"woofer": {"id": "dayton-rs225-8", "count": 2}, "mid": {"id": "dayton-rs150-8"}, "tweeter": {"id": "sb-sb26adc-c000-4"}},
         {"location": "front", "shape": "round"}),
        ("fit-3way-front", None, None, {"location": "front", "shape": "round"}),
        ("fit-3way-bottom", None, None, {"location": "bottom", "shape": "round"}),
    ]
    for name, cab, drvs, port_cfg in configs:
        d = copy.deepcopy(DEFAULT_DESIGN)
        d["crossover"]["mode"] = "passive"
        d["box"]["port"].update(port_cfg)
        if cab:
            d["cabinet"].update(cab)
        if drvs:
            d["drivers"] = drvs
        r = simulate_design(d)
        cp = r["crossover_placement"]
        assert cp is not None and cp["all_ok"], (name, cp)
        g = r["geometry"]
        obstacles, _ = xoboard.build_interior_obstacles(r)
        placed_boxes = []
        for b in cp["boards"]:
            box = (b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"])
            # Strictly inside cabinet interior walls
            assert 0.0 <= box[0] < box[1] <= g["int_w"] + 0.1, (name, b)
            assert 0.0 <= box[2] < box[3] <= g["int_h"] + 0.1, (name, b)
            assert 0.0 <= box[4] < box[5] <= g["int_d"] + 0.1, (name, b)
            # Zero 3D overlap with woofer, mid chamber, tweeter, port tube, or port air keep-clear zone
            for o in obstacles:
                ob = (o["x0"], o["x1"], o["y0"], o["y1"], o["z0"], o["z1"])
                assert not _boxes_overlap(box, ob), f"{name}: {b['name']} overlaps {o['label']} ({box} vs {ob})"
            # Zero 3D overlap with any other crossover board
            for prev in placed_boxes:
                assert not _boxes_overlap(box, prev), f"{name}: crossover boards overlap each other"
            placed_boxes.append(box)


def test_long_port_and_deep_mid_chamber_are_avoided_by_3d_placement():
    r = _passive_design()
    # Force an extra-long front port reaching near the back wall + a deep mid chamber
    r["port"]["length_mm"] = r["geometry"]["int_d"] - 25.0
    r["chamber"]["ext_depth"] = r["geometry"]["int_d"] - 30.0
    out = xoboard.layout_crossover_boards(r, "auto")
    assert out["available"] and out["placement_3d"]["all_ok"], out["placement_3d"]["collisions"]
    obstacles, _ = xoboard.build_interior_obstacles(r)
    for b in out["placement_3d"]["boards"]:
        box = (b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"])
        for o in obstacles:
            ob = (o["x0"], o["x1"], o["y0"], o["y1"], o["z0"], o["z1"])
            assert not _boxes_overlap(box, ob), f"{b['name']} hit {o['label']}"


def test_unavoidable_collision_with_port_or_chamber_is_flagged():
    r = _passive_design()
    # Artificially shrink cabinet around an oversized port and deep mid chamber so no collision-free spot exists
    r["geometry"]["int_w"] = 200.0
    r["geometry"]["int_h"] = 240.0
    r["geometry"]["int_d"] = 180.0
    r["port"]["length_mm"] = 175.0
    r["chamber"]["ext_depth"] = 170.0
    out = xoboard.layout_crossover_boards(r, "single")
    assert not out["placement_3d"]["all_ok"]
    assert out["placement_3d"]["collisions"]
    joined = " ".join(out["placement_3d"]["collisions"]).lower()
    assert any(tok in joined for tok in ("port", "midrange chamber", "woofer", "does not fit"))


def test_large_midrange_shunt_inductor_is_iron_core():
    r = _passive_design()
    mid_coils = [p for p in r["crossover_parts"]["mid"]["parts"] if p["type"] == "inductor" and p["use_value"] > 2.2]
    assert mid_coils
    assert all("iron" in p["spec"].lower() or "ferrite" in p["spec"].lower() for p in mid_coils)


def test_ipc2221_ampacity_and_dfm_drills_strictly_separated():
    assert xoboard._ipc2221_ampacity(6.0, 2.0, 10.0) >= 13.0
    assert xoboard._ipc2221_ampacity(3.5, 2.0, 10.0) >= 9.0

    r = _passive_design()
    out = xoboard.layout_crossover_boards(r, "single")
    board = out["boards"][0]

    zbytes = xoboard.universal_pcb_gerber_zip(out)
    with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
        pth = zf.read("Drill_PTH.xln").decode()
        npth = zf.read("Drill_NPTH.xln").decode()
        silk = zf.read("F_SilkS.gto").decode()

    # Check tool headers strictly (not XY drill coordinates): PTH = vias/leads/terminals; NPTH = M4/zip-ties
    pth_hdr = pth.split("%")[0]
    npth_hdr = npth.split("%")[0]
    assert "T1C0.800" in pth_hdr and "T2C1.800" in pth_hdr and "T3C2.200" in pth_hdr
    assert "C4.200" not in pth_hdr and "C4.500" not in pth_hdr
    assert "T1C4.200" in npth_hdr and "T2C4.500" in npth_hdr
    assert "C0.800" not in npth_hdr and "C1.800" not in npth_hdr and "C2.200" not in npth_hdr

    # Every Gerber silkscreen stroke stays inside board bounds
    coords = [(int(m.group(1)) / 10000.0, int(m.group(2)) / 10000.0)
              for m in re.finditer(r"X(-?\d+)Y(-?\d+)D0[12]\*", silk)]
    assert len(coords) > 200
    assert all(-0.5 <= x <= board["board_w"] + 0.5 and -0.5 <= y <= board["board_h"] + 0.5 for x, y in coords)


def test_pcb_silkscreen_is_pure_white_and_refs_are_not_double_prefixed():
    r = _passive_design()
    out = xoboard.layout_crossover_boards(r, "single")
    board = out["boards"][0]
    svg = xoboard.universal_pcb_svg(board)

    assert "#fca5a5" not in svg and "#a7f3d0" not in svg and "#d1fae5" not in svg
    assert "W-L1" in svg and "T-L1" in svg
    assert "W-W-" not in svg and "M-M-" not in svg and "T-T-" not in svg
    assert all(not c["ref"].startswith(("W-W-", "M-M-", "T-T-")) for c in board["components"])


def test_project_zip_bundles_crossover_boards_only_when_passive():
    r_pas = _passive_design()
    zp = project_zip(r_pas, [])
    with zipfile.ZipFile(io.BytesIO(zp)) as zf:
        names = set(zf.namelist())
        assert {
            "crossover/plywood_board_1to1.svg",
            "crossover/plywood_board.dxf",
            "crossover/universal_pcb_gerbers.zip",
            "crossover/universal_pcb.kicad_pcb",
        } <= names

    d_act = copy.deepcopy(DEFAULT_DESIGN)
    d_act["crossover"]["mode"] = "active"
    r_act = simulate_design(d_act)
    za = project_zip(r_act, [])
    with zipfile.ZipFile(io.BytesIO(za)) as zf:
        assert not any(n.startswith("crossover/") for n in zf.namelist())
