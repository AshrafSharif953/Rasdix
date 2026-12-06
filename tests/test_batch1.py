"""Batch 1: saved import profiles, targets and budget, discount impact, margin erosion."""
import json

import numpy as np
import pandas as pd
import pytest

from waznoun import anomaly, discounts, profiles, schema, targets


@pytest.fixture(autouse=True)
def _data_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path))
    monkeypatch.delenv("RASDIX_DATA", raising=False)
    return tmp_path


# ---------------------------------------------------------------- profiles

def test_a_profile_round_trips():
    profiles.save("شهر مارس", {"date": "التاريخ", "revenue": "الإجمالي", "product": None}, dayfirst=True, currency="EGP")
    got = profiles.get("شهر مارس")
    assert got["mapping"] == {"date": "التاريخ", "revenue": "الإجمالي"}
    assert got["dayfirst"] is True and got["currency"] == "EGP"
    assert profiles.names() == ["شهر مارس"]


def test_an_empty_name_is_refused():
    with pytest.raises(ValueError):
        profiles.save("   ", {"date": "d"})


def test_a_profile_only_points_at_columns_the_file_has():
    profiles.save("p", {"date": "d", "revenue": "r", "product": "gone"})
    assert profiles.apply(profiles.get("p"), ["d", "r"]) == {"date": "d", "revenue": "r"}


def test_matching_picks_the_profile_that_fits_the_headers():
    profiles.save("old", {"date": "a", "revenue": "b"})
    profiles.save("new", {"date": "d", "revenue": "r", "product": "p", "customer": "c"})
    name, share = profiles.match(["d", "r", "p", "c", "extra"])
    assert name == "new" and share == 1.0


def test_no_profiles_and_a_broken_file_both_read_as_empty(monkeypatch, tmp_path):
    assert profiles.load() == {}
    (tmp_path / profiles.FILE).write_text("{not json", encoding="utf-8")
    assert profiles.load() == {}
    assert profiles.match(["a"]) == (None, 0.0)


def test_deleting_a_profile_leaves_the_others():
    profiles.save("a", {"date": "d"})
    profiles.save("b", {"date": "d"})
    profiles.delete("a")
    assert profiles.names() == ["b"]


# ---------------------------------------------------------------- targets

def test_kpi_targets_round_trip_and_a_blank_removes_one():
    targets.set_kpi_targets({"revenue": 250000, "profit": 40000})
    assert targets.kpi_targets() == {"revenue": 250000.0, "profit": 40000.0}
    targets.set_kpi_targets({"revenue": 250000})
    assert targets.kpi_targets() == {"revenue": 250000.0}


def test_a_target_that_is_not_a_number_is_ignored():
    targets.set_kpi_targets({"revenue": "abc", "profit": 10, "nonsense": 5})
    assert targets.kpi_targets() == {"profit": 10.0}


def test_compare_kpis_leaves_out_a_kpi_with_no_actual():
    rows = targets.compare_kpis({"revenue": 200000, "profit": float("nan")},
                                {"revenue": 250000, "profit": 40000})
    assert [r["key"] for r in rows] == ["revenue"]
    assert rows[0]["gap"] == -50000 and rows[0]["met"] is False
    assert rows[0]["gap_pct"] == pytest.approx(-20.0)


def test_a_met_target_is_met():
    rows = targets.compare_kpis({"revenue": 300000}, {"revenue": 250000})
    assert rows[0]["met"] is True and rows[0]["gap"] == 50000


def test_budget_keeps_only_month_keys():
    targets.set_budget({"2025-03": 100, "2025-04": "x", "nonsense": 5, "2025-05": 200})
    assert targets.budget() == {"2025-03": 100.0, "2025-05": 200.0}


def test_budget_months_with_no_sales_are_still_shown():
    df = pd.DataFrame({
        "date": pd.to_datetime(["2025-03-05", "2025-03-06"]),
        "month": pd.to_datetime(["2025-03-01", "2025-03-01"]),
        "revenue": [100.0, 100.0],
        "cancelled": [False, False],
    })
    out = targets.compare_months(df, {"2025-03": 150.0, "2025-04": 500.0})
    assert list(out["month"].dt.strftime("%Y-%m")) == ["2025-03", "2025-04"]
    mar, apr = out.iloc[0], out.iloc[1]
    assert mar["actual"] == 200.0 and mar["variance"] == 50.0 and bool(mar["over"]) is True
    assert apr["actual"] == 0.0 and apr["variance"] == -500.0 and bool(apr["over"]) is False


def test_compare_months_without_data_is_empty_not_an_error():
    assert targets.compare_months(pd.DataFrame(), {"2025-03": 1.0}).empty


# ---------------------------------------------------------------- discounts

def _disc_frame():
    return pd.DataFrame({
        "revenue": [100.0, 100.0, 200.0, 100.0],
        "profit": [40.0, 40.0, 20.0, 50.0],
        "discount": [0.0, 20.0, 100.0, 0.0],
        "product": ["A", "A", "B", "C"],
        "customer": ["x", "y", "z", "w"],
        "date": pd.to_datetime(["2025-03-01"] * 4),
        "cancelled": [False] * 4,
    })


def test_discount_summary_reports_the_money_and_the_margin_gap():
    fr = _disc_frame()
    s = discounts.summary(fr)
    assert s["rows"] == 2
    assert s["total"] == 120.0
    assert s["share_rows"] == pytest.approx(50.0)
    _disc_rev = float(fr.loc[fr["discount"] > 0, "revenue"].sum())
    assert s["of_sales"] == pytest.approx(120.0 / _disc_rev * 100)   # share of the discounted sales only
    # discounted rows: revenue 300, profit 60 -> 20% ; plain rows: revenue 200, profit 90 -> 45%
    assert s["margin_disc"] == pytest.approx(20.0)
    assert s["margin_plain"] == pytest.approx(45.0)
    assert s["margin_gap"] == pytest.approx(25.0)


def test_discount_summary_without_a_discount_column_says_so():
    df = _disc_frame().drop(columns=["discount"])
    s = discounts.summary(df)
    assert s["rows"] == 0 and np.isnan(s["total"])


def test_discounts_by_product_rank_by_money_given_away():
    out = discounts.by_product(_disc_frame())
    assert list(out["product"])[:2] == ["B", "A"]
    assert out["share"].iloc[0] == pytest.approx(100.0 / 120.0 * 100)


def test_rows_at_risk_finds_a_big_discount_that_left_no_profit():
    df = _disc_frame()
    df.loc[2, "profit"] = -10.0          # B: half the sale given away and still no profit
    out = discounts.rows_at_risk(df, min_share=20.0)
    assert len(out) == 1
    assert out["product"].iloc[0] == "B"
    assert out["discount_share"].iloc[0] == pytest.approx(50.0)


def test_a_discounted_row_that_still_makes_money_is_not_at_risk():
    out = discounts.rows_at_risk(_disc_frame(), min_share=20.0)
    assert out.empty


# ---------------------------------------------------------------- margin erosion

def _months(margins, revenue=1000.0):
    """A frame with one month per margin value: profit = margin% of revenue."""
    rows = []
    for i, m in enumerate(margins):
        month = pd.Timestamp("2024-01-01") + pd.DateOffset(months=i)
        rows.append({"date": month + pd.Timedelta(days=25), "month": month,
                     "revenue": revenue, "profit": revenue * m / 100, "cancelled": False})
    return pd.DataFrame(rows)


def test_margin_erosion_is_flagged_when_revenue_holds():
    df = _months([30, 30, 30, 26, 25, 24])
    found = anomaly.margin_erosion(df)
    assert len(found) == 1
    a = found[0]
    assert a.kind == "margin_erosion"
    assert a.expected > a.value          # margin was higher before
    assert a.impact < 0                  # and that cost money


def test_a_stable_margin_is_not_flagged():
    assert anomaly.margin_erosion(_months([30, 30, 30, 30, 30, 30])) == []


def test_a_falling_revenue_is_left_to_the_revenue_detector():
    df = _months([30, 30, 30, 26, 25, 24])
    df.loc[df.index[-3:], "revenue"] = 500.0
    assert anomaly.margin_erosion(df) == []


def test_too_few_months_is_not_a_trend():
    assert anomaly.margin_erosion(_months([30, 30, 20, 15])) == []


def test_margin_erosion_is_part_of_detect_all():
    df = _months([30, 30, 30, 26, 25, 24])
    df["order_id"] = range(len(df))
    kinds = {a.kind for a in anomaly.detect_all(df)}
    assert "margin_erosion" in kinds


def test_margin_erosion_renders_percentages_not_money():
    from waznoun import i18n
    from waznoun.anomaly import Anomaly
    a = Anomaly("margin_erosion", pd.Timestamp("2025-12-01"), "profit", 24.0, 30.0, 6.0, -12000.0, "medium")
    title_ar, why_ar = i18n.render_anomaly("ar", a, "جنيه")
    title_en, why_en = i18n.render_anomaly("en", a, "EGP")
    assert title_ar != "an_margin_erosion" and "24" in why_ar and "30" in why_ar
    assert title_en != "an_margin_erosion" and "24" in why_en and "30" in why_en
    assert "12,000" in why_en


# ---------------------------------------------------------------- what the reviewer found missing

def test_a_row_is_not_called_no_profit_when_there_is_no_profit_column():
    df = pd.DataFrame({"product": ["A"], "revenue": [100.0], "discount": [50.0]})
    assert discounts.rows_at_risk(df).empty


def test_an_unknown_profit_is_not_a_loss():
    df = pd.DataFrame({"product": ["A", "B"], "revenue": [100.0, 100.0], "discount": [50.0, 50.0],
                       "profit": [np.nan, -5.0]})
    out = discounts.rows_at_risk(df)
    assert list(out["product"]) == ["B"]


def test_an_impossible_month_is_not_saved_as_a_budget():
    targets.set_budget({"2025-13": 1000.0, "2025-99": 2000.0, "2025-03": 3000.0})
    assert targets.budget() == {"2025-03": 3000.0}


def test_infinity_is_not_a_target_or_a_budget():
    targets.set_kpi_targets({"revenue": float("inf"), "margin": 30.0})
    assert targets.kpi_targets() == {"margin": 30.0}
    targets.set_budget({"2025-03": float("-inf"), "2025-04": 500.0})
    assert targets.budget() == {"2025-04": 500.0}


def test_a_damaged_profile_entry_does_not_take_the_page_down():
    import os
    from pathlib import Path
    d = Path(os.environ["WAZNOUN_DATA"])
    d.mkdir(parents=True, exist_ok=True)
    (d / "import_profiles.json").write_text(json.dumps({"good": {"mapping": {"date": "d"}}, "bad": None}),
                                            encoding="utf-8")
    assert profiles.names() == ["good"]
    assert profiles.match(["d"])[0] == "good"


def test_a_tie_in_matching_goes_to_the_newest_profile():
    profiles.save("older", {"date": "d", "revenue": "r"})
    data = json.loads((__import__("pathlib").Path(__import__("os").environ["WAZNOUN_DATA"]) / "import_profiles.json").read_text(encoding="utf-8"))
    data["older"]["saved"] = 1000.0
    profiles.save("newer", {"date": "d", "revenue": "r"})
    p = __import__("pathlib").Path(__import__("os").environ["WAZNOUN_DATA"]) / "import_profiles.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["older"]["saved"] = 1000.0
    data["newer"]["saved"] = 2000.0
    p.write_text(json.dumps(data), encoding="utf-8")
    assert profiles.match(["d", "r"])[0] == "newer"
