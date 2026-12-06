"""Currency conversion: only the rates the user typed, never a guessed one."""
import numpy as np
import pandas as pd

from waznoun import fx, schema


def _frame():
    raw = pd.DataFrame({
        "date": ["01/03/2025", "02/03/2025", "03/03/2025", "04/03/2025"],
        "product": ["A", "A", "B", "B"],
        "quantity": [1, 1, 1, 1],
        "revenue": ["1,000 ج.م", "$100", "500 ج.م", "50 ر.س"],
    })
    return schema.standardize(raw, schema.detect_mapping(raw))


def test_parse_rates_reads_the_forms_people_type():
    rates, bad = fx.parse_rates("USD 48.5\nSAR,13.0\nEUR = 52\nGBP;60\n\nrubbish line\nUSD 0\nABC -3")
    assert rates == {"USD": 48.5, "SAR": 13.0, "EUR": 52.0, "GBP": 60.0}
    assert bad == ["rubbish line", "USD 0", "ABC -3"]


def test_missing_rates_names_what_is_missing():
    frame = _frame()
    assert fx.missing_rates(frame, "EGP", {"USD": 48.5}) == ["SAR"]
    assert fx.missing_rates(frame, "EGP", {"USD": 48.5, "SAR": 13.0}) == []


def test_conversion_adds_up_to_the_typed_rates():
    frame = _frame()
    out = fx.convert(frame, "EGP", {"USD": 48.5, "SAR": 13.0})
    assert out is not None
    assert (out["currency"] == "EGP").all()
    expected = 1000 + 100 * 48.5 + 500 + 50 * 13.0
    assert abs(float(out["revenue"].sum()) - expected) < 1e-6
    assert float(out["fx_rate"].sum()) == 1 + 48.5 + 1 + 13.0


def test_no_rate_means_no_conversion_at_all():
    frame = _frame()
    assert fx.convert(frame, "EGP", {"USD": 48.5}) is None          # SAR has no rate: refuse, do not guess
    assert fx.convert(frame, "EGP", {}) is None


def test_zero_and_negative_rates_are_rejected():
    rates, bad = fx.parse_rates("USD 0\nSAR -5\nEUR nan")
    assert rates == {}
    assert len(bad) == 3


def test_codes_in_reports_the_file_currencies():
    assert set(fx.codes_in(_frame())) == {"EGP", "USD", "SAR"}
    assert fx.codes_in(None) == []
