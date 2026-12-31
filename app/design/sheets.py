"""Cutting plan: place rectangular panels on standard sheets using only straight, edge-to-edge saw cuts."""
from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
from typing import Any

from .utils import bounded

SHEET_W_MM, SHEET_H_MM = 2440.0, 1220.0
KERF_MM = 4.0
EDGE_TRIM_MM = 10.0
SVG_GAP_MM = 120.0


@dataclass
class Strip:
    """A full-width rip across the sheet; its panels are then cross-cut one by one."""

    y: float
    height: float
    used_w: float = 0.0


@dataclass
class Sheet:
    thickness: float
    strips: list[Strip] = field(default_factory=list)
    placed: list[dict[str, Any]] = field(default_factory=list)


def _panels(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    wood = [p for p in parts if p["t"] > 0 and not p.get("template")]
    return [{"name": p["name"], "w": float(p["w"]), "h": float(p["h"]), "t": float(p["t"])} for p in wood for _ in range(p["qty"])]


def _place(sheet: Sheet, panel: dict[str, Any], w: float, h: float, usable_w: float, usable_h: float, kerf: float) -> bool:
    for strip in sheet.strips:
        if h <= strip.height and strip.used_w + w <= usable_w:
            break
    else:
        y = sheet.strips[-1].y + sheet.strips[-1].height + kerf if sheet.strips else 0.0
        if y + h > usable_h or w > usable_w:
            return False
        strip = Strip(y, h)
        sheet.strips.append(strip)
    sheet.placed.append({"name": panel["name"], "x": EDGE_TRIM_MM + strip.used_w, "y": EDGE_TRIM_MM + strip.y, "w": w, "h": h})
    strip.used_w += w + kerf
    return True


def cutting_plan(parts: list[dict[str, Any]], sheet_w: float = SHEET_W_MM, sheet_h: float = SHEET_H_MM, kerf: float = KERF_MM,
                 rotate: bool = True) -> dict[str, Any]:
    """Tallest panels first, each into the first strip with room. `rotate=False` keeps the grain direction of plywood.

    shortcut: first-fit strips waste a little more than an optimal nest, replace when users ask to save sheets."""
    sheet_w, sheet_h = bounded("sheet width", sheet_w, 300, 5000), bounded("sheet height", sheet_h, 300, 5000)
    kerf = bounded("saw kerf", kerf, 0, 20)
    usable_w, usable_h = sheet_w - 2 * EDGE_TRIM_MM, sheet_h - 2 * EDGE_TRIM_MM
    sheets: list[Sheet] = []
    too_big: list[str] = []
    oriented = []
    for panel in _panels(parts):
        w, h = panel["w"], panel["h"]
        if rotate and (h > w or w > usable_w) and h <= usable_w and w <= usable_h:
            w, h = h, w
        oriented.append((panel, w, h))
    for panel, w, h in sorted(oriented, key=lambda o: (-o[0]["t"], -o[2], -o[1])):
        if w > usable_w or h > usable_h:
            too_big.append(f"{panel['name']} ({panel['w']:.0f} x {panel['h']:.0f} mm)")
            continue
        if not any(s.thickness == panel["t"] and _place(s, panel, w, h, usable_w, usable_h, kerf) for s in sheets):
            sheets.append(Sheet(panel["t"]))
            _place(sheets[-1], panel, w, h, usable_w, usable_h, kerf)
    area = sheet_w * sheet_h
    return {"sheet_w": sheet_w, "sheet_h": sheet_h, "kerf": kerf, "too_big": sorted(set(too_big)),
            "sheets": [{"t": s.thickness, "used_pct": round(100 * sum(p["w"] * p["h"] for p in s.placed) / area),
                        "placed": s.placed} for s in sheets]}


def plan_svg(plan: dict[str, Any]) -> str:
    w, h = plan["sheet_w"], plan["sheet_h"]
    out = []
    for i, sheet in enumerate(plan["sheets"]):
        top = i * (h + SVG_GAP_MM) + SVG_GAP_MM
        out.append(f'<text x="0" y="{top - 25}" font-size="55">Sheet {i + 1}: {w:g} x {h:g} x {sheet["t"]:g} mm, {sheet["used_pct"]} % used</text>'
                   f'<rect x="0" y="{top}" width="{w}" height="{h}" fill="#fff" stroke="#333" stroke-width="4"/>')
        for p in sheet["placed"]:
            size = max(14.0, min(34.0, p["h"] / 3, 1.7 * p["w"] / (len(p["name"]) + 1)))
            cx, cy = p["x"] + p["w"] / 2, top + p["y"] + p["h"] / 2
            out.append(f'<rect x="{p["x"]:.1f}" y="{top + p["y"]:.1f}" width="{p["w"]:.1f}" height="{p["h"]:.1f}" fill="#e9dcc3" stroke="#6b4e16" stroke-width="2"/>'
                       f'<text x="{cx:.1f}" y="{cy:.1f}" font-size="{size:.0f}" text-anchor="middle">{escape(p["name"])}</text>'
                       f'<text x="{cx:.1f}" y="{cy + size:.1f}" font-size="{size * 0.85:.0f}" text-anchor="middle">{p["w"]:.0f} x {p["h"]:.0f}</text>')
    total = len(plan["sheets"]) * (h + SVG_GAP_MM) + SVG_GAP_MM
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 0 {w + 40} {total}" font-family="sans-serif" fill="#222">'
            + "".join(out) + "</svg>")


def cnc_order_note(parts: list[dict[str, Any]]) -> str:
    """One page to send to a CNC shop together with the DXF."""
    lines = ["# CNC order note", "", "- File: all_panels.dxf, drawn 1:1 in millimetres. Text is only on the TEXT layer.",
             "- One layer per operation; the depth is in the layer name, measured from the top face.",
             "- OUTLINE = panel edge. CUT_THROUGH = holes. POCKET_x.xMM = flat recess. DRILL_x.xMM = pilot hole, 15 mm deep.",
             "- CHAMFER_REAR is cut from the back: turn the panel over.",
             "- Inner corners of square cut-outs may keep the radius of the cutter.",
             "- Please ask before nesting parts of different thickness. Quantities below are for the whole order.",
             "", "| Part | Quantity | Size (mm) | Thickness (mm) | Material |", "|---|---|---|---|---|"]
    lines += [f"| {p['name']} | {p['qty']} | {p['w']:.1f} x {p['h']:.1f} | {p['t']:g} | {p['material']} |"
              for p in parts if p["t"] > 0 and not p.get("template")]
    lines += ["", "Before ordering: measure the real drivers. Cut panels are made to order and usually cannot be returned.", ""]
    return "\n".join(lines)
