"""The six optional columns: discount, channel, salesperson, branch, supplier, stock.

None of them is required. A file without them must behave exactly as before, and a file with them must
read them the same way in English and Arabic.
"""
import numpy as np
import pandas as pd

from waznoun import cleaning, schema


def _frame(n=12, **extra):
    base = {
        "date": pd.date_range("2025-01-01", periods=n),
        "product": ["A", "B"] * (n // 2),
        "quantity": np.ones(n),
        "revenue": np.full(n, 100.0),
    }
    base.update(extra)
    return pd.DataFrame(base)


def test_english_headers_are_detected():
    raw = _frame(discount=np.full(12, 5.0), channel=["web", "shop"] * 6, salesperson=["sara"] * 12,
                 branch=["cairo"] * 12, supplier=["acme"] * 12, stock=np.full(12, 7))
    m = schema.detect_mapping(raw)
    for key in ("discount", "channel", "salesperson", "branch", "supplier", "stock"):
        assert m[key] == key, (key, m[key])


def test_arabic_headers_are_detected():
    raw = _frame(**{"الخصم": np.full(12, 5.0), "قناة البيع": ["ويب"] * 12, "المندوب": ["سارة"] * 12,
                    "المورد": ["أكمي"] * 12, "المخزون": np.full(12, 3)})
    m = schema.detect_mapping(raw)
    assert m["discount"] == "الخصم"
    assert m["channel"] == "قناة البيع"
    assert m["salesperson"] == "المندوب"
    assert m["supplier"] == "المورد"
    assert m["stock"] == "المخزون"


def test_a_branch_is_not_a_city():
    """الفرع used to be read as city, which made every branch comparison wrong."""
    raw = _frame(**{"الفرع": ["فرع أ"] * 12, "المدينة": ["الجيزة"] * 12})
    m = schema.detect_mapping(raw)
    assert m["branch"] == "الفرع"
    assert m["city"] == "المدينة"


def test_percent_discount_becomes_money():
    raw = _frame(**{"discount %": np.full(12, 10.0)})
    df = schema.standardize(raw, schema.detect_mapping(raw))
    assert df["discount_pct"].iloc[0] == 10.0
    assert df["discount"].iloc[0] == 10.0          # 10% of a 100 sale


def test_amount_discount_stays_money():
    raw = _frame(discount=np.full(12, 10.0))
    df = schema.standardize(raw, schema.detect_mapping(raw))
    assert df["discount"].iloc[0] == 10.0
    assert "discount_pct" not in df.columns


def test_a_discount_never_changes_revenue_by_itself():
    """The totals must not move because a discount column exists: the analysis decides what to do with it."""
    plain = schema.standardize(_frame(), schema.detect_mapping(_frame()))
    with_discount = _frame(discount=np.full(12, 10.0))
    disc = schema.standardize(with_discount, schema.detect_mapping(with_discount))
    assert disc["revenue"].sum() == plain["revenue"].sum() == 1200.0


def test_capabilities_are_false_without_the_columns():
    df = schema.standardize(_frame(), schema.detect_mapping(_frame()))
    caps = schema.capabilities(df)
    for key in ("discounts", "channels", "salespeople", "branches", "suppliers", "stock"):
        assert caps[key] is False, key


def test_capabilities_are_true_with_the_columns():
    raw = _frame(discount=np.full(12, 5.0), channel=["web"] * 12, salesperson=["sara"] * 12,
                 branch=["cairo"] * 12, supplier=["acme"] * 12, stock=np.full(12, 4))
    caps = schema.capabilities(schema.standardize(raw, schema.detect_mapping(raw)))
    for key in ("discounts", "channels", "salespeople", "branches", "suppliers", "stock"):
        assert caps[key] is True, key


def test_cleaning_flags_a_discount_bigger_than_the_sale():
    raw = _frame(discount=np.full(12, 500.0))
    df = schema.standardize(raw, schema.detect_mapping(raw))
    keys = {i.key for i in cleaning.detect_issues(df)}
    assert "discount_above_revenue" in keys


def test_cleaning_flags_a_negative_discount():
    raw = _frame(discount=np.full(12, -5.0))
    df = schema.standardize(raw, schema.detect_mapping(raw))
    keys = {i.key for i in cleaning.detect_issues(df)}
    assert "discount_negative" in keys


def test_cleaning_flags_negative_stock():
    raw = _frame(stock=np.full(12, -2.0))
    df = schema.standardize(raw, schema.detect_mapping(raw))
    keys = {i.key for i in cleaning.detect_issues(df)}
    assert "stock_negative" in keys


def test_every_issue_key_is_translated_in_all_five_languages():
    from waznoun import i18n
    keys = ["discount_negative", "discount_above_revenue", "stock_negative"]
    missing = {}
    for lang, table in i18n.STRINGS.items():
        gaps = [f"issue_{k}" for k in keys if f"issue_{k}" not in table]
        if gaps:
            missing[lang] = gaps
    assert not missing, missing
