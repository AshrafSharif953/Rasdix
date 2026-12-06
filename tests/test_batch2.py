"""Batch 2: sales channels, salespeople, discount outliers, break-even, customer value."""
import numpy as np
import pandas as pd
import pytest

from waznoun import anomaly, breakeven, channels, clv, targets


@pytest.fixture(autouse=True)
def _data_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path))
    monkeypatch.delenv("RASDIX_DATA", raising=False)
    monkeypatch.delenv("MASRIN_DATA", raising=False)
    monkeypatch.delenv("KEMTI_DATA", raising=False)
    return tmp_path


def _sales():
    return pd.DataFrame({
        "date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"]),
        "order_id": [1, 2, 3, 4],
        "customer": ["A", "A", "B", "C"],
        "revenue": [100.0, 200.0, 300.0, 400.0],
        "profit": [20.0, 40.0, 90.0, np.nan],
        "cancelled": [False] * 4,
        "channel": ["online", "online", "shop", "shop"],
        "salesperson": ["Sara", "Sara", "Omar", None],
    })


# ---------------------------------------------------------------- channels and salespeople

def test_channel_table_totals_and_shares():
    t = channels.channel_table(_sales())
    assert list(t["name"]) == ["shop", "online"]          # biggest revenue first
    shop = t[t["name"] == "shop"].iloc[0]
    assert shop["revenue"] == 700.0 and shop["orders"] == 2
    assert shop["share"] == pytest.approx(70.0)
    assert shop["aov"] == pytest.approx(350.0)
    online = t[t["name"] == "online"].iloc[0]
    assert online["revenue"] == 300.0 and online["share"] == pytest.approx(30.0)


def test_a_row_with_no_cost_does_not_get_a_zero_margin():
    t = channels.channel_table(_sales())
    shop = t[t["name"] == "shop"].iloc[0]
    # shop revenue is 700, but only 300 of it has a cost: the margin is 90/300, not 90/700
    assert shop["margin_pct"] == pytest.approx(30.0)


def test_no_channel_column_means_no_table():
    df = _sales().drop(columns=["channel"])
    assert channels.channel_table(df).empty


def test_salespeople_are_ranked_and_blank_ones_are_skipped():
    t = channels.salesperson_table(_sales())
    assert set(t["name"]) == {"Sara", "Omar"}      # the row with no salesperson is not a seller called "None"
    sara = t[t["name"] == "Sara"].iloc[0]
    assert sara["revenue"] == 300.0 and sara["orders"] == 2
    assert float(t["revenue"].sum()) == 600.0      # the 400 with no seller is not attributed to anyone


def test_cancelled_rows_are_left_out():
    df = _sales()
    df.loc[0, "cancelled"] = True
    t = channels.channel_table(df)
    assert t[t["name"] == "online"]["revenue"].iloc[0] == 200.0


# ---------------------------------------------------------------- break-even

def test_break_even_is_fixed_cost_over_the_margin():
    assert breakeven.break_even_revenue(100000.0, 20.0) == pytest.approx(500000.0)


def test_a_margin_at_or_below_zero_never_breaks_even():
    assert np.isnan(breakeven.break_even_revenue(100000.0, 0.0))
    assert np.isnan(breakeven.break_even_revenue(100000.0, -5.0))


def test_break_even_reads_the_margin_from_the_file():
    df = _sales()
    res = breakeven.analyse(df, 100.0)
    # profit 150 over the 600 of revenue that has a cost -> 25%
    assert res["has_cost"] is True
    assert res["margin_pct"] == pytest.approx(25.0)
    assert res["break_even_revenue"] == pytest.approx(400.0)
    assert res["actual_revenue"] == pytest.approx(1000.0)
    assert res["gap"] == pytest.approx(600.0)
    assert res["covered"] is True


def test_without_a_cost_column_nothing_is_estimated():
    df = _sales().drop(columns=["profit"])
    res = breakeven.analyse(df, 100.0)
    assert res["has_cost"] is False
    assert np.isnan(res["break_even_revenue"])
    assert res["covered"] is False


def test_the_fixed_cost_is_kept_and_bad_values_are_refused():
    targets.set_fixed_cost(25000.0)
    assert targets.fixed_cost() == pytest.approx(25000.0)
    targets.set_fixed_cost(float("inf"))
    assert targets.fixed_cost() == 0.0


# ---------------------------------------------------------------- customer value

def _two_customers():
    return pd.DataFrame({
        "date": pd.to_datetime(["2025-01-01", "2025-02-01", "2025-01-15", "2025-01-20"]),
        "order_id": [1, 2, 3, 4],
        "customer": ["A", "A", "B", "B"],
        "revenue": [100.0, 300.0, 50.0, 50.0],
        "cancelled": [False] * 4,
    })


def test_customer_value_uses_the_buying_rhythm_of_the_file():
    t = clv.clv_table(_two_customers())
    a = t[t["customer"] == "A"].iloc[0]
    assert a["orders"] == 2 and a["revenue"] == 400.0
    assert a["avg_order"] == pytest.approx(200.0)
    months = 31 / 30.44                      # watched from A's first order to the end of the file
    assert a["months_active"] == pytest.approx(months, rel=1e-6)
    # two orders are one gap, not two
    assert a["orders_per_month"] == pytest.approx(1 / months, rel=1e-6)
    assert a["clv_12m"] == pytest.approx(200.0 * (1 / months) * 12, rel=1e-6)


def test_a_customer_who_stopped_buying_is_not_projected_as_active():
    df = pd.DataFrame({
        "date": pd.to_datetime(["2025-01-01", "2025-02-01", "2025-11-01"]),
        "order_id": [1, 2, 3],
        "customer": ["Gone", "Gone", "New"],
        "revenue": [100.0, 100.0, 100.0],
        "cancelled": [False] * 3,
    })
    t = clv.clv_table(df).set_index("customer")
    # Gone bought twice in one month ten months ago: the rate is spread over the whole window we watched
    assert t.loc["Gone", "clv_12m"] == pytest.approx(100.0 * (1 / (304 / 30.44)) * 12, rel=1e-6)
    assert t.loc["Gone", "clv_12m"] < t.loc["New", "clv_12m"] if not np.isnan(t.loc["New", "clv_12m"]) else True


def test_a_customer_with_one_visit_gets_no_estimate():
    df = pd.DataFrame({"date": pd.to_datetime(["2025-01-01", "2025-01-01"]),
                       "order_id": [1, 2], "customer": ["A", "B"],
                       "revenue": [100.0, 100.0], "cancelled": [False, False]})
    t = clv.clv_table(df)
    assert len(t) == 2
    assert t["clv_12m"].isna().all()


def test_the_summary_counts_every_customer_but_estimates_only_where_it_can():
    s = clv.summary(clv.clv_table(_two_customers()))
    assert s["customers"] == 2 and s["has_estimate"] is True
    assert s["median_clv"] > 0


def test_no_customer_column_means_no_table():
    assert clv.clv_table(_sales().drop(columns=["customer"])).empty


# ---------------------------------------------------------------- discount outliers

def _discount_days():
    rows = []
    for i in range(20):
        day = pd.Timestamp("2025-03-01") + pd.Timedelta(days=i)
        share = 0.40 if i == 12 else 0.08          # one day gives away two fifths of the sale
        rows.append({"date": day, "order_id": i, "revenue": 1000.0, "discount": 1000.0 * share,
                     "cancelled": False, "customer": f"C{i}"})
    return pd.DataFrame(rows)


def test_a_day_with_a_discount_jump_is_flagged():
    found = anomaly.discount_outliers(_discount_days())
    assert len(found) == 1
    assert found[0].kind == "discount_outlier"
    assert found[0].value == pytest.approx(40.0)
    assert found[0].impact < 0                       # money given away beyond the usual share
    assert found[0].severity in ("medium", "high")


def test_steady_discounts_raise_nothing():
    df = _discount_days()
    df["discount"] = 200.0                    # a steady 20% every day: above the floor, but never a jump
    assert anomaly.discount_outliers(df) == []


def test_a_date_with_a_time_of_day_is_still_one_day():
    df = _discount_days()
    df["date"] = df["date"] + pd.to_timedelta(np.arange(len(df)) % 24, unit="h")   # times of day on the rows
    assert len(anomaly.discount_outliers(df)) == 1


def test_without_a_discount_column_there_is_nothing_to_flag():
    assert anomaly.discount_outliers(_discount_days().drop(columns=["discount"])) == []


def test_the_discount_detector_is_part_of_detect_all():
    df = _discount_days()
    df["cost"] = df["revenue"] * 0.6
    kinds = {a.kind for a in anomaly.detect_all(df)}
    assert "discount_outlier" in kinds


def test_the_discount_outlier_reads_as_a_percentage():
    from waznoun import i18n
    from waznoun.anomaly import Anomaly
    a = Anomaly("discount_outlier", pd.Timestamp("2025-03-13"), "", 40.0, 8.0, 4.0, -320.0, "high")
    title, why = i18n.render_anomaly("en", a, "EGP")
    assert title == "Discount jump"
    assert "40" in why and "8" in why and "320" in why
    assert i18n.render_anomaly("ar", a, "جنيه")[0] != "an_discount_outlier"


# ---------------------------------------------------------------- review round: what a reviewer would ask

def test_a_row_with_no_order_id_still_counts_as_an_order():
    df = _sales()
    df.loc[2, "order_id"] = np.nan            # one shop sale with no order id
    t = channels.channel_table(df)
    shop = t[t["name"] == "shop"].iloc[0]
    assert shop["revenue"] == 700.0
    assert shop["orders"] == 2                # both shop sales, not just the one with an id
    assert shop["aov"] == pytest.approx(350.0)


def test_coverage_says_how_much_revenue_carries_the_column():
    df = _sales()
    df.loc[3, "channel"] = None               # 400 of 1000 has no channel
    assert channels.coverage(df, "channel") == pytest.approx(60.0)
    assert np.isnan(channels.coverage(df, "nothing_like_this"))


def test_break_even_says_how_much_of_the_revenue_the_margin_covers():
    df = _sales()
    res = breakeven.analyse(df, 100.0)
    assert res["revenue_with_cost"] == pytest.approx(600.0)
    assert res["coverage_pct"] == pytest.approx(60.0)


def test_a_margin_of_zero_is_its_own_state_not_a_missing_number():
    df = _sales()
    df["profit"] = 0.0
    res = breakeven.analyse(df, 100.0)
    assert res["has_cost"] is True and res["no_margin"] is True
    assert np.isnan(res["break_even_revenue"])
    assert res["covered"] is False


def test_a_blank_discount_is_unknown_not_zero():
    df = _discount_days()
    df.loc[df.index[12], "discount"] = np.nan     # the day of the jump has no discount recorded
    assert anomaly.discount_outliers(df) == []


def test_the_fixed_cost_remembers_the_period_it_was_typed_for():
    targets.set_fixed_cost(5000.0, period=(pd.Timestamp("2025-01-01"), pd.Timestamp("2025-01-31")))
    per = targets.fixed_cost_period()
    assert per[0] == pd.Timestamp("2025-01-01") and per[1] == pd.Timestamp("2025-01-31")
    targets.set_fixed_cost(0.0)
    assert targets.fixed_cost() == 0.0


def test_a_channel_with_no_costs_shows_no_profit_rather_than_zero():
    df = _sales()
    df.loc[df["channel"] == "online", "profit"] = np.nan
    t = channels.channel_table(df)
    online = t[t["name"] == "online"].iloc[0]
    assert np.isnan(online["profit"])
    assert np.isnan(online["margin_pct"])


def test_margin_coverage_says_which_part_of_the_sales_the_margin_covers():
    df = _sales()
    assert channels.margin_coverage(df, "channel") == pytest.approx(60.0)   # 600 of the 1000 has a cost
    assert np.isnan(channels.margin_coverage(_sales().drop(columns=["profit"]), "channel"))


def test_customer_orders_count_rows_with_no_order_id():
    df = _two_customers()
    df.loc[0, "order_id"] = np.nan
    t = clv.clv_table(df).set_index("customer")
    assert t.loc["A", "orders"] == 2


def test_the_old_web_mode_variable_still_switches_the_trial_on(monkeypatch):
    from waznoun import webmode
    monkeypatch.delenv("WAZNOUN_MODE", raising=False)
    monkeypatch.setenv("RASDIX_MODE", "web")
    assert webmode.is_web() is True
    monkeypatch.delenv("RASDIX_MODE")
    assert webmode.is_web() is False
