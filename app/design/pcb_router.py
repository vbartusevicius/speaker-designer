"""Two-layer copper router for the crossover PCB, plus the design-rule check that gates fabrication exports.

A* on a coarse grid connects each net's plated pads while keeping clear of foreign copper and unplated holes.
`check_copper` re-derives shorts and open nets from the finished geometry, independently of the search.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Any

import numpy as np

LAYERS = ("F.Cu", "B.Cu")
GRID_MM = 1.5
ROUTE_CLEARANCE_MM = 0.8
MIN_CLEARANCE_MM = 0.4
EDGE_MM = 1.0
LEAD_PAD_R = 2.6
TERMINAL_HALF = 3.2
VIA_DRILL_MM, VIA_PAD_MM, VIA_OFFSET_MM = 0.8, 1.8, 0.9
BRIDGE_W, SIGNAL_W, POWER_W, GND_W = 4.5, 3.5, 6.0, 6.5
BEND_COST, VIA_COST = 4.0, 20.0
MAX_ORDERINGS = 12

Point = tuple[float, float]
Node = tuple[int, int, int]  # layer, column, row
_STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


@dataclass(frozen=True)
class Shape:
    """Copper or hole as a round-ended line: every point within `r` of segment a-b. `net` is None for a hole."""

    net: str | None
    layers: tuple[int, ...]
    a: Point
    b: Point
    r: float
    label: str


def _track_width(net: str) -> float:
    if net == "GND":
        return GND_W
    return POWER_W if net == "IN+" or net.startswith("W_") else SIGNAL_W


def _pad_rows(board: dict[str, Any]) -> list[list[dict[str, Any]]]:
    return [pads for c in board["components"] for pads in (c["pads_a"], c["pads_b"])]


def _fixed_shapes(board: dict[str, Any]) -> list[Shape]:
    both = (0, 1)
    out = [Shape(p["net"], both, (p["x"], p["y"]), (p["x"], p["y"]), LEAD_PAD_R, f"{c['ref']} pad")
           for c in board["components"] for p in c["pads_a"] + c["pads_b"]]
    # A square pad is covered by its circumscribed circle: slightly strict, never optimistic.
    out += [Shape(t["net"], both, (t["x"], t["y"]), (t["x"], t["y"]), TERMINAL_HALF * math.sqrt(2), f"terminal {t['ref']}")
            for t in board["terminals"]]
    holes = board["mount_holes"] + [z for c in board["components"] for z in c["zip_holes"]]
    out += [Shape(None, both, (h["x"], h["y"]), (h["x"], h["y"]), h["d"] / 2, "unplated hole") for h in holes]
    return out


def _track_shape(t: dict[str, Any]) -> Shape:
    return Shape(t["net"], (LAYERS.index(t["layer"]),), (t["x1"], t["y1"]), (t["x2"], t["y2"]), t["w"] / 2, "track")


def _via_shape(v: dict[str, Any]) -> Shape:
    return Shape(v["net"], (0, 1), (v["x"], v["y"]), (v["x"], v["y"]), v["pad"] / 2, "via")


def _track(net: str, layer: int, a: Point, b: Point, w: float) -> dict[str, Any]:
    return {"net": net, "x1": round(a[0], 2), "y1": round(a[1], 2), "x2": round(b[0], 2), "y2": round(b[1], 2),
            "w": w, "layer": LAYERS[layer]}


def _point_segment(p: Point, a: Point, b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dy * dy
    t = 0.0 if length2 == 0 else min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def gap_mm(s: Shape, t: Shape) -> float:
    """Edge-to-edge distance; negative when the shapes overlap."""
    crossing = (_cross(s.a, s.b, t.a) * _cross(s.a, s.b, t.b) < 0) and (_cross(t.a, t.b, s.a) * _cross(t.a, t.b, s.b) < 0)
    centre = 0.0 if crossing else min(_point_segment(s.a, t.a, t.b), _point_segment(s.b, t.a, t.b),
                                      _point_segment(t.a, s.a, s.b), _point_segment(t.b, s.a, s.b))
    return centre - s.r - t.r


class _Router:
    def __init__(self, board: dict[str, Any]) -> None:
        self.board = board
        self.fixed = _fixed_shapes(board)
        self.cols = int((board["board_w"] - 2 * EDGE_MM) / GRID_MM) + 1
        self.rows = int((board["board_h"] - 2 * EDGE_MM) / GRID_MM) + 1
        self.anchors: dict[str, list[Point]] = {}
        self.bridges: list[dict[str, Any]] = []
        for pads in _pad_rows(board):
            net, y = pads[0]["net"], pads[0]["y"]
            xs = sorted(p["x"] for p in pads)
            self.bridges += [_track(net, layer, (xs[0], y), (xs[-1], y), BRIDGE_W) for layer in (0, 1)]
            self.anchors.setdefault(net, []).append(((xs[0] + xs[-1]) / 2, y))
        for t in board["terminals"]:
            self.anchors.setdefault(t["net"], []).append((t["x"], t["y"]))

    def xy(self, col: int, row: int) -> Point:
        return EDGE_MM + col * GRID_MM, EDGE_MM + row * GRID_MM

    def _near(self, p: Point) -> tuple[int, int]:
        col, row = round((p[0] - EDGE_MM) / GRID_MM), round((p[1] - EDGE_MM) / GRID_MM)
        return min(max(col, 0), self.cols - 1), min(max(row, 0), self.rows - 1)

    def _blocked(self, net: str, width: float, shapes: list[Shape]) -> np.ndarray:
        mask = np.zeros((2, self.cols, self.rows), dtype=bool)
        border = math.ceil(width / 2 / GRID_MM)
        mask[:, :border, :] = mask[:, -border:, :] = mask[:, :, :border] = mask[:, :, -border:] = True
        for s in shapes:
            if s.net == net:
                continue
            reach = s.r + width / 2 + ROUTE_CLEARANCE_MM
            c0, r0 = self._near((min(s.a[0], s.b[0]) - reach, min(s.a[1], s.b[1]) - reach))
            c1, r1 = self._near((max(s.a[0], s.b[0]) + reach, max(s.a[1], s.b[1]) + reach))
            x = EDGE_MM + np.arange(c0, c1 + 1)[:, None] * GRID_MM
            y = EDGE_MM + np.arange(r0, r1 + 1)[None, :] * GRID_MM
            dx, dy = s.b[0] - s.a[0], s.b[1] - s.a[1]
            t = np.clip(((x - s.a[0]) * dx + (y - s.a[1]) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            hit = np.hypot(x - s.a[0] - t * dx, y - s.a[1] - t * dy) < reach
            for layer in s.layers:
                mask[layer, c0:c1 + 1, r0:r1 + 1] |= hit
        return mask

    def _search(self, starts: set[Node], goals: set[Node], blocked: np.ndarray) -> list[Node] | None:
        gx = [g[1] for g in goals]
        gy = [g[2] for g in goals]
        x0, x1, y0, y1 = min(gx), max(gx), min(gy), max(gy)

        def remaining(c: int, r: int) -> int:
            return max(x0 - c, 0, c - x1) + max(y0 - r, 0, r - y1)

        State = tuple[Node, int]
        best: dict[State, float] = {(s, -1): 0.0 for s in starts}
        came: dict[State, State] = {}
        heap: list[tuple[float, float, State]] = [(remaining(s[1], s[2]), 0.0, (s, -1)) for s in sorted(starts)]
        heapq.heapify(heap)
        while heap:
            _, cost, state = heapq.heappop(heap)
            if cost > best[state]:
                continue
            (layer, c, r), heading = state
            if (layer, c, r) in goals:
                path = [state[0]]
                while state in came:
                    state = came[state]
                    path.append(state[0])
                return path[::-1]
            moves = [((layer, c + dc, r + dr), i, 1.0 + (BEND_COST if heading not in (-1, i) else 0.0))
                     for i, (dc, dr) in enumerate(_STEPS)]
            moves.append(((1 - layer, c, r), -1, VIA_COST))
            for node, new_heading, step in moves:
                l2, c2, r2 = node
                if not (0 <= c2 < self.cols and 0 <= r2 < self.rows) or (blocked[l2, c2, r2] and node not in goals):
                    continue
                nxt = (node, new_heading)
                total = cost + step
                if total < best.get(nxt, math.inf):
                    best[nxt] = total
                    came[nxt] = state
                    heapq.heappush(heap, (total + remaining(c2, r2), total, nxt))
        return None

    def _emit(self, net: str, path: list[Node], width: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        tracks, vias = [], []
        start = path[0]
        for prev, cur, nxt in zip(path, path[1:], [*path[2:], None]):
            if prev[0] != cur[0]:
                x, y = self.xy(cur[1], cur[2])
                # Four stitched vias share the bass current; a single 0.8 mm barrel would run hot.
                vias += [{"x": round(x + sx * VIA_OFFSET_MM, 2), "y": round(y + sy * VIA_OFFSET_MM, 2),
                          "d": VIA_DRILL_MM, "pad": VIA_PAD_MM, "net": net} for sx in (-1, 1) for sy in (-1, 1)]
                start = cur
                continue
            turns = nxt is None or nxt[0] != cur[0] or (nxt[1] - cur[1], nxt[2] - cur[2]) != (cur[1] - prev[1], cur[2] - prev[2])
            if turns:
                tracks.append(_track(net, cur[0], self.xy(start[1], start[2]), self.xy(cur[1], cur[2]), width))
                start = cur
        return tracks, vias

    def _route_net(self, net: str, shapes: list[Shape]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]] | None:
        points = sorted(set(self.anchors[net]), key=lambda p: (p[1], p[0]))
        width = _track_width(net)
        blocked = self._blocked(net, width, shapes)
        tracks: list[dict[str, Any]] = []
        vias: list[dict[str, Any]] = []
        nodes = {p: self._near(p) for p in points}
        tree: set[Node] = {(layer, *nodes[points[0]]) for layer in (0, 1)}
        todo = points[1:]
        for p, (c, r) in nodes.items():
            if self.xy(c, r) != p and len(points) > 1:
                tracks += [_track(net, layer, p, self.xy(c, r), min(width, BRIDGE_W)) for layer in (0, 1)]
        while todo:
            goals = {(layer, *nodes[p]) for p in todo for layer in (0, 1)}
            path = self._search(tree, goals, blocked)
            if path is None:
                return None
            new_tracks, new_vias = self._emit(net, path, width)
            tracks += new_tracks
            vias += new_vias
            tree |= set(path)
            reached = path[-1][1:]
            tree |= {(layer, *reached) for layer in (0, 1)}
            todo = [p for p in todo if nodes[p] != reached]
        return tracks, vias

    def run(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Route every net; a net that finds no way is moved to the front and the board is routed again."""
        order = sorted(self.anchors, key=lambda n: (n == "GND", n == "IN+", len(self.anchors[n]), n))
        partial: tuple[list[dict[str, Any]], list[dict[str, Any]]] = (self.bridges, [])
        for _ in range(MAX_ORDERINGS):
            tracks = list(self.bridges)
            vias: list[dict[str, Any]] = []
            failed = None
            for net in order:
                shapes = self.fixed + [_track_shape(t) for t in tracks] + [_via_shape(v) for v in vias]
                routed = self._route_net(net, shapes)
                if routed is None:
                    failed = net
                    break
                tracks += routed[0]
                vias += routed[1]
            if failed is None:
                return tracks, vias
            partial = (tracks, vias)
            if order[0] == failed:
                break
            order = [failed, *(n for n in order if n != failed)]
        return partial


def check_copper(board: dict[str, Any]) -> list[str]:
    """Shorts, too-small gaps and unconnected pads found in the finished copper. Empty means safe to fabricate."""
    shapes = _fixed_shapes(board) + [_track_shape(t) for t in board["tracks"]] + [_via_shape(v) for v in board["vias"]]
    group = list(range(len(shapes)))

    def root(i: int) -> int:
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    problems: set[str] = set()
    for i, s in enumerate(shapes):
        for j in range(i + 1, len(shapes)):
            t = shapes[j]
            if (s.net is None and t.net is None) or not set(s.layers) & set(t.layers):
                continue
            gap = gap_mm(s, t)
            if s.net == t.net:
                if gap < 0:
                    group[root(i)] = root(j)
            elif gap < MIN_CLEARANCE_MM:
                problems.add(f"{s.net or s.label} is too close to {t.net or t.label}")
    islands: dict[str, set[int]] = {}
    for i, s in enumerate(shapes):
        if s.net is not None:
            islands.setdefault(s.net, set()).add(root(i))
    problems |= {f"{net} is not fully connected" for net, roots in islands.items() if len(roots) > 1}
    return sorted(problems)


def route_board(board: dict[str, Any]) -> None:
    """Fill the board's tracks and vias and record what the design-rule check found."""
    board["tracks"], board["vias"] = _Router(board).run()
    board["copper_problems"] = check_copper(board)
