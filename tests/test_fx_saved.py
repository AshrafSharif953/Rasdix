"""The rate the user types is part of the work: change it, leave, come back, and it must still be there."""
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from waznoun import store

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _app_with_dollars(tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path / "projects"))
    monkeypatch.setenv("WAZNOUN_AUDIT", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("WAZNOUN_USERS", str(tmp_path / "users.json"))
    frame = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-03"]),
                          "product": ["a", "b", "c"], "qty": [1, 2, 3],
                          "price": [100.0, 5.0, 7.0], "cost": [60.0, 3.0, 4.0],
                          "currency": ["EGP", "USD", "USD"]})
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    at.session_state["frame_orig"] = frame
    at.session_state["raw"] = frame
    at.session_state["mapping"] = {}
    at.session_state["currencies"] = {"EGP": 1, "USD": 2}
    at.session_state["currency"] = "EGP"
    at.session_state["nav_radio"] = "overview"
    at.run()
    assert not at.exception, at.exception
    return at


def test_a_rate_typed_after_the_upload_is_saved_at_once(tmp_path, monkeypatch):
    at = _app_with_dollars(tmp_path, monkeypatch)
    boxes = [w for w in at.text_area if w.key == "fx_rates_text"]
    assert boxes, [w.key for w in at.text_area]

    boxes[0].set_value("USD=48.5").run()
    assert not at.exception, at.exception

    data = store.load_project("default")
    assert data is not None, "changing the rate should save the project"
    extras = data["extras"]
    assert extras["fx_rates"]["USD"] == 48.5, extras
    assert extras["fx_rates_text"].strip() == "USD=48.5"
    assert extras["fx_base"] == "EGP"


def test_coming_back_restores_the_rate(tmp_path, monkeypatch):
    at = _app_with_dollars(tmp_path, monkeypatch)
    [w for w in at.text_area if w.key == "fx_rates_text"][0].set_value("USD=51.25").run()

    fresh = AppTest.from_file(APP, default_timeout=180)
    fresh.run()
    data = store.load_project("default")
    assert data["extras"]["fx_rates"]["USD"] == 51.25
    assert "USD=51.25" in data["extras"]["fx_rates_text"]
