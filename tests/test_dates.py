"""Date import: the order the page detects has to be the order the frame is built with."""
import numpy as np
import pandas as pd

from waznoun import schema


def _dmy_file(rows=3000, ambiguous=428, seed=0):
    """An Arabic-locale export: day/month/year, most days above 12, a few hundred that could read either way."""
    rng = np.random.RandomState(seed)
    days = rng.randint(13, 29, rows)
    days[:ambiguous] = rng.randint(1, 13, ambiguous)
    months = rng.randint(1, 13, rows)
    months[:ambiguous] = (months[:ambiguous] % 12) + 1
    txt = [f"{d:02d}/{m:02d}/2025" for d, m in zip(days, months)]
    truth = pd.Series(pd.to_datetime([f"2025-{m:02d}-{d:02d}" for d, m in zip(days, months)]))
    return pd.Series(txt), truth


def _ambiguous_rows(truth):
    """Rows a month-first reading would put in a different month."""
    return truth.dt.day.le(12) & truth.dt.day.ne(truth.dt.month)


def test_auto_reading_follows_the_column_not_month_first():
    txt, truth = _dmy_file()
    assert schema.column_order(txt) == "dmy"
    got = schema.parse_dates(txt)                      # no explicit choice: the column decides
    assert int((got.dt.month != truth.dt.month).sum()) == 0
    assert int(got.isna().sum()) == 0


def test_explicit_choice_wins():
    txt, truth = _dmy_file()
    assert int((schema.parse_dates(txt, True).dt.month != truth.dt.month).sum()) == 0
    wrong = int((schema.parse_dates(txt, False).dt.month != truth.dt.month).sum())
    assert wrong == int(_ambiguous_rows(truth).sum())    # month-first moves exactly those rows into another month
    assert wrong > 380


def test_month_first_file_is_read_month_first():
    rng = np.random.RandomState(1)
    months = rng.randint(1, 13, 2000)
    days = rng.randint(13, 29, 2000)
    txt = pd.Series([f"{m:02d}/{d:02d}/2025" for m, d in zip(months, days)])
    truth = pd.Series(pd.to_datetime([f"2025-{m:02d}-{d:02d}" for m, d in zip(months, days)]))
    assert schema.column_order(txt) == "mdy"
    got = schema.parse_dates(txt)
    assert int((got.dt.month != truth.dt.month).sum()) == 0


def test_excel_serials_survive_next_to_text_dates():
    txt, truth = _dmy_file()
    serial = (truth - pd.Timestamp("1899-12-30")).dt.days
    idx = np.random.RandomState(7).choice(len(txt), 565, replace=False)
    mixed = txt.astype(object).copy()          # object, so numbers and text can share the column
    mixed.iloc[idx] = serial.iloc[idx].astype(float)
    got = schema.parse_dates(mixed)
    assert int(got.isna().sum()) == 0
    assert int((got.dt.month != truth.dt.month).sum()) == 0
    assert int((got.dt.day != truth.dt.day).sum()) == 0


def test_all_serial_column_still_works():
    serial = pd.Series([45678.0, 45679.0, 45680.0])
    got = schema.parse_dates(serial)
    assert list(got.dt.strftime("%Y-%m-%d")) == ["2025-01-21", "2025-01-22", "2025-01-23"]


def test_mixed_order_rows_each_get_their_own_reading():
    txt = pd.Series(["14/03/2025", "03/04/2025", "25/12/2025", "07/01/2025"])
    got = schema.parse_dates(txt)
    # first values over 12 can only be days; the rest follow the column's day-first default
    assert got.dt.strftime("%Y-%m-%d").tolist() == ["2025-03-14", "2025-04-03", "2025-12-25", "2025-01-07"]


def test_standardize_uses_the_same_reading():
    txt, truth = _dmy_file()
    df = pd.DataFrame({"order date": txt, "amount": range(len(txt))})
    mapping = schema.detect_mapping(df)
    frame = schema.standardize(df, mapping)
    assert int((frame["date"].dt.month != truth.dt.month).sum()) == 0
    forced = schema.standardize(df, mapping, dayfirst=False)
    assert int((forced["date"].dt.month != truth.dt.month).sum()) == int(_ambiguous_rows(truth).sum())


def test_date_order_reports_the_best_reading():
    txt, _ = _dmy_file()
    df = pd.DataFrame({"date": txt})
    info = schema.date_order(df, {"date": "date"})
    assert info["state"] == "dmy" and info["best"] == "dmy"
