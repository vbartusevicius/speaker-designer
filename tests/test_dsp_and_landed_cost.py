"""DSP files are read back the way each program reads them and compared with the analog filters of the simulation."""
from __future__ import annotations

import io
import re
import zipfile

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.design import dsp
from app.design.landed import landed_cost
from app.design.sub import simulate_sub
from app.design.system import simulate_design
from app.main import app
from app.physics.crossover import FILTERS, butter2_hp, lr4_hp

c = TestClient(app)
F = np.geomspace(20, 8000, 200)
ACTIVE = {"crossover": {"mode": "active", "f_wm": 350, "f_mt": 2400, "levels": {"woofer": 0, "mid": 3.2, "tweeter": 5.5},
                        "polarity": {"mid": -1, "tweeter": 1}}}


def _analog(output: dict) -> np.ndarray:
    h = np.ones_like(F, dtype=complex)
    for side, edge in enumerate(("low_pass", "high_pass")):
        if output[edge]:
            h = h * FILTERS[output[edge]["kind"]][side](F, output[edge]["f_hz"])
    return h


def _digital(b: list[float], a: list[float], rate: float) -> np.ndarray:
    z = np.exp(-2j * np.pi * F / rate)
    return (b[0] + b[1] * z + b[2] * z ** 2) / (a[0] + a[1] * z + a[2] * z ** 2)


def _same(got: np.ndarray, want: np.ndarray) -> None:
    audible = np.abs(want) > 0.1
    assert np.max(np.abs(20 * np.log10(np.abs(got / want)))[audible]) < 0.6
    assert np.max(np.abs(np.angle(got / want))[audible]) < 0.25


@pytest.fixture(scope="module")
def speaker() -> dict:
    return simulate_design(ACTIVE)


@pytest.mark.parametrize("rate", dsp.MINIDSP_RATES)
def test_minidsp_files_reproduce_the_crossover(speaker, rate):
    for output in speaker["dsp"]:
        text = dsp.minidsp_text(output, rate)
        assert re.findall(r"biquad(\d)", text) == list("12345678") and not text.rstrip().endswith(",")
        v = [float(x) for x in re.findall(r"[ab]\d=([-\d.]+)", text)]
        h = np.ones_like(F, dtype=complex)
        for i in range(0, 40, 5):
            h = h * _digital(v[i:i + 3], [1, -v[i + 3], -v[i + 4]], rate)  # miniDSP stores -a1, -a2
        if rate == 96000 or output["way"] == "woofer":
            _same(h, _analog(output))
        edge = output["low_pass"] or output["high_pass"]
        assert np.interp(edge["f_hz"], F, np.abs(h)) == pytest.approx(0.5, abs=0.02)


def test_minidsp_sign_convention_matches_the_manual():
    """Values from the biquad example in the miniDSP 2x4 HD manual: a stable filter has a1 near +2 and a2 near -1."""
    low = {"way": "woofer", "high_pass": {"f_hz": 20, "kind": "BW2"}, "low_pass": None}
    a1, a2 = (float(re.search(rf"{k}=([-\d.]+)", dsp.minidsp_text(low, 96000)).group(1)) for k in ("a1", "a2"))
    assert a1 == pytest.approx(1.998, abs=0.002) and a2 == pytest.approx(-0.998, abs=0.002)


def test_camilladsp_and_apo_files_hold_the_table(speaker):
    files, outputs = dsp.dsp_files(speaker), speaker["dsp"]
    yaml, apo = files["camilladsp.yml"], files["equalizer_apo.txt"]
    for i, o in enumerate(outputs):
        want = [(s.high_pass, s.f_hz, round(s.q, 6)) for s in dsp.sections(o)]
        got = re.findall(rf"  {o['way']}_\d:\n    type: Biquad\n    parameters:\n      type: (\w+)\n      freq: ([\d.]+)\n      q: ([\d.]+)", yaml)
        assert [(t == "Highpass", float(f), float(q)) for t, f, q in got] == want
        assert f"{o['way']}_level:\n    type: Gain\n    parameters:\n      gain: {o['gain_db']}\n      inverted: {str(o['inverted']).lower()}" in yaml
        block = apo.split(f"# {o['way']}\n")[1].split("\n\n")[0]
        got = re.findall(r"Filter: ON (\w+) Fc ([\d.]+) Hz Q ([\d.]+)", block)
        assert [(t == "HPQ", float(f), float(q)) for t, f, q in got] == want
        assert ("=-1.0*" in block) == o["inverted"] and f"Preamp: {o['gain_db']} dB" in block
        assert f"channels: [{2 * i}, {2 * i + 1}]" in yaml
    assert [o["inverted"] for o in outputs] == [False, True, False] and [o["gain_db"] for o in outputs] == [0.0, -3.2, -5.5]


def test_vented_woofer_is_protected_below_its_tuning(speaker):
    fb = speaker["metrics"]["fb_hz"]
    assert fb and speaker["dsp"][0]["high_pass"] == {"f_hz": round(max(20.0, 0.8 * fb), 1), "kind": "BW2"}


def test_subwoofer_filters_match_its_simulation():
    r = simulate_sub({})
    m, [o] = r["metrics"], r["dsp"]
    want = FILTERS[r["design"]["sub"]["lp_kind"]][0](F, m["lp_hz"]) * (lr4_hp if m["box_type"] == "vented" else butter2_hp)(F, m["subsonic_hz"])
    np.testing.assert_allclose(_analog(o), want, rtol=1e-2)


def test_dsp_export_and_project_zip():
    names = lambda res: set(zipfile.ZipFile(io.BytesIO(res.content)).namelist())
    assert {"README.md", "minidsp_48k/mid.txt", "minidsp_96k/tweeter.txt"} <= names(c.post("/api/export/dsp", json=ACTIVE))
    assert {"dsp/camilladsp.yml", "CNC_ORDER.md", "sheet_layout.svg"} <= names(c.post("/api/export/zip", json=ACTIVE))
    passive = {"crossover": {"mode": "passive"}}
    refused = c.post("/api/export/dsp", json=passive)
    assert refused.status_code == 400 and "active crossover" in refused.json()["detail"]
    assert not any(n.startswith("dsp/") for n in names(c.post("/api/export/zip", json=passive)))


def test_landed_cost_uses_destination_vat_and_the_free_shipping_limit():
    one = landed_cost({"sb-sb26adc-c000-4": 1})
    by_code = {x["code"]: x for x in one["countries"]}
    listed = one["listed_eur"]
    assert len(by_code) == 27 and 0 < listed < 99
    assert by_code["NL"]["goods_eur"] == listed and by_code["NL"]["total_eur"] == pytest.approx(listed + 4.95)
    assert by_code["HU"]["goods_eur"] == pytest.approx(listed / 1.21 * 1.27, abs=0.01)
    assert by_code["MT"]["shipping_eur"] is None and by_code["MT"]["total_eur"] is None
    many = {x["code"]: x for x in landed_cost({"sb-sb26adc-c000-4": 10})["countries"]}
    assert many["LT"]["shipping_eur"] == 0
    with pytest.raises(ValueError):
        landed_cost({"sb-sb26adc-c000-4": 0})


def test_endpoints_for_sheets_spread_and_off_axis():
    plan = c.post("/api/sheets", json={"design": {}, "sheet_w": 2800, "sheet_h": 2070, "kerf": 4.4}).json()
    assert plan["sheets"] and not plan["too_big"] and plan["svg"].startswith("<svg")
    assert c.post("/api/sheets", json={"design": {}, "kerf": 99}).status_code == 400
    assert c.post("/api/confidence", json={}).json()["runs"] == 40
    assert c.post("/api/offaxis", json={}).json()["f"][0] >= 100
    for path in ("/api/confidence", "/api/offaxis"):
        assert c.post(path, json={"system": "sub"}).status_code == 400
