"""The wording app.py used to build inline, now testable without a page running."""
import pytest

from waznoun import i18n, uilabels


def test_money_keeps_the_currency_and_the_grouped_digits_in_both_languages():
    ar = uilabels.money(1234567.5, "EGP", "ar")
    assert "1,234,568" in ar and "جنيه" in ar
    assert uilabels.money(1234567.5, "EGP", "en") == "1,234,568 EGP"
    # never the word for thousand or million
    for bad in ("ألف", "مليون", "K", "M"):
        assert bad not in ar


def test_percent_uses_the_interface_language():
    assert uilabels.pct(12.34, "en") == "12.3%"
    assert "%" in uilabels.pct(12.34, "ar")


def test_iso_wraps_latin_text_once_and_leaves_wrapped_text_alone():
    once = uilabels.iso("sales.xlsx")
    assert once == "\u2066sales.xlsx\u2069"
    assert uilabels.iso(once) == once


def test_a_known_column_gets_its_translated_name_and_an_unknown_one_keeps_the_header():
    assert uilabels.col_label("price", "en") == i18n.tr("en", "c_price")
    assert uilabels.col_label("price", "ar") == i18n.tr("ar", "c_price")
    assert uilabels.col_label("weird_col", "en") == "weird col"


def test_a_known_cleaning_step_is_translated_and_an_unknown_one_is_shown_as_is():
    assert uilabels.step_label("drop_duplicates", "ar") == i18n.tr("ar", "fix_dups")
    assert uilabels.step_label("something_new", "ar") == "something_new"


def test_the_change_table_reads_a_step_line_and_an_outlier_line():
    rows = uilabels.change_rows(["trim_text:product:12", "outlier:price:clip:5"], "ar")
    assert len(rows) == 2
    head = i18n.tr("ar", "changed_step")
    assert rows[0][head] == i18n.tr("ar", "fix_trim")
    assert rows[0][i18n.tr("ar", "changed_count")] == "12"
    assert rows[1][head] == i18n.tr("ar", "out_clip")


@pytest.mark.parametrize("lang", list(i18n.STRINGS))
def test_every_language_has_the_words_these_labels_use(lang):
    table = i18n.STRINGS[lang]
    for key in list(uilabels.COL_ALIAS.values()) + list(uilabels.STEP_KEYS.values()):
        assert key in table, (lang, key)
    for key in ("changed_step", "out_col", "changed_count", "out_clip", "out_median", "out_drop", "out_keep"):
        assert key in table, (lang, key)


def test_the_return_note_counts_the_rows_and_says_nothing_when_there_are_none():
    import pandas as pd
    from waznoun import schema
    df = pd.DataFrame({schema.RETURN_FIX_COL: [True, False, True]})
    note = uilabels.return_note(df, "ar", schema.RETURN_FIX_COL)
    assert "2" in note and i18n.tr("ar", "rep_return_fixed", n="2") == note
    empty = pd.DataFrame({schema.RETURN_FIX_COL: [False, False]})
    assert uilabels.return_note(empty, "ar", schema.RETURN_FIX_COL) == ""
    assert uilabels.return_note(pd.DataFrame({"a": [1]}), "ar", schema.RETURN_FIX_COL) == ""
    assert uilabels.return_note(None, "ar", schema.RETURN_FIX_COL) == ""


def test_the_return_count_follows_the_rows_it_is_given():
    """A filtered report must not claim rows it left out, so the count is taken from its own frame."""
    import pandas as pd
    from waznoun import schema
    full = pd.DataFrame({schema.RETURN_FIX_COL: [True, True, False], "product": ["A", "B", "A"]})
    part = full[full["product"] == "A"]
    assert "2" in uilabels.return_note(full, "ar", schema.RETURN_FIX_COL)
    assert "1" in uilabels.return_note(part, "ar", schema.RETURN_FIX_COL)
