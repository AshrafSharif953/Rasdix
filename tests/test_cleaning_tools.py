"""The cleaning tools a manager uses without reading code: automatic rules, outliers, cleaned-file exports."""
import io

import numpy as np
import pandas as pd
import pytest

from waznoun import cleaning, outliers, reports, webmode


def messy():
    return pd.DataFrame({
        "date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-02", "2025-01-03", None, "2025-01-04"]),
        "revenue": [100.0, 200.0, 200.0, -50.0, 300.0, 400.0],
        "quantity": [1, 2, 2, 1, 3, 4],
        "price": [100.0, 100.0, 100.0, -50.0, 100.0, 100.0],
        "cost": [50.0, 60.0, 60.0, 10.0, 90.0, 100.0],
        "profit": [50.0, 140.0, 140.0, -60.0, 210.0, 300.0],
        "product": ["  Tea ", "tea", "tea", "Coffee", "Coffee", "Water"],
        "status": ["completed", "completed", "completed", "returned", "completed", "completed"],
    })


def test_auto_clean_reports_every_step_it_runs():
    out, report, log = cleaning.auto_clean(messy())
    steps = [r["key"] for r in report]
    assert "drop_duplicates" in steps and "drop_missing_dates" in steps
    assert len(out) == 4                      # one duplicate and one undated row gone
    assert all(r["before"] >= r["after"] for r in report)
    assert report[0]["before"] == 6
    assert any(l.startswith("drop_duplicates") for l in log)


def test_auto_clean_leaves_a_return_negative():
    out, _, _ = cleaning.auto_clean(messy())
    coffee = out[out["product"].str.strip().str.lower() == "coffee"]
    assert (coffee["revenue"] < 0).all()      # a returned order is not a typo
    tea = out[out["product"].str.strip().str.lower() == "tea"]
    assert tea["product"].nunique() == 1      # one spelling for the same product, spaces trimmed


def test_auto_clean_is_stable_when_there_is_nothing_to_fix():
    clean = pd.DataFrame({"date": pd.to_datetime(["2025-01-01", "2025-01-02"]), "revenue": [10.0, 20.0],
                          "product": ["a", "b"]})
    out, report, log = cleaning.auto_clean(clean)
    assert len(out) == 2 and log == []


def test_outliers_catch_one_extreme_in_a_flat_column():
    df = pd.DataFrame({"revenue": [10.0] * 40 + [500000.0], "quantity": [1] * 41})
    found = outliers.find_outliers(df)
    assert [o.column for o in found] == ["revenue"]
    assert found[0].count == 1 and found[0].examples == [500000.0]


def test_outliers_need_enough_rows_to_mean_anything():
    assert outliers.find_outliers(pd.DataFrame({"revenue": [1.0, 2.0, 1000.0]})) == []


@pytest.mark.parametrize("action", ["clip", "median", "drop"])
def test_outlier_actions_change_only_the_outliers(action):
    df = pd.DataFrame({"revenue": [10.0] * 40 + [500000.0], "quantity": [1] * 41})
    out, log = outliers.apply_outliers(df, {"revenue": action})
    assert log == [f"outlier:revenue:{action}:1"]
    if action == "drop":
        assert len(out) == 40
    else:
        assert len(out) == 41
        assert float(out["revenue"].max()) < 500000.0
    if action == "median":
        assert float(out["revenue"].iloc[-1]) == 10.0


def test_outlier_keep_changes_nothing():
    df = pd.DataFrame({"revenue": [10.0] * 40 + [500000.0]})
    out, log = outliers.apply_outliers(df, {"revenue": "keep"})
    assert log == [] and len(out) == 41


def test_cleaned_excel_carries_a_changes_sheet():
    df = messy().dropna(subset=["date"])
    changes = [{"Step": "Drop duplicate rows", "Column": "-", "Rows": "1"}]
    data = reports.build_data_excel(df, changes, "en")
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(data))
    assert "Data" in wb.sheetnames and "Changes" in wb.sheetnames
    ws = wb["Changes"]
    assert ws["A2"].value == "Drop duplicate rows"
    assert wb["Data"].max_row == len(df) + 1


def test_cleaned_csv_is_the_cleaned_frame():
    df = messy().dropna(subset=["date"])
    text = reports.build_csv(df).decode("utf-8-sig")
    assert text.count("\n") == len(df) + 1


def test_web_mode_follows_the_environment(monkeypatch):
    monkeypatch.delenv("WAZNOUN_MODE", raising=False)
    assert webmode.is_web() is False
    monkeypatch.setenv("WAZNOUN_MODE", "web")
    assert webmode.is_web() is True
    monkeypatch.setenv("WAZNOUN_MODE", "offline")
    assert webmode.is_web() is False
