"""One product, one name: spellings that are the same word must not split a product in two."""
import pandas as pd

from waznoun import cleaning, names, reports, store


def test_norm_makes_arabic_spellings_equal():
    assert names.norm("أحمد") == names.norm("احمد") == names.norm("أحمـد")
    assert names.norm("شامبو ") == names.norm("  شامبو") == "شامبو"
    assert names.norm("Panadol  Extra") == names.norm("panadol extra")
    assert names.norm("مستشفى") == names.norm("مستشفي")
    assert names.norm(None) == "" and names.norm(float("nan")) == ""


def test_norm_keeps_different_words_apart():
    assert names.norm("شامبو") != names.norm("بلسم")
    assert names.norm("شامبو") != names.norm("Shampoo")      # two languages need a human decision


def test_unify_merges_variants_and_counts_rows():
    df = pd.DataFrame({"product": ["شامبو", "شامبو ", "أحمد", "احمد", "بلسم"]})
    out, n = names.unify(df, "product")
    assert n == 2
    assert sorted(out["product"].unique()) == sorted(["شامبو", "أحمد", "بلسم"])


def test_unify_uses_the_most_used_spelling():
    df = pd.DataFrame({"product": ["أحمد", "احمد", "احمد", "احمد"]})
    out, _ = names.unify(df, "product")
    assert out["product"].unique().tolist() == ["احمد"]


def test_aliases_join_two_languages():
    df = pd.DataFrame({"product": ["شامبو", "Shampoo", "بلسم"]})
    aliases = names.parse_aliases("# تعليق\nShampoo = شامبو\n\n")
    out, n = names.apply_aliases(df, "product", aliases)
    assert n == 1
    assert out["product"].value_counts()["شامبو"] == 2


def test_parse_aliases_ignores_junk():
    assert names.parse_aliases("no equals sign\n= nothing\nx = \n") == {}


def test_auto_clean_actually_unifies_names(messy):
    """The automatic pass used to list the step with no columns, so it never ran."""
    out, _rep, log = cleaning.auto_clean(messy)
    assert "product" in out
    assert out["product"].map(names.norm).nunique() == out["product"].nunique()


def test_auto_clean_merges_a_split_product(messy):
    before = messy.copy()
    before["product"] = before["product"].astype("string")
    idx = before.index[:5]
    before.loc[idx, "product"] = "بانادول"
    before.loc[before.index[5:9], "product"] = "بانادول "
    out, _rep, _log = cleaning.auto_clean(before)
    assert (out["product"] == "بانادول").sum() >= 9


def test_store_keeps_currency_settings(tmp_path, monkeypatch, frame):
    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path))
    extras = {"fx_on": True, "fx_base": "EGP", "fx_rates": {"USD": 48.5}, "blank_currency_as": "EGP"}
    store.save_project("sara", raw=frame, currency="EGP", extras=extras)
    back = store.load_project("sara")
    assert back["currency"] == "EGP"
    assert back["extras"]["fx_on"] is True and back["extras"]["fx_rates"] == {"USD": 48.5}


def test_one_accounts_saved_work_is_not_another_accounts(tmp_path, monkeypatch, frame):
    """The app used to offer the newest project on the machine to whoever signed in next. A saved
    project belongs to the account that saved it, so the lookup for someone else's work is gone."""
    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path))
    store.save_project("admin", raw=frame)
    assert store.info("admin") is not None
    assert store.info("viewer") is None
    assert not hasattr(store, "latest_project")


def test_excel_report_says_which_rows_were_left_out(frame):
    note = "40 rows in another currency (USD 40) are not in these numbers."
    blob = reports.build_excel(frame, "en", "EGP", False, excluded=note)
    import io
    got = pd.read_excel(io.BytesIO(blob), sheet_name=0, header=None).astype(str).values.tolist()
    flat = " ".join(" ".join(r) for r in got)
    assert "40 rows in another currency" in flat


def test_pdf_report_accepts_the_note(frame):
    blob = reports.build_pdf(frame, "ar", "EGP", "", False, "", excluded="40 صف بعملات تانية")
    assert blob[:4] == b"%PDF" and len(blob) > 5000


def test_report_warns_when_cost_is_missing(frame):
    """Profit computed with no cost looks real: the report has to say so."""
    import io
    bare = frame.drop(columns=[c for c in ("cost", "profit") if c in frame.columns])
    blob = reports.build_excel(bare, "en", "EGP")
    txt = " ".join(" ".join(map(str, r)) for r in pd.read_excel(io.BytesIO(blob), sheet_name=0, header=None).astype(str).values.tolist())
    assert "have a cost" in txt
    full = reports.build_excel(frame, "en", "EGP")
    txt2 = " ".join(" ".join(map(str, r)) for r in pd.read_excel(io.BytesIO(full), sheet_name=0, header=None).astype(str).values.tolist())
    assert "have a cost" not in txt2


def test_every_key_used_by_the_compare_page_exists():
    """A missing key shows its raw name on the page, like 'cmp_revenue' did."""
    from waznoun import i18n
    for key in ("cmp_revenue", "cmp_same_cust", "cmp_lost", "cmp_new", "cmp_lead", "cmp_week_title", "cmp_cust_title", "cmp_prod_title"):
        assert key in i18n.EN, key
        assert i18n.tr("ar", key) != key, key


def _frame(rows, cols):
    return pd.DataFrame(rows, columns=cols)


def test_a_shared_price_alone_never_suggests_a_pair():
    df = _frame([("تي شيرت قطن", 100.0, 60.0), ("كوب", 100.0, 60.0), ("طبق", 100.0, 60.0)],
                ["product", "price", "cost"])
    assert names.suggest(df, "product") == []


def test_price_and_cost_with_a_related_name_is_suggested():
    df = _frame([("شامبو هيربال", 100.0, 60.0, "عناية"), ("شامبو هيربال 400 مل", 100.0, 60.0, "عناية")],
                ["product", "price", "cost", "category"])
    sug = names.suggest(df, "product")
    assert [(s["why"]) for s in sug] == ["money"], sug


def test_a_file_without_a_cost_column_still_gets_price_suggestions():
    df = _frame([("شامبو هيربال", 100.0), ("شامبو هيربال 400 مل", 100.0)], ["product", "price"])
    sug = names.suggest(df, "product")
    assert [s["why"] for s in sug] == ["price"], sug


def test_a_different_category_keeps_two_names_apart():
    df = _frame([("شامبو هيربال", 100.0, 60.0, "عناية"), ("شامبو هيربال 400 مل", 100.0, 60.0, "منظفات")],
                ["product", "price", "cost", "category"])
    assert names.suggest(df, "product") == []


def test_a_crowded_price_group_only_suggests_names_that_look_alike():
    df = _frame([("شامبو هيربال", 100.0, 60.0, "عناية"), ("شامبو هيربال 400 مل", 100.0, 60.0, "عناية"),
                 ("كوب", 100.0, 60.0, "عناية"), ("طبق", 100.0, 60.0, "عناية")],
                ["product", "price", "cost", "category"])
    sug = names.suggest(df, "product")
    assert [(s["a"], s["b"], s["why"]) for s in sug] == [("شامبو هيربال", "شامبو هيربال 400 مل", "money")], sug
