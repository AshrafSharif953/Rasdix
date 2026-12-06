"""Labels the UI asks for by key, and the hero reason line when no single product explains the change."""
import numpy as np
import pandas as pd

from waznoun import bridge, i18n, schema


def test_every_mapping_field_has_a_label_in_all_five_languages():
    missing = {}
    for lang, table in i18n.STRINGS.items():
        gaps = [f"f_{key}" for key in schema.CANONICAL if f"f_{key}" not in table]
        if gaps:
            missing[lang] = gaps
    assert not missing, missing


def test_f_time_is_translated_everywhere():
    for lang, table in i18n.STRINGS.items():
        assert table["f_time"] and table["f_time"] != "f_time", lang


def _no_product_file(rows=800, seed=1):
    rng = np.random.RandomState(seed)
    return pd.DataFrame({
        "date": pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.randint(0, 300, rows), unit="D"),
        "product": [None] * rows,
        "quantity": rng.randint(1, 4, rows).astype(float),
        "revenue": rng.randint(100, 900, rows).astype(float),
    })


def test_hero_reason_names_another_group_when_no_product_moves():
    raw = _no_product_file()
    raw["city"] = [["Cairo", "Alex", "Giza"][i % 3] for i in range(len(raw))]
    raw.loc[raw.index[:60], "city"] = "Tanta"
    raw.loc[raw.index[:60], "revenue"] = 5000.0
    df = schema.standardize(raw, schema.detect_mapping(raw))
    b = bridge.bridge(df)
    assert b is not None
    assert b["top_up"] == [] and b["top_down"] == []
    alt = bridge.alt_dim(df, b)
    assert alt is not None and alt[1] and alt[1].lower() != "nan"


def test_alt_dim_is_none_when_there_is_nothing_to_name():
    raw = _no_product_file()
    df = schema.standardize(raw, schema.detect_mapping(raw))
    assert bridge.alt_dim(df, bridge.bridge(df)) is None


def test_the_positive_return_wording_exists_in_all_five_languages():
    for lang, table in i18n.STRINGS.items():
        assert table.get("issue_return_positive"), lang
        assert "{n}" in table.get("rep_return_fixed", ""), lang
