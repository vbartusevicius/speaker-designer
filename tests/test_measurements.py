"""Uploaded measurement files: findings for the user, travel time, and cabinet measurements."""
from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.design import drivers_db
from app.design import measurements as meas
from app.main import app

c = TestClient(app)
TWEETER = "sb-sb26adc-c000-4"
F = np.geomspace(20, 20000, 300)


def _tweeter_response(level: float = 91.0) -> np.ndarray:
    s = 1j * F / 900
    return 10 ** (level / 20) * s ** 2 / (s ** 2 + s / 0.7 + 1)


def _frd(h: np.ndarray, phase: bool = True) -> str:
    degrees = np.degrees(np.angle(h)) if phase else np.zeros(len(F))
    return "\n".join(f"{f:.3f} {20 * np.log10(abs(p)):.3f} {d:.3f}" for f, p, d in zip(F, h, degrees))


def _findings(text: str, kind: str = "frd") -> str:
    drv = drivers_db.require(TWEETER)
    return " ".join(f"{x['level']}: {x['msg']}" for x in meas.review(meas.parse(text), kind, drv))


def test_good_file_is_accepted_without_warning():
    found = _findings(_frd(_tweeter_response(drivers_db.require(TWEETER).sens_db)))
    assert "warn" not in found and "ok:" in found


@pytest.mark.parametrize("text,kind,expected", [
    (_frd(_tweeter_response(75.0)), "frd", "crossover levels will be wrong"),
    (_frd(_tweeter_response(0.0)), "frd", "relative (0 dB) curve"),
    (_frd(_tweeter_response(), phase=False), "frd", "phase is calculated"),
    ("\n".join(f"{f} 90 0" for f in np.geomspace(1000, 20000, 12)), "frd", "points per octave"),
    ("\n".join(f"{f} 90 0" for f in np.geomspace(5000, 20000, 100)), "frd", "covers 5000"),
    ("\n".join(f"{f} 24 0" for f in F), "zma", "wrong driver"),
    ("\n".join(f"{f} 3.5 0" for f in np.geomspace(2000, 20000, 100)), "zma", "too high to show the resonance"),
])
def test_each_common_mistake_is_named(text, kind, expected):
    assert expected in _findings(text, kind)


def test_travel_time_is_found_and_does_not_change_the_result():
    direct = _tweeter_response()
    late = direct * np.exp(-2j * np.pi * F * 0.0029)  # microphone at 1 m
    assert meas.excess_delay_s(meas.parse(_frd(late)), meas.timing_band("tweeter")) * 1000 == pytest.approx(2.9, abs=0.05)
    band = meas.timing_band("tweeter")
    a, b = (meas.response(meas.parse(_frd(h)), F, band=band) for h in (direct, late))
    use = (F > 1500) & (F < 12000)
    assert np.max(np.abs(np.angle(a[use] / b[use]))) < 0.2


def test_driver_measured_in_its_cabinet_does_not_get_the_baffle_effect_twice(tmp_path, monkeypatch):
    monkeypatch.setenv("MEASUREMENTS_PATH", str(tmp_path))
    design = {"sim": {"distance_mm": 1000}}
    text = _frd(_tweeter_response())
    url = f"/api/drivers/{TWEETER}/measurements/frd"

    def raw(setup: str) -> tuple[np.ndarray, np.ndarray]:
        res = c.post(url, json={"text": text, "setup": setup})
        assert res.status_code == 200 and res.json()["checks"]["frd"]
        curves = c.post("/api/simulate", json=design).json()["curves"]
        return np.array(curves["f"]), np.array(curves["spl_raw"]["tweeter"])

    f, in_cabinet = raw("in_cabinet")
    _, on_infinite_baffle = raw("infinite_baffle")
    use = (f > 1000) & (f < 15000)
    file_level = np.interp(np.log(f), np.log(F), 20 * np.log10(np.abs(_tweeter_response())))
    assert np.max(np.abs(in_cabinet - file_level)[use]) < 0.2
    assert np.max(np.abs(on_infinite_baffle - file_level)[use]) > 1.0


def test_confidence_follows_the_data(tmp_path, monkeypatch):
    monkeypatch.setenv("MEASUREMENTS_PATH", str(tmp_path))
    before = c.post("/api/simulate", json={"crossover": {"mode": "passive"}}).json()["confidence"]
    assert before["level"] == "datasheet" and "only after measuring" in before["text"]
    c.post(f"/api/drivers/{TWEETER}/measurements/frd", json={"text": _frd(_tweeter_response())})
    after = c.post("/api/simulate", json={}).json()["confidence"]
    assert after["level"] == "partly measured" and "tweeter" in after["text"]
