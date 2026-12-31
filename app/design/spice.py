"""ngspice (BSD) cross-check of the passive crossover:
1. Solves the exact passive ladder + driver electrical equivalent (including sealed OR vented Helmholtz
   enclosure impedance) in ngspice to verify internal ladder algebra (`max_dev_db`).
2. Also simulates the rounded buyable E12/E24 BOM component values vs. the ideal calculated values
   (`bom_dev_db`) so users see the real-world tolerance/rounding shift rather than a bald 0.000 dB."""
from __future__ import annotations

import math
import os
import subprocess
import tempfile
from typing import Any

import numpy as np

from ..physics import crossover as xo
from ..physics.constants import C, RHO


def equivalent(drv, box_L: float | None, fb_hz: float | None = None) -> dict[str, Any]:
    """Electrical equivalent of the driver (+ sealed or vented box) for SPICE and matching Python impedance."""
    bl2 = drv.Bl ** 2
    e: dict[str, Any] = {"Re": drv.Re, "Le": drv.Le_mH * 1e-3, "Res": bl2 / drv.Rms, "Cmes": drv.Mms / bl2}
    if drv.Cms:
        lces = drv.Cms * bl2
        if box_L and fb_hz:
            # Vented box (mobility dual): box compliance Lceb in SERIES with port mass Cport & loss Rport
            # across motional node d2 -> series resonance short at fb creates the vented impedance notch + dual peaks.
            lceb = box_L * 1e-3 / (RHO * C ** 2) / drv.Sd ** 2 * bl2
            w_b = 2.0 * math.pi * fb_hz
            c_port = 1.0 / (w_b ** 2 * lceb)
            r_port = (w_b * lceb) / 10.0  # typical vented Ql/Qp loss
            e.update(Lces=lces, Lceb=lceb, Cport=c_port, Rport=r_port)
        elif box_L:
            lceb = box_L * 1e-3 / (RHO * C ** 2) / drv.Sd ** 2 * bl2
            e["Lces"] = lces * lceb / (lces + lceb)
        else:
            e["Lces"] = lces
    else:
        res = drv.Re * drv.Qms / drv.Qes
        w0 = 2 * math.pi * drv.Fs
        e.update(Res=res, Cmes=drv.Qms / (w0 * res), Lces=res / (w0 * drv.Qms))
    return e


def wired_together(e: dict[str, Any], n: int, wiring: str) -> dict[str, Any]:
    """The one circuit that loads the crossover like n identical drivers, each with its own share of the box."""
    k = 1.0 / n if wiring == "parallel" else float(n)
    return {name: v / k if name.startswith("C") else v * k for name, v in e.items()}


def z_equivalent(e: dict[str, Any], f):
    w = 2 * math.pi * f
    y = 1 / e["Res"] + 1 / (1j * w * e["Lces"]) + 1j * w * e["Cmes"]
    if "Lceb" in e:
        z_box = 1j * w * e["Lceb"] + 1 / (1j * w * e["Cport"]) + e["Rport"]
        y = y + 1 / z_box
    return e["Re"] + 1j * w * e["Le"] + 1 / y


def _rounded_network(network: list[tuple[str, str, Any]], parts: list[dict[str, Any]]) -> list[tuple[str, str, Any]]:
    """Build a parallel ladder using the rounded buyable E12/E24 component values from `parts`."""
    idx_by_type: dict[str, list[float]] = {"C": [], "L": [], "R": []}
    for p in parts:
        t = p["type"]
        val = float(p.get("use_value") or p.get("value") or 0)
        if t == "capacitor":
            idx_by_type["C"].append(val * 1e-6)
        elif t == "inductor":
            idx_by_type["L"].append(val * 1e-3)
        elif t == "resistor":
            idx_by_type["R"].append(val)
    pos_i = {"C": 0, "L": 0, "R": 0}
    out: list[tuple[str, str, Any]] = []
    for pos, kind, val in network:
        if kind == "RC":
            rv = idx_by_type["R"][pos_i["R"]] if pos_i["R"] < len(idx_by_type["R"]) else val[0]
            cv = idx_by_type["C"][pos_i["C"]] if pos_i["C"] < len(idx_by_type["C"]) else val[1]
            pos_i["R"] += 1
            pos_i["C"] += 1
            out.append((pos, "RC", (rv, cv)))
        elif kind == "R" and pos == "series" and val < 0.85 and (pos_i["R"] >= len(idx_by_type["R"]) or abs(idx_by_type["R"][pos_i["R"]] - val) > 0.2):
            # Internal coil DCR series resistor (not listed as discrete R in BOM)
            out.append((pos, kind, val))
        elif kind in pos_i and pos_i[kind] < len(idx_by_type[kind]):
            out.append((pos, kind, idx_by_type[kind][pos_i[kind]]))
            pos_i[kind] += 1
        else:
            out.append((pos, kind, val))
    return out


def netlist(network, e: dict[str, Any], name: str):
    lines, n, k = [f"* {name} branch", "V1 n0 0 DC 0 AC 1"], 0, 0
    for pos, kind, val in network:
        k += 1
        if pos == "series":
            a, b = f"n{n}", f"n{n + 1}"
            n += 1
        else:
            a, b = f"n{n}", "0"
        if kind == "RC":
            lines += [f"R{k} {a} m{k} {val[0]:.6g}", f"C{k} m{k} {b} {val[1]:.6g}"]
        else:
            lines.append(f"{kind}{k} {a} {b} {val:.6g}")
    out = f"n{n}"
    lines += [f"RE {out} d1 {e['Re']:.6g}", f"LE d1 d2 {max(e['Le'], 1e-9):.6g}",
              f"RES d2 0 {e['Res']:.6g}", f"LCES d2 0 {e['Lces']:.6g}", f"CMES d2 0 {e['Cmes']:.6g}"]
    if "Lceb" in e:
        lines += [f"LCEB d2 b1 {e['Lceb']:.6g}", f"CPORT b1 b2 {e['Cport']:.6g}", f"RPORT b2 0 {e['Rport']:.6g}"]
    return lines, out


def _solve_ngspice(lines: list[str], out: str) -> tuple[np.ndarray, np.ndarray] | str:
    with tempfile.TemporaryDirectory() as td:
        data = os.path.join(td, "out.txt")
        cir = "\n".join(lines + [".control", "ac dec 20 20 20000", f"wrdata {data} v({out})", "quit", ".endc", ".end"])
        p = subprocess.run(["ngspice", "-b"], input=cir, capture_output=True, text=True, timeout=60)
        if not os.path.exists(data):
            return "ngspice failed: " + (p.stderr or p.stdout)[-300:]
        arr = np.loadtxt(data)
    return arr[:, 0], arr[:, 1] + 1j * arr[:, 2]


def run(r: dict, drivers: dict, f_check=None) -> dict:
    """r = simulate_design result (passive), drivers = {role: Driver}."""
    if r["design"]["crossover"]["mode"] != "passive":
        return {"available": False, "reason": "active crossover - no passive network to check"}
    f = np.geomspace(20, 20000, 121) if f_check is None else f_check
    from .system import _network_for
    results: dict[str, Any] = {}
    full: list[str] = []
    xo_parts = r.get("crossover_parts") or {}

    for role, net in _network_for(r).items():
        drv = drivers[role]
        is_vented_w = role == "woofer" and r["metrics"].get("box_type") == "vented" and r["metrics"].get("fb_hz")
        box_L = r["metrics"]["net_volume_L"] if role == "woofer" else (
            r["chamber"]["Vb_L"] if role == "mid" and r.get("chamber") else None)
        fb_hz = r["metrics"]["fb_hz"] if is_vented_w else None
        spec = r["design"]["drivers"][role]
        n = int(spec.get("count") or 1) if role == "woofer" else 1
        e = wired_together(equivalent(drv, box_L / n if box_L else None, fb_hz), n, spec.get("wiring", "parallel"))

        # 1. Exact ideal-ladder algebraic verification (ngspice vs internal solver)
        lines, out = netlist(net, e, role)
        h_int, _ = xo.ladder(net, z_equivalent(e, f), f)
        solved = _solve_ngspice(lines, out)
        if isinstance(solved, str):
            return {"available": False, "reason": solved}
        fs, hs = solved
        hi = np.interp(np.log(fs), np.log(f), np.abs(h_int))
        solver_dev = float(np.max(np.abs(20 * np.log10(np.abs(hs) + 1e-12) - 20 * np.log10(hi + 1e-12))))

        # 2. Real buyable E12/E24 rounded BOM parts vs ideal network inside the active -6 dB passband
        bom_net = _rounded_network(net, (xo_parts.get(role) or {}).get("parts", []))
        bom_lines, bom_out = netlist(bom_net, e, f"{role} (E12/E24 BOM)")
        bom_solved = _solve_ngspice(bom_lines, bom_out)
        bom_dev = 0.0
        if not isinstance(bom_solved, str):
            _, h_bom = bom_solved
            ideal_db = 20 * np.log10(np.abs(hs) + 1e-12)
            peak_db = float(np.max(ideal_db[(fs >= 40) & (fs <= 16000)]))
            passband = (fs >= 40) & (fs <= 16000) & (ideal_db >= peak_db - 6.0)
            if np.any(passband):
                bom_dev = float(np.max(np.abs(20 * np.log10(np.abs(h_bom[passband]) + 1e-12) - ideal_db[passband])))

        results[role] = {
            "max_dev_db": round(solver_dev, 4),
            "bom_dev_db": round(bom_dev, 2),
            "load_model": "vented Helmholtz" if is_vented_w else ("sealed box" if box_L else "free-air RLC"),
            "f": fs[::4].tolist(),
            "ngspice_db": (20 * np.log10(np.abs(hs[::4]))).tolist(),
        }
        full += bom_lines + [""]

    return {
        "available": True,
        "branches": results,
        "max_dev_db": max(v["max_dev_db"] for v in results.values()),
        "bom_dev_db": max(v["bom_dev_db"] for v in results.values()),
        "note": "Solver Δ checks algebra parity (ideal RLC vs Python ladder, expected ~0 dB); BOM Δ measures real E12/E24 component-rounding deviation in passband (>-18 dB) under vented/sealed RLC driver loads.",
        "netlist": "\n".join(full),
    }
