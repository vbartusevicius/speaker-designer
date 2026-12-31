"""DSP settings of a design, and files for miniDSP, CamillaDSP and Equalizer APO.

`settings()` is the only source: the settings table on screen, BUILD.md and every file are written from it.
"""
from __future__ import annotations

import io
import math
import zipfile
from dataclasses import dataclass
from typing import Any

MINIDSP_RATES = (48000, 96000)
MINIDSP_CROSSOVER_BIQUADS = 8  # the crossover block only accepts a file that sets all of them
SECTION_Q = {"LR4": (math.sqrt(0.5), math.sqrt(0.5)), "LR2": (0.5,), "BW2": (math.sqrt(0.5),)}
KIND_NAME = {"LR4": "Linkwitz-Riley 24 dB/oct", "LR2": "Linkwitz-Riley 12 dB/oct", "BW2": "Butterworth 12 dB/oct"}
APO_CHANNELS = (("L", "R"), ("RL", "RR"), ("SL", "SR"))


@dataclass(frozen=True)
class Section:
    """One second-order filter."""

    high_pass: bool
    f_hz: float
    q: float


def settings(r: dict[str, Any]) -> list[dict[str, Any]]:
    """One entry per DSP output of one speaker, in the order woofer, mid, tweeter."""
    if r.get("system") == "sub":
        m = r["metrics"]
        subsonic = _filter(m["subsonic_hz"], "LR4" if m["box_type"] == "vented" else "BW2") if m["subsonic_hz"] else None
        return [_output("subwoofer", subsonic, _filter(m["lp_hz"], r["design"]["sub"]["lp_kind"]))]
    xc, fb = r["design"]["crossover"], r["metrics"]["fb_hz"]
    if xc["mode"] != "active":
        return []
    low, high = xc["f_wm"] or xc["f_mt"], xc["f_mt"]
    edges = {"woofer": (_filter(max(20.0, 0.8 * (fb or 0)), "BW2"), _filter(low, xc["kind"])),
             "mid": (_filter(low, xc["kind"]), _filter(high, xc["kind"])),
             "tweeter": (_filter(high, xc["kind"]), None)}
    return [_output(role, *edges[role], -cut, xc["polarity"][role] < 0) for role, cut in xc["levels"].items()]


def _filter(f_hz: float, kind: str) -> dict[str, Any]:
    return {"f_hz": round(f_hz, 1), "kind": kind}


def _output(way: str, high_pass: dict[str, Any] | None, low_pass: dict[str, Any] | None, gain_db: float = 0.0,
            inverted: bool = False) -> dict[str, Any]:
    return {"way": way, "high_pass": high_pass, "low_pass": low_pass, "gain_db": round(gain_db, 2) + 0.0, "inverted": inverted}


def sections(output: dict[str, Any]) -> list[Section]:
    return [Section(edge == "high_pass", output[edge]["f_hz"], q)
            for edge in ("high_pass", "low_pass") if output[edge] for q in SECTION_Q[output[edge]["kind"]]]


def biquad(s: Section, rate: float) -> tuple[float, float, float, float, float]:
    """b0, b1, b2, a1, a2 with a0 = 1 (H = B/A): the analog filter, exact at its corner frequency."""
    k = math.tan(math.pi * s.f_hz / rate)
    norm = 1 / (1 + k / s.q + k * k)
    b0 = norm if s.high_pass else k * k * norm
    return b0, (-2 if s.high_pass else 2) * b0, b0, 2 * (k * k - 1) * norm, (1 - k / s.q + k * k) * norm


def minidsp_text(output: dict[str, Any], rate: int) -> str:
    """miniDSP writes a1 and a2 with the opposite sign, and allows no comma after the last value."""
    rows = [biquad(s, rate) for s in sections(output)]
    if len(rows) > MINIDSP_CROSSOVER_BIQUADS:
        raise ValueError(f"{output['way']}: miniDSP has room for {MINIDSP_CROSSOVER_BIQUADS} crossover filters, this needs {len(rows)}")
    rows += [(1.0, 0.0, 0.0, 0.0, 0.0)] * (MINIDSP_CROSSOVER_BIQUADS - len(rows))
    return ",\n".join(f"biquad{i},\nb0={b0:.16f},\nb1={b1:.16f},\nb2={b2:.16f},\na1={-a1 + 0.0:.16f},\na2={-a2 + 0.0:.16f}"
                      for i, (b0, b1, b2, a1, a2) in enumerate(rows, 1)) + "\n"


def camilladsp_yaml(outputs: list[dict[str, Any]]) -> str:
    n = len(outputs)
    lines = ["# CamillaDSP 3 or newer. Add your own 'devices:' block on top (2 capture channels, "
             f"{2 * n} playback channels).", "# Outputs: " + ", ".join(f"{2 * i} = {o['way']} left, {2 * i + 1} = {o['way']} right"
                                                                         for i, o in enumerate(outputs)),
             "mixers:", "  split:", "    channels:", "      in: 2", f"      out: {2 * n}", "    mapping:"]
    for dest in range(2 * n):
        lines += [f"      - dest: {dest}", "        sources:", f"          - channel: {dest % 2}", "            gain: 0",
                  "            inverted: false"]
    lines.append("filters:")
    names = []
    for o in outputs:
        names.append([f"{o['way']}_{i}" for i in range(1, len(sections(o)) + 1)] + [f"{o['way']}_level"])
        for name, s in zip(names[-1], sections(o)):
            lines += [f"  {name}:", "    type: Biquad", "    parameters:", f"      type: {'Highpass' if s.high_pass else 'Lowpass'}",
                      f"      freq: {s.f_hz}", f"      q: {s.q:.6f}"]
        lines += [f"  {names[-1][-1]}:", "    type: Gain", "    parameters:", f"      gain: {o['gain_db']}",
                  f"      inverted: {str(o['inverted']).lower()}"]
    lines += ["pipeline:", "  - type: Mixer", "    name: split"]
    for i, used in enumerate(names):
        lines += ["  - type: Filter", f"    channels: [{2 * i}, {2 * i + 1}]", f"    names: [{', '.join(used)}]"]
    return "\n".join(lines) + "\n"


def equalizer_apo_text(outputs: list[dict[str, Any]]) -> str:
    used = APO_CHANNELS[:len(outputs)]
    lines = ["# Equalizer APO, for a sound card with one output pair per way (7.1 mode)"]
    lines += [f"# {left} / {right} = {o['way']} left / right" for o, (left, right) in zip(outputs, used)]
    if len(used) > 1:
        lines.append("Copy: " + " ".join(f"{left}=L {right}=R" for left, right in used[1:]))
    for o, (left, right) in zip(outputs, used):
        lines += ["", f"# {o['way']}"]
        if o["inverted"]:
            lines.append(f"Copy: {left}=-1.0*{left} {right}=-1.0*{right}")
        lines += [f"Channel: {left} {right}", f"Preamp: {o['gain_db']} dB"]
        lines += [f"Filter: ON {'HPQ' if s.high_pass else 'LPQ'} Fc {s.f_hz} Hz Q {s.q:.6f}" for s in sections(o)]
    return "\n".join(lines) + "\n"


def edge_text(edge: dict[str, Any] | None) -> str:
    return f"{edge['f_hz']:g} Hz {KIND_NAME[edge['kind']]}" if edge else "none"


def settings_table(outputs: list[dict[str, Any]]) -> list[str]:
    return ["| Output | High-pass | Low-pass | Gain | Polarity | Delay |", "|---|---|---|---|---|---|"] + [
        f"| {o['way']} | {edge_text(o['high_pass'])} | {edge_text(o['low_pass'])} | {o['gain_db']:g} dB | "
        f"{'INVERTED' if o['inverted'] else 'normal'} | 0 ms |" for o in outputs]


def readme(r: dict[str, Any], outputs: list[dict[str, Any]]) -> str:
    sub = r.get("system") == "sub"
    lines = [f"# DSP settings - {r['design'].get('name', 'speaker')}", "", *settings_table(outputs), "",
             "Any DSP that is not listed below (for example Hypex FusionAmp): type in this table.", "",
             "## Before you play music", "",
             "1. Turn the volume right down. Connect the tweeter last." if not sub else "1. Turn the volume right down.",
             "2. Check with a quiet test tone that every output plays the right driver. Bass sent to a tweeter destroys it.",
             "3. Measure with a microphone (REW), then adjust gain and delay. These settings come from a simulation.", "",
             "## Files", "",
             "- `minidsp_48k/`, `minidsp_96k/`: one text file per output. Open the output's crossover, choose Advanced, paste, press Process. "
             "Use the folder with the sample rate your miniDSP runs at (2x4 HD, Flex: 96 kHz; first 2x4, Flex HTx, Flex with Dirac: 48 kHz). "
             "The wrong rate moves every filter by a factor of two. Unused filters are filled so that old ones are cleared. "
             "Set gain and polarity by hand from the table: they are not in the text files.",
             "- `camilladsp.yml`: filters, gain, polarity and routing. Add your sound card, then run `camilladsp --check`.",
             "- `equalizer_apo.txt`: filters, gain, polarity and routing for a multi-channel sound card on Windows.", "",
             "## Good to know", "",
             "- No delay is set: the simulated curve is calculated without delay, with the polarity shown."]
    if not sub:
        lines.append("- The woofer's high-pass protects the cone from very low notes. It is not included in the simulated curve and "
                     "lowers the deepest bass by a few dB.")
    if r.get("crossover_parts"):
        lines.append("- Keep the protection capacitor in the tweeter cable. The simulation includes it.")
    return "\n".join(lines) + "\n"


def dsp_files(r: dict[str, Any]) -> dict[str, str]:
    outputs = settings(r)
    if not outputs:
        raise ValueError("DSP files need an active crossover: this design uses a passive one")
    files = {"README.md": readme(r, outputs), "camilladsp.yml": camilladsp_yaml(outputs), "equalizer_apo.txt": equalizer_apo_text(outputs)}
    return files | {f"minidsp_{rate // 1000}k/{o['way']}.txt": minidsp_text(o, rate) for rate in MINIDSP_RATES for o in outputs}


def dsp_zip(r: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in dsp_files(r).items():
            z.writestr(name, text)
    return buf.getvalue()
