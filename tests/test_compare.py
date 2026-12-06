"""Comparing two periods on the same customers, products and weekdays."""
import numpy as np
import pandas as pd
import pytest

from waznoun import compare, schema


def _frame():
    rows = []
    # January: A buys 100 on Mondays, B buys 50 on Tuesdays, C buys 40 on Mondays and leaves afterwards
    spec = [
        ("2025-01-06", "A", "Chair", 100.0),   # Monday
        ("2025-01-07", "B", "Desk", 50.0),     # Tuesday
        ("2025-01-13", "A", "Chair", 100.0),   # Monday
        ("2025-01-13", "C", "Lamp", 40.0),     # Monday
    ]
    # February: A buys 120 on Mondays, B buys 50 on Tuesdays, D (new) buys 30 on Mondays
    spec += [
        ("2025-02-03", "A", "Chair", 120.0),   # Monday
        ("2025-02-04", "B", "Desk", 50.0),     # Tuesday
        ("2025-02-10", "A", "Chair", 120.0),   # Monday
        ("2025-02-10", "D", "Lamp", 30.0),     # Monday
    ]
    for i, (d, c, p, rev) in enumerate(spec):
        rows.append({"date": pd.Timestamp(d), "order_id": f"o{i}", "customer": c, "product": p,
                     "quantity": 1, "price": rev, "revenue": rev, "cost": rev * 0.6,
                     "profit": rev * 0.4, "status": "completed", "cancelled": False})
    df = pd.DataFrame(rows)
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    return df


def test_shared_customers_are_compared_on_the_same_population():
    res = compare.compare_periods(_frame(), "2025-01-01", "2025-01-31", "2025-02-01", "2025-02-28")
    cust = res["customers"]
    # A and B are in both periods; C only in January, D only in February
    assert cust["n_shared"] == 2
    assert cust["rev_a_shared"] == pytest.approx(250.0)   # A 200 + B 50
    assert cust["rev_b_shared"] == pytest.approx(290.0)   # A 240 + B 50
    assert list(cust["only_a"].index) == ["C"]
    assert list(cust["only_b"].index) == ["D"]


def test_bridge_explains_the_total_change():
    res = compare.compare_periods(_frame(), "2025-01-01", "2025-01-31", "2025-02-01", "2025-02-28")
    b = res["bridge"]
    assert b["same_customers"] == pytest.approx(40.0)     # 290 - 250
    assert b["lost_customers"] == pytest.approx(-40.0)    # C stopped
    assert b["new_customers"] == pytest.approx(30.0)      # D started
    assert b["same_customers"] + b["lost_customers"] + b["new_customers"] == pytest.approx(b["total"])


def test_products_use_the_same_shared_population():
    res = compare.compare_periods(_frame(), "2025-01-01", "2025-01-31", "2025-02-01", "2025-02-28")
    prod = res["products"]
    assert set(prod["shared"].index) == {"Chair", "Desk", "Lamp"}   # Lamp is sold in both, by different customers
    assert prod["n_shared"] == 3
    assert len(prod["only_a"]) == 0 and len(prod["only_b"]) == 0
    assert prod["shared"].loc["Chair", "delta"] == pytest.approx(40.0)   # 200 -> 240


def test_weekdays_are_averaged_per_day_not_summed():
    res = compare.compare_periods(_frame(), "2025-01-01", "2025-01-31", "2025-02-01", "2025-02-28")
    days = res["weekdays"].set_index("key")
    # January Mondays: 100 + 100 + 40 over two Mondays = 120 a day
    assert days.loc["mon", "a"] == pytest.approx(120.0)
    assert days.loc["mon", "days_a"] == 2
    # February Mondays: 120 + 120 + 30 over two Mondays = 135 a day
    assert days.loc["mon", "b"] == pytest.approx(135.0)
    assert days.loc["mon", "pct"] == pytest.approx(12.5)


def test_headline_says_whether_the_same_cases_moved():
    res = compare.compare_periods(_frame(), "2025-01-01", "2025-01-31", "2025-02-01", "2025-02-28")
    head = compare.headline(res)
    assert head["total_delta"] == pytest.approx(30.0)
    assert head["verdict"] in ("same_cases", "mix")


def test_a_period_that_ends_before_it_starts_is_refused():
    with pytest.raises(ValueError):
        compare.compare_periods(_frame(), "2025-01-31", "2025-01-01", "2025-02-01", "2025-02-28")


def test_empty_period_does_not_crash():
    res = compare.compare_periods(_frame(), "2024-01-01", "2024-01-31", "2025-02-01", "2025-02-28")
    assert res["a"]["rows"] == 0
    assert np.isnan(res["overall"]["revenue"]["pct"])
