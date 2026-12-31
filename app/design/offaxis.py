"""What reaches the room, not only the listener: the off-axis curves of CTA-2034 from the fast box model.

Angle groups and sphere weights follow open implementations of CTA-2034-A (the standard itself is not free to read).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from ..physics.directivity import box_transfer
from .system import simulate_ways
from .utils import smooth_db

Direction = tuple[str, int]  # ("h" or "v", degrees); + is towards the right / up
WINDOW: list[Direction] = [("h", a) for a in (0, 10, -10, 20, -20, 30, -30)] + [("v", 10), ("v", -10)]
REFLECTIONS: dict[str, list[Direction]] = {
    "floor": [("v", a) for a in (-20, -30, -40)],
    "ceiling": [("v", a) for a in (40, 50, 60)],
    "front": [("h", a) for a in (0, 10, -10, 20, -20, 30, -30)],
    "side": [("h", s * a) for a in (40, 50, 60, 70, 80) for s in (1, -1)],
    "rear": [("h", s * a) for a in range(90, 180, 10) for s in (1, -1)] + [("h", 180)],
}
ORBITS: list[Direction] = [("h", a) for a in range(-170, 181, 10)] + [("v", a) for a in range(-170, 180, 10) if a]
IN_ROOM_SHARE = {"window": 0.12, "early": 0.44, "power": 0.44}
POINTS = 120
CHART_MIN_HZ = 100.0


def sphere_weight(angle: int) -> float:
    """Share of the sphere that one 10 degree measuring point stands for."""
    def cap(edge: float) -> float:
        return math.asin(math.sin(math.radians(edge)) ** 2) / math.pi
    a = min(abs(angle), 180 - abs(angle))
    if a == 0:
        return cap(5) / 4
    return (1 - 2 * cap(85)) / 4 if a == 90 else (cap(a + 5) - cap(a - 5)) / 4


def _point(direction: Direction, axis_x: float, axis_y: float, distance: float) -> tuple[float, float, float]:
    plane, angle = direction
    aside, ahead = distance * math.sin(math.radians(angle)), distance * math.cos(math.radians(angle))
    return (axis_x + aside, axis_y, ahead) if plane == "h" else (axis_x, axis_y + aside, ahead)


def pressures(r: dict[str, Any], ways: list[dict[str, Any]], directions: list[Direction], use: np.ndarray) -> np.ndarray:
    """|p|^2 of the whole speaker, shape (directions, frequencies in `use`)."""
    d, g = r["design"], r["geometry"]
    pos, sim = d["layout"]["positions"], d["sim"]
    freqs = tuple(np.array(r["curves"]["f"])[use].tolist())
    axis_y = sim["listen_y_mm"] if sim.get("listen_y_mm") is not None else pos["tweeter"]["y"]
    points = tuple(_point(a, pos["tweeter"]["x"], axis_y, float(sim["distance_mm"])) for a in directions)
    total = np.zeros((len(points), len(freqs)), dtype=complex)
    for w in ways:
        places = pos[w["role"]] if w["role"] == "woofer" else [pos[w["role"]]]
        depth = 0.0 if w["role"] == "tweeter" else 0.33 * w["drv"].depth_mm
        path = sum(box_transfer(freqs, g["baffle_w"], g["baffle_h"], p["x"], p["y"], depth, w["drv"].piston_radius, points)
                   for p in places) / len(places)
        total += path * (w["sim"].p_per_volt * w["H"])[use] * sim["vin"] * w["polarity"]
    return np.abs(total) ** 2


def window_ripple_db(r: dict[str, Any], ways: list[dict[str, Any]], band: tuple[float, float]) -> float:
    """Unevenness (standard deviation) of the listening window: seats left, right, above and below the axis."""
    f = np.array(r["curves"]["f"])
    use = (f >= band[0]) & (f <= band[1])
    return float(np.std(smooth_db(f[use], _db(pressures(r, ways, WINDOW, use).mean(axis=0)), 6)))


def _db(power: np.ndarray) -> np.ndarray:
    return 10 * np.log10(np.maximum(power, 1e-30) / (2e-5) ** 2)


def off_axis(design: dict[str, Any]) -> dict[str, Any]:
    if design.get("system") == "sub":
        raise ValueError("a subwoofer radiates equally in all directions: off-axis curves are only for full-range speakers")
    r, ways = simulate_ways({**design, "sim": {**(design.get("sim") or {}), "points": POINTS}})
    f = np.array(r["curves"]["f"])
    use = f >= CHART_MIN_HZ
    f = f[use]
    power = dict(zip(ORBITS, pressures(r, ways, ORBITS, use)))

    def mean(group: list[Direction]) -> np.ndarray:
        return np.mean([power[a] for a in group], axis=0)

    weights = np.array([sphere_weight(a) for _, a in ORBITS])
    curves = {"on_axis": power[("h", 0)], "window": mean(WINDOW), "early": np.mean([mean(g) for g in REFLECTIONS.values()], axis=0),
              "power": np.average(np.array(list(power.values())), axis=0, weights=weights)}
    curves["in_room"] = sum(share * curves[name] for name, share in IN_ROOM_SHARE.items())
    out = {name: smooth_db(f, _db(c), 6) for name, c in curves.items()}
    mid = (f >= 300) & (f <= 10000)
    slope = np.polyfit(np.log2(f[mid]), out["in_room"][mid], 1)[0]
    window = out["window"][mid]
    return {"f": f.tolist(), **{name: c.tolist() for name, c in out.items()}, "directivity": (out["window"] - out["power"]).tolist(),
            "window_deviation_db": round(float(window.max() - window.min()) / 2, 1), "in_room_slope_db_oct": round(float(slope), 2)}
