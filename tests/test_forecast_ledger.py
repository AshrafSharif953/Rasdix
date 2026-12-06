"""Forecast vs actual: what we predicted is kept locally and scored once the real period exists."""
import json

import pandas as pd
import pytest

from waznoun import forecast_ledger as ledger, paths


@pytest.fixture(autouse=True)
def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path))
    yield


def _hist(periods, values):
    return pd.DataFrame({"period": pd.to_datetime(periods), "actual": values})


def test_a_recorded_forecast_is_scored_when_the_period_arrives():
    ledger.record("MS", ["2026-01-01", "2026-02-01"], [1000, 2000], "trend")
    res = ledger.evaluate(_hist(["2026-01-01", "2026-02-01"], [1100.0, 1800.0]))
    assert res["n"] == 2
    assert res["mae"] == pytest.approx(150.0)
    assert res["wape"] == pytest.approx(300 / 2900 * 100)
    assert [r["period"] for r in res["rows"]] == ["2026-01-01", "2026-02-01"]


def test_the_same_forecast_is_not_stored_twice():
    ledger.record("MS", ["2026-01-01"], [1000], "trend")
    ledger.record("MS", ["2026-01-01"], [1000], "trend")
    assert len(ledger.load()) == 1


def test_a_redrawn_forecast_replaces_the_old_one():
    ledger.record("MS", ["2026-01-01"], [1000], "trend")
    ledger.record("MS", ["2026-01-01"], [1200], "trend")
    entries = ledger.load()
    assert len(entries) == 1 and entries[0]["forecast"]["2026-01-01"] == 1200


def test_a_period_the_file_does_not_reach_is_not_scored():
    ledger.record("MS", ["2027-01-01"], [1000], "trend")
    assert ledger.evaluate(_hist(["2026-01-01"], [900.0]))["n"] == 0


def test_only_aggregates_are_stored():
    ledger.record("W", ["2026-01-05"], [500], "trend")
    entry = ledger.load()[0]
    assert set(entry) == {"made_at", "freq", "method", "forecast"}
    assert list(entry["forecast"]) == ["2026-01-05"]


def test_a_timestamp_and_a_string_find_each_other():
    ledger.record("MS", [pd.Timestamp("2026-03-01")], [700], "trend")
    assert ledger.evaluate(_hist(["2026-03-01"], [770.0]))["n"] == 1


def test_a_broken_or_missing_file_reads_as_none():
    path = paths.data_dir() / "forecast_ledger.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    assert ledger.load() == []
    assert ledger.evaluate(None)["n"] == 0
    ledger.record("MS", ["2026-01-01"], [1.0], "")
    assert json.loads(path.read_text(encoding="utf-8"))
