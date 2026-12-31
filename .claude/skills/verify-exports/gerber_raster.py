"""Redraw exported crossover Gerbers as pixels and prove that every net is one island of copper, apart from all others."""
from __future__ import annotations

import io
import re
import sys
import zipfile

import numpy as np
from scipy.ndimage import label

sys.path.insert(0, "/srv")
from app.design import xoboard  # noqa: E402
from app.design.system import simulate_design  # noqa: E402

PX_PER_MM = 6
DESIGNS = {
    "default": {},
    "bookshelf": {"cabinet": {"mode": "free", "outer_w": 240, "outer_h": 390, "outer_d": 300},
                  "drivers": {"woofer": {"id": "dayton-rs150-8"}, "mid": None, "tweeter": {"id": "sb-sb26adc-c000-4"}}},
    "tower": {"cabinet": {"mode": "free", "outer_w": 280, "outer_h": 1200, "outer_d": 340},
              "drivers": {"woofer": {"id": "dayton-rs225-8", "count": 2}}},
}


def draw(gerber: str, width: float, height: float) -> np.ndarray:
    grid = np.zeros((int(height * PX_PER_MM) + 1, int(width * PX_PER_MM) + 1), dtype=bool)
    yy, xx = np.mgrid[0:grid.shape[0], 0:grid.shape[1]] / PX_PER_MM
    apertures: dict[str, tuple[str, float]] = {}
    shape, half, last = "C", 0.0, (0.0, 0.0)
    for line in gerber.splitlines():
        if m := re.match(r"%ADD(\d+)([CR]),([\d.]+)", line):
            apertures[m[1]] = (m[2], float(m[3]) / 2)
        elif m := re.match(r"D(\d\d)\*", line):
            shape, half = apertures[m[1]]
        elif m := re.match(r"X(-?\d+)Y(-?\d+)D0([123])\*", line):
            x, y = int(m[1]) / 1e4, int(m[2]) / 1e4
            x0, y0 = last if m[3] == "1" else (x, y)
            last = (x, y)
            if m[3] == "2":
                continue
            rows = slice(max(0, int((min(y, y0) - half) * PX_PER_MM) - 1), int((max(y, y0) + half) * PX_PER_MM) + 2)
            cols = slice(max(0, int((min(x, x0) - half) * PX_PER_MM) - 1), int((max(x, x0) + half) * PX_PER_MM) + 2)
            px, py = xx[rows, cols], yy[rows, cols]
            if shape == "R":
                grid[rows, cols] |= np.maximum(abs(px - x), abs(py - y)) <= half
                continue
            dx, dy = x - x0, y - y0
            t = np.clip(((px - x0) * dx + (py - y0) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            grid[rows, cols] |= np.hypot(px - x0 - t * dx, py - y0 - t * dy) <= half
    return grid


def problems(board: dict) -> list[str]:
    height = board["board_h"]
    files = zipfile.ZipFile(io.BytesIO(xoboard.universal_pcb_gerber_zip(board)))
    layers = [label(draw(files.read(n).decode(), board["board_w"], height))[0] for n in ("F_Cu.gtl", "B_Cu.gbl")]
    parent: dict[tuple[int, int], tuple[int, int]] = {}

    def island(layer: int, x: float, y: float) -> tuple[int, int]:
        return layer, int(layers[layer][round((height - y) * PX_PER_MM), round(x * PX_PER_MM)])

    def root(i: tuple[int, int]) -> tuple[int, int]:
        while parent.setdefault(i, i) != i:
            i = parent[i]
        return i

    plated = [p for c in board["components"] for p in c["pads_a"] + c["pads_b"]] + board["terminals"] + board["vias"]
    for p in plated:
        parent[root(island(0, p["x"], p["y"]))] = root(island(1, p["x"], p["y"]))
    owners: dict[tuple[int, int], set[str]] = {}
    for p in plated:
        owners.setdefault(root(island(0, p["x"], p["y"])), set()).add(p["net"])
    found = [f"short between {sorted(nets)}" for nets in owners.values() if len(nets) > 1]
    if len(owners) > len({p["net"] for p in plated}):
        found.append("a net is broken into separate pieces")
    holes = board["mount_holes"] + [h for c in board["components"] for h in c["zip_holes"]]
    rim = ((0, 0), (0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5))
    if any(island(k, h["x"] + dx * h["d"], h["y"] + dy * h["d"])[1] for h in holes for k in (0, 1) for dx, dy in rim):
        found.append("copper reaches an unplated hole")
    return found


def main() -> int:
    failed = 0
    for name, design in DESIGNS.items():
        result = simulate_design({**design, "crossover": {"mode": "passive"}})
        for split in ("single", "per_driver"):
            for board in xoboard.layout_crossover_boards(result, split)["boards"]:
                found = problems(board)
                failed += bool(found)
                print(name, split, board["name"], "; ".join(found) or "OK", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
