"""A currency that arrives in its own column must be read, so the totals never mix currencies."""
import pandas as pd

from waznoun import schema


def _file(values, col="currency"):
    return pd.DataFrame({
        "date": ["01/03/2025", "02/03/2025", "03/03/2025", "04/03/2025"],
        "product": ["A", "A", "B", "B"],
        "revenue": [1000.0, 200.0, 300.0, 400.0],
        col: values,
    })


def test_a_currency_code_column_is_detected_and_kept_per_row():
    df = _file(["EGP", "USD", "SAR", "USD"])
    mapping = schema.detect_mapping(df)
    assert mapping["currency"] == "currency"
    frame = schema.standardize(df, mapping)
    assert schema.frame_currencies(frame) == {"USD": 2, "EGP": 1, "SAR": 1}
    assert frame["currency"].notna().all()


def test_a_currency_symbol_column_works_too():
    df = _file(["ج.م", "$", "ر.س", "$"], col="العملة")
    mapping = schema.detect_mapping(df)
    assert mapping["currency"] == "العملة"
    frame = schema.standardize(df, mapping)
    assert schema.frame_currencies(frame) == {"USD": 2, "EGP": 1, "SAR": 1}


def test_an_ordinary_text_column_is_not_taken_for_currency():
    df = _file(["Cairo", "Alex", "Giza", "Tanta"], col="city")
    mapping = schema.detect_mapping(df)
    assert mapping["currency"] is None


def test_one_currency_in_the_column_reports_one_currency():
    df = _file(["EGP"] * 4)
    frame = schema.standardize(df, schema.detect_mapping(df))
    assert schema.frame_currencies(frame) == {"EGP": 4}
