"""Restoring a saved project must not damage it: open it twice and the second open is the same as the first."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from waznoun import schema, store

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path / "projects"))
    monkeypatch.setenv("WAZNOUN_AUDIT", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("WAZNOUN_USERS", str(tmp_path / "users.json"))
    monkeypatch.setenv("WAZNOUN_LANG", "ar")
    return AppTest.from_file(APP, default_timeout=180)


@pytest.fixture()
def saved_with_a_rate(monkeypatch, tmp_path):
    raw = pd.DataFrame({"date": ["2026-01-01", "2026-01-02", "2026-01-03"], "product": ["a", "b", "c"],
                        "qty": [1, 2, 3], "price": [100.0, 5.0, 7.0], "cost": [60.0, 3.0, 4.0],
                        "currency": ["EGP", "USD", "USD"]})
    mapping = schema.detect_mapping(raw)
    at = _fresh(monkeypatch, tmp_path)
    at.run()
    for k, v in dict(raw=raw, mapping=mapping, file_names=["f.csv"], clean_frame=None, clean_log=[], chat=[],
                     frame_orig=schema.standardize(raw, mapping), problems=[], currencies={"EGP": 1, "USD": 2},
                     currency="EGP", fx_on=False, _restore_skipped=True).items():
        at.session_state[k] = v
    at.session_state["nav_radio"] = "overview"
    at.run()
    [w for w in at.text_area if w.key == "fx_rates_text"][0].set_value("USD=48.5").run()
    assert not at.exception, at.exception
    return store.load_project("default")["extras"]


def _restore(monkeypatch, tmp_path):
    at = _fresh(monkeypatch, tmp_path)
    at.run()
    button = [b for b in at.button if b.label in ("رجّعه", "Restore it")]
    assert button, [b.label for b in at.button]
    button[0].click()
    at.run()
    assert not at.exception, at.exception
    return at


def test_two_restores_in_a_row_keep_the_typed_rate(saved_with_a_rate, monkeypatch, tmp_path):
    first = _restore(monkeypatch, tmp_path)
    after_one = store.load_project("default")["extras"]
    second = _restore(monkeypatch, tmp_path)
    after_two = store.load_project("default")["extras"]

    assert after_one["fx_rates"] == {"USD": 48.5}, "the first restore must not wipe the saved rate"
    assert after_one["fx_base"] == "EGP"
    assert after_two == after_one, "the second restore must leave the project exactly as the first one found it"
    assert len(second.session_state["frame_orig"]) == len(first.session_state["frame_orig"])


def test_the_rate_comes_back_into_the_session(saved_with_a_rate, monkeypatch, tmp_path):
    at = _restore(monkeypatch, tmp_path)
    assert at.session_state["fx_rates"] == {"USD": 48.5}
    assert at.session_state["currencies"] == {"EGP": 1, "USD": 2}
