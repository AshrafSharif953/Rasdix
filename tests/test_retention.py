"""Retention and cohorts: measured from the dates, with young cohorts left blank instead of zeroed."""
import pandas as pd

from waznoun import retention


def _frame(rows):
    df = pd.DataFrame(rows, columns=["customer", "date", "revenue"])
    df["date"] = pd.to_datetime(df["date"])
    return df


def test_a_cohort_that_comes_back():
    df = _frame([
        ("A", "2026-01-05", 100), ("B", "2026-01-06", 100),
        ("A", "2026-02-05", 100),                       # A came back, B did not
        ("A", "2026-03-05", 100),
    ])
    t = retention.cohort_table(df, months=3)
    jan = t[t["cohort"] == "2026-01"].iloc[0]
    assert jan["customers"] == 2
    assert jan["m0"] == 1.0
    assert jan["m1"] == 0.5
    assert jan["m2"] == 0.5
    assert jan["m3"] is None                            # April is not in the file yet


def test_the_rate_averages_only_the_cohorts_that_could_be_measured():
    df = _frame([
        ("A", "2026-01-05", 100), ("B", "2026-01-06", 100),
        ("A", "2026-02-05", 100), ("C", "2026-02-10", 100),
        ("A", "2026-03-05", 100), ("C", "2026-03-20", 100),
    ])
    r = retention.retention_rate(df)
    assert r["cohorts"] == 2                            # January (A, B) and February (C)
    assert r["customers"] == 3
    assert round(r["m1"], 4) == 0.75                    # (0.5 from January + 1.0 from February) / 2
    assert r["best"] == ("2026-02", 1.0)
    assert r["worst"] == ("2026-01", 0.5)


def test_one_month_of_data_says_nothing_rather_than_zero():
    df = _frame([("A", "2026-01-05", 100), ("B", "2026-01-09", 100)])
    r = retention.retention_rate(df)
    assert r["m1"] is None and r["m3"] is None
    assert r["cohorts"] == 1


def test_cancelled_orders_do_not_count_as_coming_back():
    df = _frame([("A", "2026-01-05", 100), ("B", "2026-01-06", 100),
                 ("A", "2026-02-05", 100), ("B", "2026-02-09", 100)])
    df["cancelled"] = [False, False, True, False]        # A's February order was cancelled
    t = retention.cohort_table(df, months=1)
    assert t.iloc[0]["m1"] == 0.5                        # only B really came back


def test_it_needs_a_customer_and_a_date():
    assert retention.cohort_table(pd.DataFrame({"customer": ["A"], "revenue": [1.0]})).empty
    assert retention.cohort_table(pd.DataFrame()).empty
    assert retention.retention_rate(pd.DataFrame())["m1"] is None


def test_the_columns_are_stable():
    df = _frame([("A", "2026-01-05", 100)])
    t = retention.cohort_table(df, months=2)
    assert list(t.columns) == ["cohort", "customers", "m0", "m1", "m2"]
