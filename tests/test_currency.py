"""A file with more than one currency must never be summed as if it were one."""
import numpy as np
import pandas as pd

from waznoun import schema


def _mixed_file(rows=1200):
    rng = np.random.RandomState(3)
    days = rng.randint(1, 29, rows)
    months = rng.randint(1, 13, rows)
    dates = [f"{d:02d}/{m:02d}/2025" for d, m in zip(days, months)]
    money = []
    for i in range(rows):
        if i % 3 == 0:
            money.append(f"{rng.randint(100, 900):,} ج.م")
        elif i % 3 == 1:
            money.append(f"${rng.randint(100, 900):,}")
        else:
            money.append(f"{rng.randint(100, 900):,} ر.س")
    return pd.DataFrame({"date": dates, "product": [f"P{i % 7}" for i in range(rows)], "revenue": money})


def test_each_row_keeps_the_currency_it_was_written_in():
    df = _mixed_file()
    frame = schema.standardize(df, schema.detect_mapping(df))
    counts = schema.frame_currencies(frame)
    assert set(counts) == {"EGP", "USD", "SAR"}
    assert sum(counts.values()) == len(df)
    assert abs(counts["EGP"] - 400) <= 1


def test_a_single_currency_column_reports_one_currency():
    df = pd.DataFrame({"date": ["01/03/2025", "02/03/2025"], "revenue": ["1,200 ج.م", "900 ج.م"]})
    frame = schema.standardize(df, schema.detect_mapping(df))
    assert schema.frame_currencies(frame) == {"EGP": 2}


def test_plain_numbers_report_no_currency():
    df = pd.DataFrame({"date": ["01/03/2025", "02/03/2025"], "revenue": [1200.0, 900.0]})
    frame = schema.standardize(df, schema.detect_mapping(df))
    assert schema.frame_currencies(frame) == {}


def test_one_currency_slice_never_mixes_totals():
    df = _mixed_file()
    frame = schema.standardize(df, schema.detect_mapping(df))
    codes = frame["currency"].fillna("").astype(str)
    mixed_total = float(frame["revenue"].sum())
    egp = frame[codes.eq("EGP")]
    assert float(egp["revenue"].sum()) < mixed_total
    assert len(egp) < len(frame)
    assert set(egp["currency"]) == {"EGP"}
