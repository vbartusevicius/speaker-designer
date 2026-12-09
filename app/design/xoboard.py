"""Physical passive crossover board & universal multi-pitch 2-oz copper PCB generator.

Option 2 (primary): Universal multi-pitch 2-oz heavy-copper PCB with IPC-2221 ampacity audit,
separate PTH/NPTH Excellon drill files + stitching vias, vector-stroke RS-274X Gerber silkscreen,
and editable KiCad 8 .kicad_pcb export.
Option 1 (secondary): 1:1 printable plywood/MDF mounting board SVG + CNC DXF.
"""
from __future__ import annotations

import io
import math
import zipfile
from typing import Any

import ezdxf

# Orthogonal coil orientation cycle (Troels Gravesen rule) to avoid mutual inductance between coils
COIL_ORIENTATIONS = ("flat-Z", "vert-X", "vert-Y")

# Compact single-stroke vector glyph set (normalized 0..4 X, 0..6 Y, Y-up) for RS-274X F_SilkS.gto
_GLYPHS: dict[str, list[list[tuple[float, float]]]] = {
    "A": [[(0, 0), (2, 6), (4, 0)], [(0.8, 2.2), (3.2, 2.2)]],
    "B": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 3.8), (3, 3), (0, 3)], [(3, 3), (4, 2.2), (4, 1), (3, 0), (0, 0)]],
    "C": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1)]],
    "D": [[(0, 0), (0, 6), (2.6, 6), (4, 4.6), (4, 1.4), (2.6, 0), (0, 0)]],
    "E": [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]],
    "F": [[(4, 6), (0, 6), (0, 0)], [(0, 3), (3, 3)]],
    "G": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 3), (2.2, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 6), (3, 6)], [(2, 6), (2, 0)], [(1, 0), (3, 0)]],
    "J": [[(1, 6), (4, 6)], [(3, 6), (3, 1), (2, 0), (1, 0), (0, 1)]],
    "K": [[(0, 0), (0, 6)], [(4, 6), (0, 2.8), (4, 0)]],
    "L": [[(0, 6), (0, 0), (4, 0)]],
    "M": [[(0, 0), (0, 6), (2, 3), (4, 6), (4, 0)]],
    "N": [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    "O": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]],
    "P": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 3.8), (3, 3), (0, 3)]],
    "Q": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)], [(2.4, 1.8), (4, 0)]],
    "R": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 3.8), (3, 3), (0, 3)], [(2.2, 3), (4, 0)]],
    "S": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3.2), (3, 2.8), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "T": [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    "U": [[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)]],
    "V": [[(0, 6), (2, 0), (4, 6)]],
    "W": [[(0, 6), (0.8, 0), (2, 3.2), (3.2, 0), (4, 6)]],
    "X": [[(0, 6), (4, 0)], [(0, 0), (4, 6)]],
    "Y": [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]],
    "Z": [[(0, 6), (4, 6), (0, 0), (4, 0)]],
    "0": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)], [(0.6, 1), (3.4, 5)]],
    "1": [[(1, 4.8), (2.2, 6), (2.2, 0)], [(1, 0), (3.4, 0)]],
    "2": [[(0, 4.8), (1, 6), (3, 6), (4, 5), (4, 3.8), (0, 0), (4, 0)]],
    "3": [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 3.8), (2.5, 3), (4, 2.2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "4": [[(3, 0), (3, 6), (0, 2), (4, 2)]],
    "5": [[(4, 6), (0.4, 6), (0.2, 3.4), (3, 3.4), (4, 2.4), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "6": [[(3.6, 5.4), (2.8, 6), (1, 6), (0, 4.6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2.4), (3, 3.2), (0, 3.2)]],
    "7": [[(0, 6), (4, 6), (1.4, 0)]],
    "8": [[(1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3)]],
    "9": [[(4, 3), (1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1.4), (2.8, 0), (0.8, 0)]],
    "+": [[(0.5, 3), (3.5, 3)], [(2, 1.5), (2, 4.5)]],
    "-": [[(0.6, 3), (3.4, 3)]],
    ".": [[(1.7, 0.2), (2.3, 0.2), (2.3, 0.8), (1.7, 0.8), (1.7, 0.2)]],
    ":": [[(1.8, 1.4), (2.2, 1.4)], [(1.8, 4.2), (2.2, 4.2)]],
    "/": [[(0.4, 0), (3.6, 6)]],
    "(": [[(2.8, 6), (1.4, 4.5), (1.4, 1.5), (2.8, 0)]],
    ")": [[(1.2, 6), (2.6, 4.5), (2.6, 1.5), (1.2, 0)]],
}


def _ipc2221_ampacity(width_mm: float, oz: float = 2.0, dt_c: float = 10.0) -> float:
    """IPC-2221 external-layer current capacity (A) for a copper trace."""
    thick_mil = oz * 1.378
    area_mil2 = (width_mm * 39.3701) * thick_mil
    return 0.048 * (dt_c ** 0.44) * (area_mil2 ** 0.725)


def _expand_branch_elements(role: str, branch: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand a branch's schematic & parts into physical mountable components with exact net connectivity."""
    parts_by_ref = {p["ref"]: p for p in branch.get("parts", [])}
    out: list[dict[str, Any]] = []
    node_idx = 0
    in_net = "IN+"
    gnd_net = "GND"
    cur_net = in_net
    tag = role[0].upper()

    sch = branch.get("schematic") or []
    for idx, elem in enumerate(sch):
        pos = elem["pos"]
        kind = elem["kind"]
        label = elem.get("label", "")
        note = elem.get("note", "")

        if kind == "RC":
            refs = [tok for tok in label.split() if tok in parts_by_ref]
            mid_net = f"{tag}_ZOB{idx}"
            if len(refs) >= 2:
                pr, pc = parts_by_ref[refs[0]], parts_by_ref[refs[1]]
                out.append(_make_comp(role, pr, "shunt", cur_net, mid_net, "Zobel"))
                out.extend(_expand_cap(role, pc, "shunt", mid_net, gnd_net, "Zobel"))
            continue

        ref = label.split()[0] if label else ""
        pt = parts_by_ref.get(ref)
        if not pt:
            continue

        if pos == "series":
            node_idx += 1
            next_net = f"{tag}_N{node_idx}"
            if pt["type"] == "capacitor":
                out.extend(_expand_cap(role, pt, "series", cur_net, next_net, note))
            else:
                out.append(_make_comp(role, pt, "series", cur_net, next_net, note))
            cur_net = next_net
        else:
            if pt["type"] == "capacitor":
                out.extend(_expand_cap(role, pt, "shunt", cur_net, gnd_net, note))
            else:
                out.append(_make_comp(role, pt, "shunt", cur_net, gnd_net, note))

    out_net = f"{tag}_OUT+"
    if cur_net != in_net:
        for c in out:
            if c["net_a"] == cur_net:
                c["net_a"] = out_net
            if c["net_b"] == cur_net:
                c["net_b"] = out_net
    return out


def _norm_ref(role: str, raw_ref: str) -> str:
    pfx = role[0].upper() + "-"
    return raw_ref if raw_ref.startswith(pfx) else f"{pfx}{raw_ref}"


def _expand_cap(role: str, pt: dict[str, Any], pos: str, net_a: str, net_b: str, note: str) -> list[dict[str, Any]]:
    vals = []
    for tok in str(pt.get("build", "")).replace("µF", "").replace("uF", "").split("+"):
        try:
            vals.append(float(tok.strip()))
        except ValueError:
            pass
    if not vals:
        vals = [float(pt.get("use_value") or pt.get("value") or 10.0)]
    comps = []
    base_ref = _norm_ref(role, pt["ref"])
    for i, uf in enumerate(vals):
        ref = base_ref + (chr(97 + i) if len(vals) > 1 else "")
        w, h, pitches = _cap_dims(uf)
        comps.append({
            "ref": ref,
            "role": role,
            "type": "C",
            "pos": pos,
            "value_txt": f"{uf:g} µF",
            "silk_val": f"{uf:g}UF",
            "spec": "MKP",
            "note": note,
            "net_a": net_a,
            "net_b": net_b,
            "w": w,
            "h": h,
            "pitches": pitches,
            "zip_tie": uf >= 8.2,
            "orient": "axial",
        })
    return comps


def _cap_dims(uf: float) -> tuple[float, float, list[float]]:
    if uf <= 3.3:
        return 30.0, 14.0, [22.5, 30.0, 37.5]
    if uf <= 12.0:
        return 38.0, 19.0, [27.5, 37.5, 47.5]
    if uf <= 33.0:
        return 46.0, 26.0, [32.5, 42.5, 52.5]
    return 56.0, 32.0, [40.0, 50.0, 62.5]


def _inductor_dims(mh: float) -> tuple[float, float, list[float]]:
    if mh <= 0.47:
        return 42.0, 42.0, [25.0, 35.0, 45.0]
    if mh <= 1.5:
        return 56.0, 56.0, [30.0, 42.0, 54.0]
    if mh <= 3.3:
        return 68.0, 68.0, [35.0, 48.0, 62.0]
    return 76.0, 76.0, [40.0, 55.0, 70.0]


def _make_comp(role: str, pt: dict[str, Any], pos: str, net_a: str, net_b: str, note: str) -> dict[str, Any]:
    ref = _norm_ref(role, pt["ref"])
    if pt["type"] == "inductor":
        mh = float(pt.get("use_value") or pt.get("value") or 1.0)
        w, h, pitches = _inductor_dims(mh)
        return {
            "ref": ref,
            "role": role,
            "type": "L",
            "pos": pos,
            "value_txt": f"{mh:g} mH",
            "silk_val": f"{mh:g}MH",
            "spec": pt.get("spec", "air-core"),
            "note": note,
            "net_a": net_a,
            "net_b": net_b,
            "w": w,
            "h": h,
            "pitches": pitches,
            "zip_tie": True,
            "orient": "flat-Z",
        }
    ohm = float(pt.get("use_value") or pt.get("value") or 4.7)
    return {
        "ref": ref,
        "role": role,
        "type": "R",
        "pos": pos,
        "value_txt": f"{ohm:g} Ω",
        "silk_val": f"{ohm:g}R",
        "spec": "10W",
        "note": note,
        "net_a": net_a,
        "net_b": net_b,
        "w": 42.0,
        "h": 12.0,
        "pitches": [40.0, 48.0],
        "zip_tie": False,
        "orient": "axial-standoff",
    }


def _layout_subset(
    result: dict[str, Any],
    branch_order: list[str],
    board_name: str,
    target_w: float,
) -> dict[str, Any]:
    """Pack a specific set of crossover branches into a single physical board constrained to `target_w`."""
    xo_parts = result.get("crossover_parts") or {}
    x = result.get("design", {}).get("crossover") or {}
    g = result.get("geometry") or {}
    drivers = result.get("drivers") or {}
    pol = x.get("polarity") or {}
    metrics = result.get("metrics") or {}

    int_w = float(g.get("int_w") or 0)
    int_h = float(g.get("int_h") or 0)
    int_d = float(g.get("int_d") or 0)

    margin = 8.0
    term_col_w = 16.0
    x_start = margin + term_col_w + 5.0
    x_limit = max(x_start + 95.0, target_w - term_col_w - margin - 2.0)
    y_cursor = margin + 4.0
    placed: list[dict[str, Any]] = []
    terminals: list[dict[str, Any]] = []
    vias: list[dict[str, Any]] = []
    coil_idx = 0
    max_x = x_start + 72.0

    terminals.append({"ref": "IN+", "net": "IN+", "x": margin + 5.0, "y": margin + 15.0, "kind": "in_pos"})
    terminals.append({"ref": "IN-", "net": "GND", "x": margin + 5.0, "y": margin + 27.0, "kind": "in_neg"})

    row_meta: list[dict[str, Any]] = []
    for role in branch_order:
        comps = _expand_branch_elements(role, xo_parts[role])
        for c in comps:
            if c["type"] == "L":
                c["orient"] = COIL_ORIENTATIONS[coil_idx % len(COIL_ORIENTATIONS)]
                coil_idx += 1
                if c["orient"] == "vert-X":
                    c["h"] = round(max(26.0, c["h"] * 0.46), 1)
                elif c["orient"] == "vert-Y":
                    c["w"] = round(max(26.0, c["w"] * 0.46), 1)
                    c["pitches"] = [20.0, 28.0, 36.0]
            c["slot_w"] = round(max(c["w"], max(c["pitches"]) + 8.0), 2)

        subrows: list[list[dict[str, Any]]] = [[]]
        cur_w = x_start
        for c in comps:
            gap = 10.0 if c["type"] == "L" else 8.0
            if subrows[-1] and (cur_w + c["slot_w"] > x_limit):
                subrows.append([])
                cur_w = x_start
            subrows[-1].append(c)
            cur_w += c["slot_w"] + gap

        last_cy = y_cursor + 22.0
        for srow in subrows:
            row_h = max((c["h"] + (16.0 if c["zip_tie"] else 12.0) for c in srow), default=34.0)
            row_h = max(row_h, 36.0)
            cy = y_cursor + row_h / 2.0
            cx = x_start
            for c in srow:
                px = cx + c["slot_w"] / 2.0
                py = cy
                pads_a = [{"x": round(px - p_mm / 2.0, 2), "y": round(py, 2), "net": c["net_a"]} for p_mm in c["pitches"]]
                pads_b = [{"x": round(px + p_mm / 2.0, 2), "y": round(py, 2), "net": c["net_b"]} for p_mm in c["pitches"]]
                zip_holes = []
                if c["zip_tie"]:
                    zy = c["h"] / 2.0 + 4.2
                    zip_holes = [
                        {"x": round(px, 2), "y": round(py - zy, 2), "d": 4.5},
                        {"x": round(px, 2), "y": round(py + zy, 2), "d": 4.5},
                    ]
                placed.append({**c, "x": round(px, 2), "y": round(py, 2), "pads_a": pads_a, "pads_b": pads_b, "zip_holes": zip_holes})
                cx += c["slot_w"] + (10.0 if c["type"] == "L" else 8.0)
            max_x = max(max_x, cx)
            last_cy = cy
            y_cursor += row_h + 6.0

        row_meta.append({"role": role, "cy": round(last_cy, 2), "inv": (pol.get(role, 1) < 0)})
        y_cursor += 4.0

    board_w = round(max_x + term_col_w + margin - 2.0, 1)
    board_h = round(y_cursor + margin + 8.0, 1)

    out_x = round(board_w - margin - 5.0, 2)
    for rm in row_meta:
        tag = rm["role"][0].upper()
        terminals.append({"ref": f"{tag}+" + (" INV" if rm["inv"] else ""), "net": f"{tag}_OUT+", "x": out_x, "y": round(rm["cy"] - 6.0, 2), "kind": "out_pos", "role": rm["role"]})
        terminals.append({"ref": f"{tag}-", "net": "GND", "x": out_x, "y": round(rm["cy"] + 6.0, 2), "kind": "out_neg", "role": rm["role"]})

    mount_holes = [
        {"x": 7.5, "y": 7.5, "d": 4.2},
        {"x": round(board_w - 7.5, 2), "y": 7.5, "d": 4.2},
        {"x": 7.5, "y": round(board_h - 7.5, 2), "d": 4.2},
        {"x": round(board_w - 7.5, 2), "y": round(board_h - 7.5, 2), "d": 4.2},
    ]

    tracks: list[dict[str, Any]] = []
    net_anchors: dict[str, list[tuple[float, float]]] = {}
    for tm in terminals:
        net_anchors.setdefault(tm["net"], []).append((tm["x"], tm["y"]))

    for c in placed:
        for side_pads, net_name in ((c["pads_a"], c["net_a"]), (c["pads_b"], c["net_b"])):
            xs = sorted(p["x"] for p in side_pads)
            py = side_pads[0]["y"]
            if len(xs) >= 2:
                for lyr in ("F.Cu", "B.Cu"):
                    tracks.append({"net": net_name, "x1": xs[0], "y1": py, "x2": xs[-1], "y2": py, "w": 4.2, "layer": lyr})
            net_anchors.setdefault(net_name, []).append((round((xs[0] + xs[-1]) / 2.0, 2), py))

    gnd_bus_y = round(board_h - 13.0, 2)
    in_bus_x = round(margin + 15.5, 2)
    for net, pts in net_anchors.items():
        if len(pts) < 2:
            continue
        is_heavy = net in ("IN+", "GND") or net.startswith("W_")
        width_mm = 6.0 if is_heavy else 3.5
        layer = "B.Cu" if net == "GND" else "F.Cu"
        if net == "GND":
            xs = sorted(p[0] for p in pts)
            tracks.append({"net": net, "x1": round(xs[0], 2), "y1": gnd_bus_y, "x2": round(xs[-1], 2), "y2": gnd_bus_y, "w": 6.5, "layer": layer})
            for px, py in pts:
                tracks.append({"net": net, "x1": round(px, 2), "y1": round(py, 2), "x2": round(px, 2), "y2": gnd_bus_y, "w": 4.5, "layer": layer})
                vias.append({"x": round(px - 1.4, 2), "y": gnd_bus_y, "d": 0.8, "pad": 1.8, "net": "GND"})
                vias.append({"x": round(px + 1.4, 2), "y": gnd_bus_y, "d": 0.8, "pad": 1.8, "net": "GND"})
        elif net == "IN+":
            ys = sorted(p[1] for p in pts)
            tracks.append({"net": net, "x1": in_bus_x, "y1": round(ys[0], 2), "x2": in_bus_x, "y2": round(ys[-1], 2), "w": 6.0, "layer": layer})
            for px, py in pts:
                tracks.append({"net": net, "x1": in_bus_x, "y1": round(py, 2), "x2": round(px, 2), "y2": round(py, 2), "w": 5.0, "layer": layer})
                vias.append({"x": in_bus_x, "y": round(py, 2), "d": 0.8, "pad": 1.8, "net": "IN+"})
        else:
            ordered = sorted(pts, key=lambda p: (p[1], p[0]))
            for (x1, y1), (x2, y2) in zip(ordered, ordered[1:]):
                if abs(x1 - x2) < 0.1 and abs(y1 - y2) < 0.1:
                    continue
                if abs(y1 - y2) < 0.2 or abs(x1 - x2) < 0.2:
                    tracks.append({"net": net, "x1": round(x1, 2), "y1": round(y1, 2), "x2": round(x2, 2), "y2": round(y2, 2), "w": width_mm, "layer": layer})
                else:
                    my = round((y1 + y2) / 2.0, 2)
                    tracks.append({"net": net, "x1": round(x1, 2), "y1": round(y1, 2), "x2": round(x1, 2), "y2": my, "w": width_mm, "layer": layer})
                    tracks.append({"net": net, "x1": round(x1, 2), "y1": my, "x2": round(x2, 2), "y2": my, "w": width_mm, "layer": layer})
                    tracks.append({"net": net, "x1": round(x2, 2), "y1": my, "x2": round(x2, 2), "y2": round(y2, 2), "w": width_mm, "layer": layer})

    coils = [c for c in placed if c["type"] == "L"]
    min_coil_mm = None
    coil_ok = True
    for i in range(len(coils)):
        for j in range(i + 1, len(coils)):
            dist = math.hypot(coils[i]["x"] - coils[j]["x"], coils[i]["y"] - coils[j]["y"])
            min_coil_mm = dist if min_coil_mm is None else min(min_coil_mm, dist)
            same_axis = coils[i]["orient"] == coils[j]["orient"]
            if (same_axis and dist < 105.0) or (not same_axis and dist < 55.0):
                coil_ok = False

    design_w = float(result.get("design", {}).get("sim", {}).get("design_power_w") or 50.0)
    z_min = float(metrics.get("z_min_ohm") or 4.0)
    i_peak_a = math.sqrt(2.0 * max(design_w, 50.0) / max(z_min, 2.5))
    bass_amp_2oz = _ipc2221_ampacity(6.0, 2.0, 10.0)
    mid_amp_2oz = _ipc2221_ampacity(3.5, 2.0, 10.0)
    dcr_per_100mm_mohm = round((0.246 / 6.0) * 100.0, 1)

    fits_back = True
    mount_wall = "back wall"
    if int_w and int_h:
        lo_w, hi_w = min(int_w, int_h) - 6.0, max(int_w, int_h) - 6.0
        fits_back = (min(board_w, board_h) <= lo_w) and (max(board_w, board_h) <= hi_w)
        if not fits_back and int_d:
            lo_s, hi_s = min(int_d, int_h) - 6.0, max(int_d, int_h) - 6.0
            if (min(board_w, board_h) <= lo_s) and (max(board_w, board_h) <= hi_s):
                fits_back = True
                mount_wall = "side wall"
    w_cut = float((drivers.get("woofer") or {}).get("cutout_d_mm") or 0)
    fits_cutout = (min(board_w, board_h) <= w_cut - 8.0) if w_cut > 0 else False

    pth_count = sum(len(c["pads_a"]) + len(c["pads_b"]) for c in placed) + len(terminals) + len(vias)
    npth_count = len(mount_holes) + sum(len(c["zip_holes"]) for c in placed)
    area_dm2 = (board_w * board_h) / 10000.0
    est_pcb_eur = round(14.0 + area_dm2 * 6.5, 0)

    return {
        "available": True,
        "name": board_name,
        "slug": board_name.lower().replace(" ", "_"),
        "roles": list(branch_order),
        "board_w": board_w,
        "board_h": board_h,
        "components": placed,
        "terminals": terminals,
        "mount_holes": mount_holes,
        "vias": vias,
        "tracks": tracks,
        "stats": {
            "component_count": len(placed),
            "coil_count": len(coils),
            "min_coil_mm": round(min_coil_mm, 0) if min_coil_mm is not None else None,
            "coil_ok": coil_ok,
            "fits_back": fits_back,
            "mount_wall": mount_wall,
            "fits_cutout": fits_cutout,
            "int_w": round(int_w, 0),
            "int_h": round(int_h, 0),
            "woofer_cutout_mm": round(w_cut, 0),
            "est_pcb_eur": est_pcb_eur,
            "copper_oz": 2,
            "bass_trace_mm": 6.0,
            "mid_trace_mm": 3.5,
            "gnd_trace_mm": 6.5,
            "bass_amp_2oz": round(bass_amp_2oz, 1),
            "mid_amp_2oz": round(mid_amp_2oz, 1),
            "i_peak_a": round(i_peak_a, 1),
            "dcr_per_100mm_mohm": dcr_per_100mm_mohm,
            "copper_ok": bass_amp_2oz >= 1.5 * i_peak_a,
            "pth_count": pth_count,
            "npth_count": npth_count,
            "via_count": len(vias),
        },
    }


def layout_crossover_boards(result: dict[str, Any], split_mode: str = "auto") -> dict[str, Any]:
    """Build either 1 unified crossover board sized for the cabinet back wall OR 1 board per driver.
    In 'auto' mode: fits on 1 single board whenever possible; automatically switches to 1 board per driver
    when a compact cabinet back wall cannot hold a single combined board."""
    xo_parts = result.get("crossover_parts") or {}
    x = result.get("design", {}).get("crossover") or {}
    g = result.get("geometry") or {}

    if not xo_parts or x.get("mode") == "active":
        return {"available": False, "reason": "Passive crossover PCB applies when Amplifier is set to Stereo amp (passive)."}

    branch_order = [r for r in ("woofer", "mid", "tweeter") if r in xo_parts and xo_parts[r].get("parts")]
    if not branch_order:
        return {"available": False, "reason": "No passive crossover components in this design."}

    int_w = float(g.get("int_w") or 0)
    int_h = float(g.get("int_h") or 0)
    int_d = float(g.get("int_d") or 0)
    # Constrain board width to the cabinet's back-wall width (or wider side wall if back wall is very narrow)
    narrow_back = min(int_w, int_h) - 10.0 if (int_w and int_h) else 260.0
    target_w = max(175.0, min(280.0, narrow_back))

    single = _layout_subset(result, branch_order, "Combined Crossover", target_w)
    if not single["stats"]["fits_back"] and int_d and int_h:
        side_w = max(175.0, min(280.0, min(int_d, int_h) - 10.0))
        cand_side = _layout_subset(result, branch_order, "Combined Crossover", side_w)
        if cand_side["stats"]["fits_back"]:
            single = cand_side
    use_per_driver = (split_mode == "per_driver") or (split_mode == "auto" and not single["stats"]["fits_back"] and len(branch_order) > 1)

    if use_per_driver:
        role_titles = {"woofer": "Woofer Board", "mid": "Midrange Board", "tweeter": "Tweeter Board"}
        boards = [_layout_subset(result, [r], role_titles.get(r, r.title()), target_w) for r in branch_order]
        actual_mode = "per_driver"
    else:
        boards = [single]
        actual_mode = "single"

    return {
        "available": True,
        "split_mode": actual_mode,
        "auto_split": (split_mode == "auto" and actual_mode == "per_driver"),
        "single_fits": single["stats"]["fits_back"],
        "boards": boards,
        # Backwards-compatible summary fields from primary board
        "board_w": boards[0]["board_w"],
        "board_h": boards[0]["board_h"],
        "components": [c for b in boards for c in b["components"]],
        "tracks": [t for b in boards for t in b["tracks"]],
        "vias": [v for b in boards for v in b["vias"]],
        "stats": {
            **boards[0]["stats"],
            "board_count": len(boards),
            "component_count": sum(b["stats"]["component_count"] for b in boards),
            "pth_count": sum(b["stats"]["pth_count"] for b in boards),
            "npth_count": sum(b["stats"]["npth_count"] for b in boards),
            "via_count": sum(b["stats"]["via_count"] for b in boards),
            "fits_back": all(b["stats"]["fits_back"] for b in boards),
            "fits_cutout": all(b["stats"]["fits_cutout"] for b in boards),
            "coil_ok": all(b["stats"]["coil_ok"] for b in boards),
            "est_pcb_eur": sum(b["stats"]["est_pcb_eur"] for b in boards),
        },
    }


def layout_crossover_board(result: dict[str, Any]) -> dict[str, Any]:
    """Convenience wrapper returning the primary auto-fitted layout (1 board or per-driver set)."""
    return layout_crossover_boards(result, "auto")


# ================================================================== Option 1: 1:1 Plywood SVG & CNC DXF


def _board_list(layout_or_board: dict[str, Any]) -> list[dict[str, Any]]:
    if "boards" in layout_or_board and isinstance(layout_or_board["boards"], list):
        return layout_or_board["boards"]
    return [layout_or_board]


def plywood_board_svg(board: dict[str, Any], standalone: bool = False) -> str:
    """Option 1: 1:1 printable plywood/MDF point-to-point mounting board (1 board or tiled per-driver set)."""
    if not board.get("available"):
        return ""
    boards = _board_list(board)
    if len(boards) > 1:
        gap = 12.0
        W = sum(b["board_w"] for b in boards) + gap * (len(boards) - 1)
        H = max(b["board_h"] for b in boards)
        dim_attr = f'width="{W}mm" height="{H}mm"' if standalone else f'width="100%" style="max-width:{min(760, W * 2.4):.0f}px;height:auto"'
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" {dim_attr} viewBox="-6 -6 {W + 12} {H + 12}">']
        ox = 0.0
        for b in boards:
            inner = plywood_board_svg(b, standalone=False)
            inner = inner[inner.index(">") + 1:inner.rindex("</svg>")]
            parts.append(f'<g transform="translate({ox:.1f},0)">{inner}</g>')
            ox += b["board_w"] + gap
        parts.append("</svg>")
        return "\n".join(parts)
    board = boards[0]
    W, H = board["board_w"], board["board_h"]
    role_col = {"woofer": "#2563eb", "mid": "#15803d", "tweeter": "#dc2626"}
    dim_attr = f'width="{W}mm" height="{H}mm"' if standalone else f'width="100%" style="max-width:{min(760, W * 2.5):.0f}px;height:auto"'
    title = board.get("name", "PLYWOOD BOARD").upper()
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" {dim_attr} viewBox="-6 -6 {W + 12} {H + 12}">',
        f'<rect x="0" y="0" width="{W}" height="{H}" rx="4" fill="#e6d7bd" stroke="#6b563c" stroke-width="1.2"/>',
        f'<text x="8" y="{H - 3.5}" font-size="3.6" font-family="ui-monospace,monospace" fill="#5c4a33">1:1 {title} · {W:.0f} × {H:.0f} mm · zip-tie Ø4.5 · M4 Ø4.2</text>',
    ]
    for tr in board["tracks"]:
        col = "#1f2937" if tr["net"] == "GND" else ("#b91c1c" if tr["net"] == "IN+" else "#92400e")
        dash = ' stroke-dasharray="3 2"' if tr["net"] == "GND" else ""
        out.append(f'<line x1="{tr["x1"]}" y1="{tr["y1"]}" x2="{tr["x2"]}" y2="{tr["y2"]}" stroke="{col}" stroke-width="1.1"{dash} opacity="0.75"/>')
    for mh in board["mount_holes"]:
        out.append(f'<circle cx="{mh["x"]}" cy="{mh["y"]}" r="{mh["d"] / 2}" fill="#fff" stroke="#374151" stroke-width="0.7"/>')
    for tm in board["terminals"]:
        col = "#dc2626" if tm["kind"].endswith("pos") else "#111827"
        out.append(f'<circle cx="{tm["x"]}" cy="{tm["y"]}" r="2.8" fill="{col}" stroke="#fff" stroke-width="0.6"/>')
        tx = tm["x"] + 5 if tm["kind"].startswith("in") else tm["x"] - 5
        anchor = "start" if tm["kind"].startswith("in") else "end"
        out.append(f'<text x="{tx}" y="{tm["y"] + 1.4}" font-size="4.4" font-weight="700" font-family="ui-monospace,monospace" text-anchor="{anchor}" fill="{col}">{tm["ref"]}</text>')
    for c in board["components"]:
        col = role_col.get(c["role"], "#1f2937")
        x, y, w, h = c["x"], c["y"], c["w"], c["h"]
        for zh in c["zip_holes"]:
            out.append(f'<circle cx="{zh["x"]}" cy="{zh["y"]}" r="{zh["d"] / 2}" fill="#fff" stroke="#7c2d12" stroke-width="0.7"/>')
        if c["type"] == "L" and c["orient"] == "flat-Z":
            out.append(f'<circle cx="{x}" cy="{y}" r="{w / 2}" fill="#d97706" fill-opacity="0.22" stroke="{col}" stroke-width="1.2"/>')
            out.append(f'<circle cx="{x}" cy="{y}" r="{w * 0.17}" fill="#e6d7bd" stroke="{col}" stroke-width="0.8"/>')
        else:
            fill = "#d97706" if c["type"] == "L" else ("#2563eb" if c["type"] == "C" else "#ffffff")
            op = "0.22" if c["type"] != "R" else "0.9"
            out.append(f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="2.5" fill="{fill}" fill-opacity="{op}" stroke="{col}" stroke-width="1.1"/>')
        out.append(f'<text x="{x}" y="{y + 1.4}" font-size="4.2" font-weight="700" text-anchor="middle" fill="#18202c">{c["ref"]} {c["value_txt"]}</text>')
    out.append("</svg>")
    return "\n".join(out)


def plywood_board_dxf(board: dict[str, Any]) -> bytes:
    """Option 1: CNC-ready DXF for 1 plywood/MDF board or tiled per-driver boards."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    for name, color in (("OUTLINE", 7), ("DRILL_MOUNT", 3), ("DRILL_ZIPTIE", 1), ("ENGRAVE_SILK", 2)):
        doc.layers.add(name, color=color)
    ox = 0.0
    for b in _board_list(board):
        W, H = b["board_w"], b["board_h"]
        msp.add_lwpolyline([(ox, 0), (ox + W, 0), (ox + W, H), (ox, H), (ox, 0)], dxfattribs={"layer": "OUTLINE"})
        for mh in b["mount_holes"]:
            msp.add_circle((ox + mh["x"], H - mh["y"]), mh["d"] / 2, dxfattribs={"layer": "DRILL_MOUNT"})
        for c in b["components"]:
            for zh in c["zip_holes"]:
                msp.add_circle((ox + zh["x"], H - zh["y"]), zh["d"] / 2, dxfattribs={"layer": "DRILL_ZIPTIE"})
            x, y, w, h = ox + c["x"], H - c["y"], c["w"], c["h"]
            if c["type"] == "L" and c["orient"] == "flat-Z":
                msp.add_circle((x, y), w / 2, dxfattribs={"layer": "ENGRAVE_SILK"})
            else:
                msp.add_lwpolyline([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2), (x - w / 2, y - h / 2)], dxfattribs={"layer": "ENGRAVE_SILK"})
            msp.add_text(f"{c['ref']} {c['value_txt']}", dxfattribs={"layer": "ENGRAVE_SILK", "height": 4.0}).set_placement((x - w / 2 + 2, y))
        ox += W + 15.0
    buf = io.StringIO()
    doc.write(buf)
    return buf.getvalue().encode("utf-8")


# ================================================================== Option 2: Universal Multi-Pitch PCB (SVG + Gerbers + KiCad)


def universal_pcb_svg(board: dict[str, Any]) -> str:
    """Option 2: Production-accurate top-down PCB preview (2-oz copper, PTH ladders, stitching vias, NPTH zip-ties & pure-white clear silkscreen)."""
    if not board.get("available"):
        return ""
    W, H = board["board_w"], board["board_h"]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" style="max-width:{min(780, W * 2.6):.0f}px;height:auto" viewBox="-6 -6 {W + 12} {H + 12}">',
        f'<rect x="0" y="0" width="{W}" height="{H}" rx="4" fill="#132920" stroke="#2d5a47" stroke-width="1.3"/>',
        f'<text x="16" y="{H - 3.2}" font-size="3.6" font-family="ui-monospace,monospace" fill="#f8fafc">SPEAKER DESIGNER XO · {W:.0f}×{H:.0f}MM · 2OZ CU</text>',
    ]
    # Heavy copper traces (B.Cu GND drawn underneath, F.Cu signals on top)
    for layer_pass, col in (("B.Cu", "#1e4b3d"), ("F.Cu", "#2c7358")):
        for tr in board["tracks"]:
            if tr["layer"] != layer_pass:
                continue
            out.append(f'<line x1="{tr["x1"]}" y1="{tr["y1"]}" x2="{tr["x2"]}" y2="{tr["y2"]}" stroke="{col}" stroke-width="{tr["w"]}" stroke-linecap="round"/>')

    # Stitching vias (PTH Ø0.8 / pad Ø1.8)
    for v in board.get("vias", []):
        out.append(f'<circle cx="{v["x"]}" cy="{v["y"]}" r="{v["pad"] / 2}" fill="#c8a850"/>')
        out.append(f'<circle cx="{v["x"]}" cy="{v["y"]}" r="{v["d"] / 2}" fill="#0c1117"/>')

    # Corner M4 mounting holes (NPTH — strictly clear of copper & silk)
    for mh in board["mount_holes"]:
        out.append(f'<circle cx="{mh["x"]}" cy="{mh["y"]}" r="{mh["d"] / 2}" fill="#0c1117" stroke="#64748b" stroke-width="0.5"/>')

    # Terminal pads (Ø2.2 mm PTH on 6.4 × 6.4 mm pad) — pure white silkscreen clear of pads
    for tm in board["terminals"]:
        out.append(f'<rect x="{tm["x"] - 3.2}" y="{tm["y"] - 3.2}" width="6.4" height="6.4" rx="1" fill="#e2b857"/>')
        out.append(f'<circle cx="{tm["x"]}" cy="{tm["y"]}" r="1.1" fill="#0c1117"/>')
        tx = tm["x"] + 5.2 if tm["kind"].startswith("in") else tm["x"] - 5.2
        anchor = "start" if tm["kind"].startswith("in") else "end"
        out.append(f'<text x="{tx}" y="{tm["y"] + 1.4}" font-size="4.0" font-weight="700" font-family="ui-monospace,monospace" text-anchor="{anchor}" fill="#f8fafc">{tm["ref"]}</text>')

    # Components: notched white silkscreen brackets strictly clear of pads/holes + centered white ref/value
    for c in board["components"]:
        x, y, w, h = c["x"], c["y"], c["w"], c["h"]
        for zh in c["zip_holes"]:
            out.append(f'<circle cx="{zh["x"]}" cy="{zh["y"]}" r="{zh["d"] / 2}" fill="#0c1117" stroke="#64748b" stroke-width="0.5"/>')

        # Top & bottom courtyard brackets ONLY (never crosses side pads or zip-tie holes!)
        x0, x1 = x - w / 2.0, x + w / 2.0
        y0, y1 = y - h / 2.0, y + h / 2.0
        gap_half = 5.5 if c["zip_tie"] else 0.0
        if gap_half > 0:
            out.append(f'<line x1="{x0}" y1="{y0}" x2="{x - gap_half}" y2="{y0}" stroke="#f8fafc" stroke-width="0.7" opacity="0.85"/>')
            out.append(f'<line x1="{x + gap_half}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="#f8fafc" stroke-width="0.7" opacity="0.85"/>')
            out.append(f'<line x1="{x0}" y1="{y1}" x2="{x - gap_half}" y2="{y1}" stroke="#f8fafc" stroke-width="0.7" opacity="0.85"/>')
            out.append(f'<line x1="{x + gap_half}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="#f8fafc" stroke-width="0.7" opacity="0.85"/>')
        else:
            out.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="#f8fafc" stroke-width="0.7" opacity="0.85"/>')
            out.append(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="#f8fafc" stroke-width="0.7" opacity="0.85"/>')

        for p in c["pads_a"] + c["pads_b"]:
            out.append(f'<circle cx="{p["x"]}" cy="{p["y"]}" r="2.6" fill="#e2b857"/>')
            out.append(f'<circle cx="{p["x"]}" cy="{p["y"]}" r="0.9" fill="#0c1117"/>')

        # Place white ref/value cleanly clear of pads (y ± 4.2 mm) and zip-tie holes
        if h >= 24.0:
            out.append(f'<text x="{x}" y="{y - 5.2}" font-size="3.9" font-weight="700" font-family="ui-monospace,monospace" text-anchor="middle" fill="#f8fafc">{c["ref"]} {c["value_txt"]}</text>')
            if c["type"] == "L":
                out.append(f'<text x="{x}" y="{y + 8.0}" font-size="3.2" font-family="ui-monospace,monospace" text-anchor="middle" fill="#f8fafc" opacity="0.85">{c["orient"]}</text>')
        else:
            out.append(f'<text x="{x}" y="{y - h / 2 - 2.2}" font-size="3.7" font-weight="700" font-family="ui-monospace,monospace" text-anchor="middle" fill="#f8fafc">{c["ref"]} {c["value_txt"]}</text>')
    out.append("</svg>")
    return "\n".join(out)


def _gcoord(val_mm: float) -> int:
    return int(round(val_mm * 10000))  # Gerber FSLAX44Y44 mm


def _gerber_header(title: str, apertures: list[str]) -> list[str]:
    return [
        f"G04 Speaker Designer Universal XO PCB - {title}*",
        "%FSLAX44Y44*%",
        "%MOMM*%",
        "%LPD*%",
        *apertures,
    ]


def _gerber_copper(board: dict[str, Any], layer: str) -> str:
    H = board["board_h"]
    lines = _gerber_header(layer, [
        "%ADD10C,5.2000*%",        # Multi-pitch PTH lead pad (5.2 mm OD / 1.8 mm drill -> 1.7 mm ring)
        "%ADD11R,6.4000X6.4000*%", # Heavy terminal pad (6.4 mm / 2.2 mm drill -> 2.1 mm ring)
        "%ADD12C,1.8000*%",        # Stitching via pad (1.8 mm OD / 0.8 mm drill -> 0.5 mm ring)
        "%ADD13C,3.5000*%",        # Mid/Tweeter 2-oz trace (3.5 mm -> ~9.8 A @ dT 10C)
        "%ADD14C,4.5000*%",        # Pad-bridge / GND drop 2-oz trace
        "%ADD15C,6.0000*%",        # Woofer / IN+ 2-oz power trace (6.0 mm -> ~14.5 A @ dT 10C)
        "%ADD16C,6.5000*%",        # Main B.Cu GND bus rail
    ])
    lines.append("D10*")
    for c in board["components"]:
        for p in c["pads_a"] + c["pads_b"]:
            lines.append(f"X{_gcoord(p['x'])}Y{_gcoord(H - p['y'])}D03*")
    lines.append("D11*")
    for tm in board["terminals"]:
        lines.append(f"X{_gcoord(tm['x'])}Y{_gcoord(H - tm['y'])}D03*")
    lines.append("D12*")
    for v in board.get("vias", []):
        lines.append(f"X{_gcoord(v['x'])}Y{_gcoord(H - v['y'])}D03*")
    for tr in board["tracks"]:
        if tr["layer"] != layer:
            continue
        if tr["w"] >= 6.2:
            ap = "D16*"
        elif tr["w"] >= 5.0:
            ap = "D15*"
        elif tr["w"] >= 4.0:
            ap = "D14*"
        else:
            ap = "D13*"
        lines.append(ap)
        lines.append(f"X{_gcoord(tr['x1'])}Y{_gcoord(H - tr['y1'])}D02*")
        lines.append(f"X{_gcoord(tr['x2'])}Y{_gcoord(H - tr['y2'])}D01*")
    lines.append("M02*")
    return "\n".join(lines) + "\n"


def _gerber_mask(board: dict[str, Any], side: str) -> str:
    H = board["board_h"]
    lines = _gerber_header(f"{side}_Mask", ["%ADD10C,5.4000*%", "%ADD11R,6.6000X6.6000*%"])
    lines.append("D10*")
    for c in board["components"]:
        for p in c["pads_a"] + c["pads_b"]:
            lines.append(f"X{_gcoord(p['x'])}Y{_gcoord(H - p['y'])}D03*")
    lines.append("D11*")
    for tm in board["terminals"]:
        lines.append(f"X{_gcoord(tm['x'])}Y{_gcoord(H - tm['y'])}D03*")
    lines.append("M02*")
    return "\n".join(lines) + "\n"


def _gerber_outline(board: dict[str, Any]) -> str:
    W, H = board["board_w"], board["board_h"]
    lines = _gerber_header("Edge_Cuts", ["%ADD10C,0.1500*%"])
    lines += [
        "D10*",
        f"X{_gcoord(0)}Y{_gcoord(0)}D02*",
        f"X{_gcoord(W)}Y{_gcoord(0)}D01*",
        f"X{_gcoord(W)}Y{_gcoord(H)}D01*",
        f"X{_gcoord(0)}Y{_gcoord(H)}D01*",
        f"X{_gcoord(0)}Y{_gcoord(0)}D01*",
        "M02*",
    ]
    return "\n".join(lines) + "\n"


def _stroke_text_gerber(text: str, cx: float, cy_up: float, h_mm: float = 2.4, align: str = "center") -> list[str]:
    """Emit RS-274X D02/D01 vector strokes for legible PCB silkscreen text (Y-up mm coords)."""
    s = text.upper().replace("µ", "U").replace("Ω", "R").replace("×", "X")
    scale = h_mm / 6.0
    char_adv = 5.4 * scale
    total_w = max(0.0, len(s) * char_adv - 1.4 * scale)
    if align == "center":
        x0 = cx - total_w / 2.0
    elif align == "right":
        x0 = cx - total_w
    else:
        x0 = cx
    y0 = cy_up - h_mm / 2.0
    out: list[str] = []
    for idx, ch in enumerate(s):
        strokes = _GLYPHS.get(ch)
        if not strokes:
            continue
        ox = x0 + idx * char_adv
        for poly in strokes:
            if len(poly) < 2:
                continue
            out.append(f"X{_gcoord(ox + poly[0][0] * scale)}Y{_gcoord(y0 + poly[0][1] * scale)}D02*")
            for px, py in poly[1:]:
                out.append(f"X{_gcoord(ox + px * scale)}Y{_gcoord(y0 + py * scale)}D01*")
    return out


def _gerber_silk(board: dict[str, Any]) -> str:
    W, H = board["board_w"], board["board_h"]
    lines = _gerber_header("F_SilkS", ["%ADD10C,0.2000*%", "%ADD11C,0.2800*%"])
    # Notched horizontal courtyard lines strictly clear of pads and zip-tie holes
    lines.append("D10*")
    for c in board["components"]:
        x, y_up, w, h = c["x"], H - c["y"], c["w"], c["h"]
        x0, x1 = x - w / 2, x + w / 2
        y_lo, y_hi = y_up - h / 2, y_up + h / 2
        gap = 5.5 if c["zip_tie"] else 0.0
        for yy in (y_lo, y_hi):
            if gap > 0:
                lines += [
                    f"X{_gcoord(x0)}Y{_gcoord(yy)}D02*", f"X{_gcoord(x - gap)}Y{_gcoord(yy)}D01*",
                    f"X{_gcoord(x + gap)}Y{_gcoord(yy)}D02*", f"X{_gcoord(x1)}Y{_gcoord(yy)}D01*",
                ]
            else:
                lines += [f"X{_gcoord(x0)}Y{_gcoord(yy)}D02*", f"X{_gcoord(x1)}Y{_gcoord(yy)}D01*"]

    # Crisp vector silkscreen text placed strictly clear of all pads and NPTH holes
    lines.append("D11*")
    for c in board["components"]:
        x, y_up, h = c["x"], H - c["y"], c["h"]
        lbl = f"{c['ref']} {c['silk_val']}"
        if h >= 24.0:
            lines.extend(_stroke_text_gerber(lbl, x, y_up + 5.8, 2.2, "center"))
            if c["type"] == "L":
                lines.extend(_stroke_text_gerber(c["orient"], x, y_up - 6.8, 1.8, "center"))
        else:
            lines.extend(_stroke_text_gerber(lbl, x, y_up + h / 2 + 2.8, 2.0, "center"))

    for tm in board["terminals"]:
        tx = tm["x"] + 5.2 if tm["kind"].startswith("in") else tm["x"] - 5.2
        al = "left" if tm["kind"].startswith("in") else "right"
        lines.extend(_stroke_text_gerber(tm["ref"], tx, H - tm["y"], 2.2, al))

    lines.extend(_stroke_text_gerber(f"SPEAKER DESIGNER XO 2OZ CU {W:.0f}X{H:.0f}MM", 16.0, 3.8, 2.0, "left"))
    lines.append("M02*")
    return "\n".join(lines) + "\n"


def _excellon_pth(board: dict[str, Any]) -> str:
    """Plated through-holes ONLY (vias Ø0.8, multi-pitch leads Ø1.8, terminals Ø2.2)."""
    H = board["board_h"]
    lines = ["M48", "; Plated Through-Holes (PTH)", "METRIC,TZ", "T1C0.800", "T2C1.800", "T3C2.200", "%"]
    if board.get("vias"):
        lines.append("T1")
        for v in board["vias"]:
            lines.append(f"X{v['x']:.3f}Y{H - v['y']:.3f}")
    lines.append("T2")
    for c in board["components"]:
        for p in c["pads_a"] + c["pads_b"]:
            lines.append(f"X{p['x']:.3f}Y{H - p['y']:.3f}")
    lines.append("T3")
    for tm in board["terminals"]:
        lines.append(f"X{tm['x']:.3f}Y{H - tm['y']:.3f}")
    lines.append("M30")
    return "\n".join(lines) + "\n"


def _excellon_npth(board: dict[str, Any]) -> str:
    """Non-plated mechanical holes ONLY (corner M4 Ø4.2, zip-tie Ø4.5)."""
    H = board["board_h"]
    lines = ["M48", "; Non-Plated Mechanical Holes (NPTH)", "METRIC,TZ", "T1C4.200", "T2C4.500", "%", "T1"]
    for mh in board["mount_holes"]:
        lines.append(f"X{mh['x']:.3f}Y{H - mh['y']:.3f}")
    zips = [zh for c in board["components"] for zh in c["zip_holes"]]
    if zips:
        lines.append("T2")
        for zh in zips:
            lines.append(f"X{zh['x']:.3f}Y{H - zh['y']:.3f}")
    lines.append("M30")
    return "\n".join(lines) + "\n"


def _write_gerber_set(zf: zipfile.ZipFile, board: dict[str, Any], prefix: str = "") -> None:
    st = board["stats"]
    readme = (
        f"Speaker Designer — {board.get('name', 'Universal Crossover PCB')}\n"
        f"Board size: {board['board_w']:.1f} x {board['board_h']:.1f} mm\n"
        f"\nFab Settings (JLCPCB / PCBWay / Eurocircuits):\n"
        f"  - Layers: 2 (FR-4, 1.6 mm)\n"
        f"  - Copper weight: 2 oz (70 um) — bass/IN+ 6.0 mm ({st['bass_amp_2oz']} A @ dT 10C, ~{st['dcr_per_100mm_mohm']} mOhm/100mm)\n"
        f"  - Mid/Tweeter traces: 3.5 mm ({st['mid_amp_2oz']} A @ dT 10C); GND bus: 6.5 mm B.Cu\n"
        f"  - Surface finish: HASL lead-free or ENIG\n"
        f"\nDrill Files (separated per fab DFM rules):\n"
        f"  - Drill_PTH.xln  : Plated holes — T1 0.8mm stitching vias ({st['via_count']}x), T2 1.8mm component leads, T3 2.2mm terminals\n"
        f"  - Drill_NPTH.xln : Non-plated mechanical holes — T1 4.2mm M4 corners, T2 4.5mm zip-tie pairs\n"
        f"\nEstimated 5-pcs batch cost (2 oz + EU shipping): ~EUR {st['est_pcb_eur']:.0f}\n"
    )
    zf.writestr(f"{prefix}F_Cu.gtl", _gerber_copper(board, "F.Cu"))
    zf.writestr(f"{prefix}B_Cu.gbl", _gerber_copper(board, "B.Cu"))
    zf.writestr(f"{prefix}F_Mask.gts", _gerber_mask(board, "F"))
    zf.writestr(f"{prefix}B_Mask.gbs", _gerber_mask(board, "B"))
    zf.writestr(f"{prefix}F_SilkS.gto", _gerber_silk(board))
    zf.writestr(f"{prefix}Edge_Cuts.gm1", _gerber_outline(board))
    zf.writestr(f"{prefix}Drill_PTH.xln", _excellon_pth(board))
    zf.writestr(f"{prefix}Drill_NPTH.xln", _excellon_npth(board))
    zf.writestr(f"{prefix}README_FAB.txt", readme)


def universal_pcb_gerber_zip(board: dict[str, Any]) -> bytes:
    """Option 2: Fab-ready Gerber RS-274X + separate PTH/NPTH Excellon Drill ZIP (single board or per-driver folders)."""
    buf = io.BytesIO()
    boards = _board_list(board)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if len(boards) == 1:
            _write_gerber_set(zf, boards[0], "")
        else:
            for b in boards:
                _write_gerber_set(zf, b, f"{b['slug']}/")
    return buf.getvalue()


def universal_pcb_kicad(board: dict[str, Any]) -> str:
    """Option 2: Editable KiCad 8 .kicad_pcb file (uses primary board when single; for multi-board passes individual board)."""
    board = _board_list(board)[0]
    W, H = board["board_w"], board["board_h"]
    nets = sorted({tr["net"] for tr in board["tracks"]} | {tm["net"] for tm in board["terminals"]})
    net_id = {n: i + 1 for i, n in enumerate(nets)}
    lines = [
        '(kicad_pcb (version 20240108) (generator "speaker-designer")',
        '  (general (thickness 1.6))',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (44 "Edge.Cuts" user)',
        '  )',
        '  (net 0 "")',
    ]
    for n, nid in net_id.items():
        lines.append(f'  (net {nid} "{n}")')

    lines.append(f'  (gr_rect (start 0 0) (end {W} {H}) (stroke (width 0.15) (type solid)) (fill none) (layer "Edge.Cuts"))')
    lines.append(f'  (gr_text "SPEAKER DESIGNER XO · 2 OZ CU · {W:.0f}x{H:.0f}MM" (at 16 {H - 4:.1f}) (layer "F.SilkS") (effects (font (size 1.8 1.8) (thickness 0.28)) (justify left)))')

    for tr in board["tracks"]:
        nid = net_id.get(tr["net"], 0)
        lines.append(f'  (segment (start {tr["x1"]} {tr["y1"]}) (end {tr["x2"]} {tr["y2"]}) (width {tr["w"]}) (layer "{tr["layer"]}") (net {nid}))')

    for v in board.get("vias", []):
        nid = net_id.get(v["net"], 0)
        lines.append(f'  (via (at {v["x"]} {v["y"]}) (size {v["pad"]}) (drill {v["d"]}) (layers "F.Cu" "B.Cu") (net {nid}))')

    for c in board["components"]:
        x, y, w, h = c["x"], c["y"], c["w"], c["h"]
        val_txt = f"{c['silk_val']} ({c['orient']})" if c["type"] == "L" else c["silk_val"]
        ref_y = -5.5 if h >= 24.0 else (-h / 2 - 2.8)
        val_y = 7.0 if h >= 24.0 else (h / 2 + 2.8)
        lines.append(f'  (footprint "SpeakerDesigner:XO_{c["type"]}" (layer "F.Cu") (at {x} {y})')
        lines.append(f'    (fp_text reference "{c["ref"]}" (at 0 {ref_y:.2f}) (layer "F.SilkS") (effects (font (size 1.8 1.8) (thickness 0.28))))')
        lines.append(f'    (fp_text value "{val_txt}" (at 0 {val_y:.2f}) (layer "F.SilkS") (effects (font (size 1.5 1.5) (thickness 0.24))))')
        gap = 5.5 if c["zip_tie"] else 0.0
        for yy in (-h / 2, h / 2):
            if gap > 0:
                lines.append(f'    (fp_line (start {-w / 2:.2f} {yy:.2f}) (end {-gap:.2f} {yy:.2f}) (stroke (width 0.2) (type solid)) (layer "F.SilkS"))')
                lines.append(f'    (fp_line (start {gap:.2f} {yy:.2f}) (end {w / 2:.2f} {yy:.2f}) (stroke (width 0.2) (type solid)) (layer "F.SilkS"))')
            else:
                lines.append(f'    (fp_line (start {-w / 2:.2f} {yy:.2f}) (end {w / 2:.2f} {yy:.2f}) (stroke (width 0.2) (type solid)) (layer "F.SilkS"))')
        for idx, p in enumerate(c["pads_a"]):
            nid = net_id.get(p["net"], 0)
            lines.append(f'    (pad "A{idx + 1}" thru_hole circle (at {p["x"] - x:.2f} {p["y"] - y:.2f}) (size 5.2 5.2) (drill 1.8) (layers "*.Cu" "*.Mask") (net {nid} "{p["net"]}"))')
        for idx, p in enumerate(c["pads_b"]):
            nid = net_id.get(p["net"], 0)
            lines.append(f'    (pad "B{idx + 1}" thru_hole circle (at {p["x"] - x:.2f} {p["y"] - y:.2f}) (size 5.2 5.2) (drill 1.8) (layers "*.Cu" "*.Mask") (net {nid} "{p["net"]}"))')
        for zh in c["zip_holes"]:
            lines.append(f'    (pad "" np_thru_hole circle (at {zh["x"] - x:.2f} {zh["y"] - y:.2f}) (size {zh["d"]} {zh["d"]}) (drill {zh["d"]}) (layers "*.Cu" "*.Mask"))')
        lines.append('  )')

    for tm in board["terminals"]:
        nid = net_id.get(tm["net"], 0)
        lines.append(f'  (footprint "SpeakerDesigner:Term" (layer "F.Cu") (at {tm["x"]} {tm["y"]})')
        lines.append(f'    (fp_text reference "{tm["ref"]}" (at 0 -4.8) (layer "F.SilkS") (effects (font (size 1.8 1.8) (thickness 0.28))))')
        lines.append(f'    (pad "1" thru_hole rect (at 0 0) (size 6.4 6.4) (drill 2.2) (layers "*.Cu" "*.Mask") (net {nid} "{tm["net"]}"))')
        lines.append('  )')

    for i, mh in enumerate(board["mount_holes"]):
        lines.append(f'  (footprint "SpeakerDesigner:MountM4" (layer "F.Cu") (at {mh["x"]} {mh["y"]})')
        lines.append(f'    (pad "M{i + 1}" np_thru_hole circle (at 0 0) (size {mh["d"]} {mh["d"]}) (drill {mh["d"]}) (layers "*.Cu" "*.Mask"))')
        lines.append('  )')

    lines.append(')')
    return "\n".join(lines) + "\n"
