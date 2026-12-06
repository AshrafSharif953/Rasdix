"""Regression tests for the external code review: money-affecting edge cases."""
import numpy as np
import pandas as pd

from waznoun import cleaning, customers, loader, schema


def test_accounting_parentheses_are_negative():
    s = pd.Series(["(1,234.50)", "($1,200)", "(500) EGP", "1,000", "(0.5)", "-300", "abc"])
    out = schema.to_number(s).tolist()
    assert out[:6] == [-1234.5, -1200.0, -500.0, 1000.0, -0.5, -300.0]
    assert np.isnan(out[6])


def test_fix_negative_abs_keeps_real_returns():
    df = pd.DataFrame({
        "date": pd.to_datetime(["2025-01-01"] * 4), "product": list("abcd"),
        "revenue": [-100.0, -200.0, -300.0, 50.0], "quantity": [1, -1, 1, 1],
        "status": ["Completed", "Completed", "Returned", "Completed"]})
    out, log = cleaning.apply_cleaning(df, {"fix_negative": "abs"})
    rev = out.sort_values("product")["revenue"].tolist()
    # a: negative revenue, positive qty, completed -> a typo -> fixed; b: both negative -> return, kept; c: Returned -> kept
    assert rev == [100.0, -200.0, -300.0, 50.0]
    assert any(l.startswith("kept_returns") for l in log)


def test_rfm_survives_customers_with_no_valid_date():
    df = pd.DataFrame({"customer": ["a", "b", "c"], "date": pd.to_datetime(["2025-01-01", None, "2025-01-03"]),
                       "revenue": [10.0, 20.0, 30.0], "order_id": [1, 2, 3]})
    t = customers.rfm(df)
    assert set(t["customer"]) == {"a", "c"}


def _series(n=210, season=0.3, noise=0.05, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2025-01-01", periods=n)
    base = 1000 * (1 + season * np.sin(2 * np.pi * idx.day_of_week / 7))
    return pd.DataFrame({"date": idx, "revenue": base * (1 + noise * rng.standard_normal(n))})


def test_forecast_weekly_pattern_error_is_bounded():
    from waznoun import forecast
    full = _series(240)
    tr, te = full.iloc[:210], full.iloc[210:]
    r = forecast.forecast_revenue(tr, horizon=30, freq="D")
    p = r.forecast["forecast"].values[:30]
    mape = float(np.mean(np.abs(te["revenue"].values - p) / te["revenue"].values) * 100)
    assert mape < 12, mape


def test_forecast_survives_missing_days_and_an_outage():
    from waznoun import forecast
    d = _series(210)
    d = d[~d["date"].between("2025-04-01", "2025-04-21")].sample(frac=0.9, random_state=1).sort_values("date")
    r = forecast.forecast_revenue(d, horizon=30, freq="D")
    assert r is not None and len(r.forecast) == 30 and (r.forecast["forecast"] >= 0).all()


def test_numbers_come_back_as_plain_floats():
    """Callers compare and format these values, so a missing one must be nan, not a nullable NA."""
    out = schema.to_number(pd.Series(["1,200", "bad", None]))
    assert str(out.dtype) == "float64"
    assert np.isnan(out.iloc[1]) and np.isnan(out.iloc[2]) and out.iloc[0] == 1200.0


def test_iso_dates_are_never_read_day_first():
    got = schema.parse_dates(pd.Series(["2025-03-04", "2025-12-01 10:30"]), dayfirst=True)
    assert got.iloc[0] == pd.Timestamp("2025-03-04")
    assert got.iloc[1] == pd.Timestamp("2025-12-01 10:30")


def test_formula_guard_covers_every_text_dtype():
    """pandas 3 names a text column `str`; the guard used to test for `object` and quietly let formulas through."""
    for dtype in ("object", "string"):
        df = pd.DataFrame({"a": pd.Series(["=1+1", "+x", "ok"], dtype=dtype)})
        assert list(loader.neutralize_formulas(df)["a"]) == ["'=1+1", "'+x", "ok"], dtype
