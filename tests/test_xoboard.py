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
    # Shrink interior walls to a compact 3-way enclosure where 1 combined board cannot fit
    r["geometry"]["int_w"] = 220.0
    r["geometry"]["int_h"] = 280.0
    r["geometry"]["int_d"] = 220.0
    out = xoboard.layout_crossover_boards(r, "auto")
    assert out["available"] and out["split_mode"] == "per_driver" and out["auto_split"]
    assert len(out["boards"]) == 3
    assert all(b["stats"]["fits_back"] for b in out["boards"])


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
