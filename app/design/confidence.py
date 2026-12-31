"""How far a simulated response can be trusted: how much normal driver and part variation moves it."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np

from ..physics.driver import Driver
from . import drivers_db
from .system import Variant, simulate_design

RUNS = 40
# Two-sigma spreads. Parts: shop tolerances. Drivers: assumed typical production spread, not a published figure.
PART_TOL = {"C": 0.05, "L": 0.03, "R": 0.05}
SUSPENSION_TOL, MOTOR_TOL, RE_TOL, LE_TOL, SENS_TOL_DB = 0.25, 0.10, 0.05, 0.10, 1.0
ASSUMPTIONS = ("Capacitors ±5 %, coils ±3 %, resistors ±5 %. Drivers: suspension stiffness ±25 %, motor strength ±10 % "
               "(about ±1 dB of level), voice coil ±5 %, tweeter level ±1 dB (assumed typical spread). The band holds 9 of 10 simulated speakers. "
               "It does not cover errors in the model or a wrong datasheet.")


def _vary_driver(drv: Driver, rng: np.random.Generator) -> Driver:
    """Softer suspension lowers Fs and both Q factors and raises Vas together, as in real drivers."""
    soft, motor, re, le = (1 + tol / 2 * rng.standard_normal() for tol in (SUSPENSION_TOL, MOTOR_TOL, RE_TOL, LE_TOL))
    soft = max(soft, 0.5)
    return replace(drv, Fs=drv.Fs * soft ** -0.5, Qms=drv.Qms * soft ** -0.5, Qes=drv.Qes * soft ** -0.5 * re / motor ** 2,
                   Vas_L=None if drv.Vas_L is None else drv.Vas_L * soft, Re=drv.Re * re, Le_mH=drv.Le_mH * le,
                   sens_db=drv.sens_db + SENS_TOL_DB / 2 * rng.standard_normal())


def _vary_network(network: list[tuple[str, str, Any]], rng: np.random.Generator) -> list[tuple[str, str, Any]]:
    def part(kind: str, value: float) -> float:
        return value * (1 + PART_TOL[kind] / 2 * float(rng.standard_normal()))
    return [(pos, kind, (part("R", v[0]), part("C", v[1])) if kind == "RC" else part(kind, v)) for pos, kind, v in network]


def spread(design: dict[str, Any], runs: int = RUNS) -> dict[str, Any]:
    """Build the same design many times with slightly different drivers and parts; box, port and settings stay fixed."""
    if design.get("system") == "sub":
        raise ValueError("the build spread is only calculated for full-range speakers")
    base = simulate_design({**design, "sim": {**(design.get("sim") or {}), "points": 160}})
    fixed = base["design"]
    chosen = {role: drivers_db.require(d["id"]) for role, d in base["drivers"].items() if d}
    rng = np.random.default_rng(1)  # fixed seed: the same design always shows the same band
    curves, f3, deviation = [], [], []
    for _ in range(runs):
        r = simulate_design(fixed, variant=Variant({role: _vary_driver(d, rng) for role, d in chosen.items()},
                                                   {role: _vary_network(n, rng) for role, n in base["_networks"].items()}))
        curves.append(r["curves"]["sum_smoothed"])
        f3.append(r["metrics"]["woofer_f3_hz"])
        deviation.append(r["metrics"]["deviation_db"])
    low, high = np.percentile(curves, [5, 95], axis=0)
    ends = lambda values: [round(float(v), 1) for v in np.percentile(values, [5, 95])]
    return {"f": base["curves"]["f"], "low": low.tolist(), "high": high.tolist(), "runs": runs,
            "f3_hz": ends(f3), "deviation_db": ends(deviation), "assumptions": ASSUMPTIONS}
