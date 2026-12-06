"""Ramadan / Eid seasons: the Hijri calendar, the per-period flags, and the backtest that decides
whether the seasons are allowed into the forecast."""
import numpy as np
import pandas as pd

from waznoun import forecast, seasons


def _series(seed: int, lift: float, days: int = 1095) -> pd.DataFrame:
    """Daily revenue with a weekday effect and an optional Ramadan/Eid lift planted in it."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2022-01-01", periods=days, freq="D")
    base = 1000 + 0.5 * np.arange(days)
    weekend = np.where(idx.dayofweek >= 4, 1.25, 1.0)
    f = seasons.daily_flags(idx[0], idx[-1])
    mult = 1 + lift * (0.9 * f["ramadan"].to_numpy() + 0.4 * f["pre_eid"].to_numpy() + 0.6 * f["eid"].to_numpy())
    return pd.DataFrame({"date": idx, "revenue": np.round(base * weekend * mult * (1 + rng.normal(0, 0.05, days)), 2)})


def test_hijri_conversion_matches_announced_dates():
    # Tabular civil calendar: matches the announced start within a day, except where the sighting
    # moved it (Ramadan 1447 was announced for 19 Feb 2026, tabular gives 18 Feb).
    assert str(seasons.hijri_to_date(1446, 9, 1)) == "2025-03-01"
    assert str(seasons.hijri_to_date(1446, 10, 1)) == "2025-03-31"
    assert str(seasons.hijri_to_date(1447, 10, 1)) == "2026-03-20"
    assert str(seasons.hijri_to_date(1447, 12, 10)) == "2026-05-27"
    assert str(seasons.hijri_to_date(1447, 9, 1)) == "2026-02-18"


def test_occurrences_and_daily_flags():
    occ = {k: tuple(pd.Timestamp(d) for d in v) for k, v in seasons.occurrences("2026-01-01", "2026-12-31")[0].items()
           if k in ("ramadan", "fitr", "adha")}
    assert occ["ramadan"] == (pd.Timestamp("2026-02-18"), pd.Timestamp("2026-03-12"))
    assert occ["fitr"] == (pd.Timestamp("2026-03-20"), pd.Timestamp("2026-03-22"))
    assert occ["adha"] == (pd.Timestamp("2026-05-27"), pd.Timestamp("2026-05-30"))
    f = seasons.daily_flags("2026-02-01", "2026-06-30")
    assert set(f.columns) == {"ramadan", "pre_eid", "eid"}
    assert int(f["ramadan"].sum()) == 23
    assert int(f["pre_eid"].sum()) == 14
    assert int(f["eid"].sum()) == 7
    assert not (f["ramadan"] * f["eid"]).any()


def test_period_flags_on_monthly():
    idx = pd.date_range("2026-01-01", periods=6, freq="MS")
    f = seasons.period_flags(idx, "MS")
    assert round(float(f.loc[idx[1], "ramadan"]), 3) == 0.393  # February
    assert round(float(f.loc[idx[2], "ramadan"]), 3) == 0.387  # March
    assert round(float(f.loc[idx[2], "eid"]), 3) == 0.097
    assert float(f.loc[idx[0], "ramadan"]) == 0.0


def test_in_history_counts_seasons():
    assert len(seasons.in_history("2022-01-01", "2024-12-31")) == 3
    assert len(seasons.in_history("2024-01-01", "2024-12-31")) == 1


def test_seasons_used_when_a_lift_is_really_there():
    r = forecast.forecast_revenue(_series(seed=7, lift=1.0), freq="D")
    assert r is not None and r.season is not None
    assert r.season["used"] is True
    assert r.season["reason"] == "used"
    assert r.season["mape_season"] < r.season["mape_plain"]
    assert "ramadan" in r.method
    assert len(r.forecast) == 30
    assert (r.forecast["forecast"] >= 0).all()


def test_seasons_rejected_when_backtest_does_not_improve():
    r = forecast.forecast_revenue(_series(seed=7, lift=0.0), freq="D")
    assert r.season["used"] is False
    assert r.season["reason"] == "not_better"
    assert "ramadan" not in r.method


def test_seasons_need_two_years():
    df = _series(seed=3, lift=1.0, days=400)
    r = forecast.forecast_revenue(df, freq="D")
    assert r.season["used"] is False
    assert r.season["reason"] == "not_enough_history"
    assert r.season["seasons"] == 1
    assert len(r.forecast) == 30
