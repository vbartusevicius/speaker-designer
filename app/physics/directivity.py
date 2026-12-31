"""Fast off-axis model of a driver on a box: piston beaming + first-order edge waves, all the way round.

Extends `baffle.diffraction` to any direction: each edge element radiates more towards its own side, and the
direct sound fades out as the listener passes the plane of the baffle.
Checked against 3D BEM (tests/data/bem_polar_reference.json, 100-1000 Hz): about 1 dB rms up to 75 degrees,
1.3 dB beside the box and up to 3 dB behind it. Good for averages, not for reading one rear angle.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from scipy.special import j1

from .baffle import _perimeter
from .constants import C

EDGE_STEP_M = 0.006
SHADOW_COS = 0.7  # |cos(angle)| where the direct sound is fully on or fully gone; fitted to the BEM reference


def piston_beaming(ka_sin: np.ndarray) -> np.ndarray:
    x = np.maximum(ka_sin, 1e-6)
    return 2 * j1(x) / x


@lru_cache(maxsize=256)
def box_transfer(freqs: tuple[float, ...], width_mm: float, height_mm: float, x_mm: float, y_mm: float, depth_offset_mm: float,
                 piston_radius_m: float, points_mm: tuple[tuple[float, float, float], ...]) -> np.ndarray:
    """Complex pressure at each point relative to the same source at 1 m in half space; shape (points, freqs).

    Points use baffle coordinates, z towards the listener. Do not modify the returned (cached) array."""
    k = 2 * math.pi * np.array(freqs) / C
    src = np.array([x_mm, y_mm]) / 1000.0
    corners = np.array([[0, 0], [width_mm, 0], [width_mm, height_mm], [0, height_mm]], dtype=float) / 1000.0
    edge, seg_a, seg_b = _perimeter(corners, EDGE_STEP_M)
    va, vb = seg_a - src, seg_b - src
    weight = np.abs(np.arctan2(va[:, 0] * vb[:, 1] - va[:, 1] * vb[:, 0], (va * vb).sum(1)))
    weight /= weight.sum()
    to_edge = np.hypot(*(edge - src).T)
    outward = (edge - src) / to_edge[:, None]
    ka = k * piston_radius_m
    edge_level = 1.0 / np.sqrt(1.0 + ka ** 4 / 16.0)
    out = np.empty((len(points_mm), len(k)), dtype=complex)
    for i, point in enumerate(points_mm):
        p = np.array(point) / 1000.0
        from_edge = p[:2] - edge
        e = np.sqrt((from_edge ** 2).sum(1) + p[2] ** 2)
        side = (from_edge * outward).sum(1) / e
        offset = p[:2] - src
        l0 = math.sqrt(float(offset @ offset) + p[2] ** 2)
        waves = (np.exp(-1j * np.outer(k, to_edge + e - l0)) * weight * (l0 / e) * (1 + side)).sum(axis=1) * edge_level
        lit = 0.5 * (1 + float(np.clip(p[2] / l0 / SHADOW_COS, -1, 1)))
        direct = piston_beaming(ka * math.hypot(*offset) / l0)
        path = l0 + depth_offset_mm / 1000.0 * p[2] / l0
        out[i] = (lit * direct + (0.5 - lit) * waves) / l0 * np.exp(-1j * k * path)
    return out
