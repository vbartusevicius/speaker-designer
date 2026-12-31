"""Measured driver data (FRD = frequency response, ZMA = impedance), as published by manufacturers
or exported from REW / ARTA / VituixCAD.  Text format: frequency, value[, phase] per line;
comment/header lines are ignored.  Missing phase (or all-zero phase, common in published files)
is replaced by the minimum phase computed from the magnitude (Hilbert transform via the cepstrum).
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any, Callable

import numpy as np

from ..physics.constants import P_REF
from ..physics.driver import Driver
from .files import write_text_atomic

KINDS = ("frd", "zma")
SETUPS = ("infinite_baffle", "in_cabinet")  # datasheet curves / the driver measured in its own box
TIMING_BAND = {"tweeter": (3000.0, 15000.0)}
DEFAULT_TIMING_BAND = (400.0, 4000.0)
MAX_DELAY_S = 0.02  # microphone 7 m away
DELAY_WARN_MS = 0.15  # about 50 mm of path


def root() -> Path:
    return Path(os.environ.get("MEASUREMENTS_PATH", Path(__file__).resolve().parents[2] / "userdata" / "measurements"))


def parse(text: str) -> dict:
    f, a, ph = [], [], []
    for line in text.splitlines():
        parts = [p for p in re.split(r"[\s,;]+", line.strip()) if p]
        try:
            nums = [float(p) for p in parts[:3]]
        except ValueError:
            continue
        if len(nums) < 2 or nums[0] <= 0:
            continue
        f.append(nums[0]); a.append(nums[1]); ph.append(nums[2] if len(nums) > 2 else 0.0)
    if len(f) < 10:
        raise ValueError("need at least 10 data lines: frequency, value[, phase]")
    order = np.argsort(f)
    fa, aa, pha = np.array(f)[order], np.array(a)[order], np.array(ph)[order]
    return {"f": fa.tolist(), "a": aa.tolist(), "phase": pha.tolist(), "has_phase": bool(np.any(np.abs(pha) > 0.5))}


def save(driver_id: str, kind: str, text: str, meta: dict | None = None) -> dict:
    if kind not in KINDS:
        raise ValueError("kind must be frd or zma")
    data = parse(text)
    d = root() / re.sub(r"[^A-Za-z0-9_.-]", "_", driver_id)
    write_text_atomic(d / f"{kind}.json", json.dumps({**data, "meta": meta or {}}))
    return summary(driver_id)


def delete(driver_id: str, kind: str) -> bool:
    p = root() / re.sub(r"[^A-Za-z0-9_.-]", "_", driver_id) / f"{kind}.json"
    if p.exists():
        p.unlink()
        return True
    return False


def load(driver_id: str, kind: str) -> dict | None:
    p = root() / re.sub(r"[^A-Za-z0-9_.-]", "_", driver_id) / f"{kind}.json"
    return json.loads(p.read_text()) if p.exists() else None


def review(m: dict, kind: str, drv: Driver) -> list[dict[str, str]]:
    """Plain-language findings about an uploaded file; "warn" means the design may come out wrong."""
    f, a = np.array(m["f"]), np.array(m["a"])
    out: list[dict[str, str]] = []

    def say(level: str, msg: str) -> None:
        out.append({"level": level, "msg": msg})

    if len(f) / max(math.log2(f[-1] / f[0]), 0.1) < 12:
        say("warn", "Fewer than 12 points per octave: narrow peaks and dips are lost. Export 1/24 octave or finer.")
    if kind == "zma":
        _review_impedance(f, a, drv, say)
    else:
        _review_response(m, f, a, drv, say)
    if not any(x["level"] == "warn" for x in out):
        say("ok", "No problem found in this file.")
    return out


def _review_impedance(f: np.ndarray, a: np.ndarray, drv: Driver, say: Callable[[str, str], None]) -> None:
    lowest = float(a.min())
    if not 0.85 * drv.Re <= lowest <= 1.8 * drv.Re:
        say("warn", f"Lowest impedance is {lowest:.1f} ohm but this driver's coil is {drv.Re:.1f} ohm: wrong driver, "
                    "wrong units, or an uncalibrated jig.")
    bass = f < 4 * drv.Fs
    if f[0] > drv.Fs / 1.5 or not bass.any():
        say("warn", f"The file starts at {f[0]:.0f} Hz, too high to show the resonance near {drv.Fs:.0f} Hz.")
        return
    peak = float(f[bass][np.argmax(a[bass])])
    if abs(peak / drv.Fs - 1) > 0.15:
        say("info", f"Highest bass impedance is at {peak:.0f} Hz, the datasheet resonance is {drv.Fs:.0f} Hz. Normal if the driver "
                    "was in a box. If it was in free air, its real values differ: check the box again.")


def _review_response(m: dict, f: np.ndarray, a: np.ndarray, drv: Driver, say: Callable[[str, str], None]) -> None:
    lo, hi = max(drv.fmin, 300.0 if drv.role != "tweeter" else 0.0), drv.fmax
    if f[0] > 1.5 * lo or f[-1] < hi / 1.5:
        say("warn", f"The file covers {f[0]:.0f}-{f[-1]:.0f} Hz but this driver is used from about {lo:.0f} to {hi:.0f} Hz. "
                    "Outside the file the last value is repeated.")
    middle = (f >= 1.3 * lo) & (f <= max(hi / 1.5, 1.6 * lo))
    if middle.any():
        level = float(np.median(a[middle]))
        if level < 50:
            say("warn", f"Typical level is {level:.0f}: this looks like an impedance file or a relative (0 dB) curve, not SPL.")
        elif abs(level - drv.sens_db) > 4:
            say("warn", f"Typical level is {level:.0f} dB but the datasheet says {drv.sens_db:.0f} dB at 2.83 V / 1 m. Scale the file "
                        "to 2.83 V and 1 m, or the crossover levels will be wrong.")
    if not m["has_phase"]:
        say("info", "No phase in the file: phase is calculated from the curve. Good enough for most single drivers.")
        return
    delay_ms = excess_delay_s(m, timing_band(drv.role)) * 1000
    if abs(delay_ms) > DELAY_WARN_MS:
        say("info", f"The phase contains {delay_ms:.2f} ms of travel time (about {abs(delay_ms) * 343:.0f} mm). It was removed: "
                    "driver distances are taken from your layout.")


def reviews(driver_id: str, drv: Driver) -> dict[str, list[dict[str, str]]]:
    return {k: review(m, k, drv) for k in KINDS if (m := load(driver_id, k))}


def data_basis(measured: dict[str, list[str]], roles: list[str], passive: bool) -> dict[str, Any]:
    """What the result rests on, in one word and one sentence of advice."""
    full = [r for r in roles if set(measured.get(r, [])) == {"response", "impedance"}]
    if len(full) == len(roles):
        return {"level": "measured", "text": "Based on uploaded measurements of every driver."}
    missing = ", ".join(r for r in roles if r not in full)
    advice = ("Buy the drivers and build the box first. Buy crossover parts only after measuring." if passive
              else "Expect to adjust levels and EQ after measuring.")
    if any(measured.values()):
        return {"level": "partly measured", "text": f"Still from datasheet values: {missing}. {advice}"}
    return {"level": "datasheet", "text": f"Every driver is modelled from datasheet values, not measured. {advice}"}


def summary(driver_id: str) -> dict:
    out = {}
    for k in KINDS:
        m = load(driver_id, k)
        out[k] = None if m is None else {"points": len(m["f"]), "f_min": m["f"][0], "f_max": m["f"][-1],
                                         "has_phase": m["has_phase"], **m.get("meta", {})}
    return out


def minimum_phase(f: np.ndarray, mag_db: np.ndarray, fs: float = 96000.0, n: int = 1 << 15) -> np.ndarray:
    """Minimum phase (radians) at f for the given magnitude, via the folded real cepstrum."""
    fl = np.linspace(0, fs / 2, n // 2 + 1)
    lf = np.log(np.maximum(fl, fl[1]))
    lx = np.log(f)
    mag = np.interp(lf, lx, mag_db)
    # continue the measured slope (dB per ln-f) over the last octave beyond both ends, capped at 40 dB of roll-off
    lo = lx < lx[0] + math.log(2)
    hi = lx > lx[-1] - math.log(2)
    s_lo = np.polyfit(lx[lo], mag_db[lo], 1)[0] if lo.sum() > 2 else 0.0
    s_hi = np.polyfit(lx[hi], mag_db[hi], 1)[0] if hi.sum() > 2 else 0.0
    below, above = lf < lx[0], lf > lx[-1]
    mag[below] = np.maximum(mag_db[0] + s_lo * (lf[below] - lx[0]), mag_db[0] - 40)
    mag[above] = np.maximum(mag_db[-1] + s_hi * (lf[above] - lx[-1]), mag_db[-1] - 40)
    logm = mag / 20.0 * math.log(10)
    full = np.concatenate([logm, logm[-2:0:-1]])
    cep = np.fft.ifft(full).real
    w = np.zeros(n)
    w[0] = 1
    w[1:n // 2] = 2
    w[n // 2] = 1
    hmin = np.fft.fft(cep * w)
    phase = np.unwrap(np.imag(hmin[: n // 2 + 1]))
    return np.interp(f, fl, phase)


def excess_delay_s(m: dict, band: tuple[float, float]) -> float:
    """Sound travel time left in the phase: the straight-line part beyond the driver's own minimum phase."""
    mf = np.array(m["f"])
    use = (mf >= band[0]) & (mf <= band[1])
    if not m["has_phase"] or use.sum() < 8:
        return 0.0
    w = 2 * math.pi * mf[use]
    extra = np.radians(m["phase"])[use] - minimum_phase(mf, np.array(m["a"]))[use]
    # Points are often too far apart to unwrap the phase, so look for the delay that lines all of them up.
    delays = np.arange(-MAX_DELAY_S / 10, MAX_DELAY_S, 1 / (8 * band[1]))
    best = float(delays[np.argmax(np.abs(np.exp(1j * (extra + np.outer(delays, w))).sum(axis=1)))])
    return best - float(np.polyfit(w, np.unwrap(extra + w * best), 1)[0])


def timing_band(role: str) -> tuple[float, float]:
    return TIMING_BAND.get(role, DEFAULT_TIMING_BAND)


def response(m: dict, f: np.ndarray, vin: float = 2.83, band: tuple[float, float] = DEFAULT_TIMING_BAND) -> np.ndarray:
    """Complex pressure (Pa at 1 m for vin) on the simulation grid; magnitude flat-extrapolated at the ends.

    Travel time is removed from the phase: the simulation adds each driver's distance from its position on the baffle."""
    mf, ma = np.array(m["f"]), np.array(m["a"])
    db = np.interp(np.log(f), np.log(mf), ma)
    ph = (np.interp(np.log(f), np.log(mf), np.unwrap(np.radians(m["phase"]) + 2 * math.pi * mf * excess_delay_s(m, band)))
          if m["has_phase"] else minimum_phase(f, db))
    return P_REF * 10 ** (db / 20) * (vin / 2.83) * np.exp(1j * ph)


def impedance(m: dict, f: np.ndarray) -> np.ndarray:
    mf, za = np.array(m["f"]), np.array(m["a"])
    mag = np.interp(np.log(f), np.log(mf), za)
    ph = np.radians(np.interp(np.log(f), np.log(mf), m["phase"])) if m["has_phase"] else np.zeros_like(f)
    return mag * np.exp(1j * ph)


def merge_low(model: np.ndarray, meas: np.ndarray, f: np.ndarray, f_merge: float) -> np.ndarray:
    """Use the box model below f_merge (it knows the box/port), the measurement above; the model is
    level-matched in a 1/3-octave band around f_merge and cross-faded over one octave."""
    band = (f > f_merge / 1.26) & (f < f_merge * 1.26)
    if band.any():
        gain = np.median(np.abs(meas[band])) / max(np.median(np.abs(model[band])), 1e-30)
        rot = np.exp(1j * np.median(np.angle(meas[band] / model[band])))
        model = model * gain * rot
    t = np.clip(np.log2(f / (f_merge / math.sqrt(2))), 0, 1)
    return model * (1 - t) + meas * t
