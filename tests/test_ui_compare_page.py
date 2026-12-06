"""The compare page runs outside app.py, with a stand-in for Streamlit.

The stand-in returns whatever the page asks for, so a test can play the part of the reader: picking
dates, opening the page with no data, or picking a period that runs backwards.
"""
import pandas as pd

from waznoun import compare, i18n, schema
from waznoun.ui import compare_page as ui_compare

LANGS = list(i18n.LANG_NAMES)


class FakeSt:
    """A stand-in that records every call on one shared list, including calls made on a column."""

    def __init__(self, log=None, answers=None):
        self.calls = log if log is not None else []
        self.answers = answers or {}

    def __getattr__(self, name):
        def call(*a, **k):
            self.calls.append((name, a[0] if a else "", a[1] if len(a) > 1 else None))
            return FakeSt(self.calls, self.answers)
        return call

    def __enter__(self):
        return self

    def __exit__(self, *x):
        return False

    def columns(self, n, **k):
        return [FakeSt(self.calls, self.answers) for _ in range(n if isinstance(n, int) else len(n))]

    def date_input(self, label, value=None, key=None, **k):
        self.calls.append(("date_input", label, self.answers.get(key, value)))
        return self.answers.get(key, value)


def _frame():
    """Two months of sales, so the page can cut them into two periods."""
    spec = [
        ("2025-01-06", "A", "Chair", 100.0), ("2025-01-07", "B", "Desk", 50.0),
        ("2025-01-13", "A", "Chair", 100.0), ("2025-01-13", "C", "Lamp", 40.0),
        ("2025-02-03", "A", "Chair", 120.0), ("2025-02-04", "B", "Desk", 50.0),
        ("2025-02-10", "A", "Chair", 120.0), ("2025-02-10", "D", "Lamp", 30.0),
    ]
    rows = [{"date": d, "order_id": f"o{i}", "customer": c, "product": p, "quantity": 1,
             "price": rev, "revenue": rev, "cost": rev * 0.6, "profit": rev * 0.4,
             "status": "completed"} for i, (d, c, p, rev) in enumerate(spec)]
    return schema.standardize(pd.DataFrame(rows), schema.detect_mapping(pd.DataFrame(rows)))


def run_page(lang="en", frame=None, answers=None, has_data=True):
    frame = _frame() if frame is None else frame
    before = frame.copy(deep=True) if isinstance(frame, pd.DataFrame) else frame
    st = FakeSt(answers=answers)
    c = ui_compare.CompareCtx(
        st=st, t=lambda key, **kw: i18n.tr(lang, key, **kw),
        page_title=lambda *a, **k: None, need_data=lambda *a, **k: has_data, frame=lambda: frame,
        compare=compare, M=lambda v: f"{v:.2f}", P=lambda v: f"{v:.4f}", iso=str,
        page_icons={"nav_compare": "chart"},
    )
    ui_compare.compare_page(c)
    return st, frame, before


def _metrics(st):
    return [(str(label), str(value)) for kind, label, value in st.calls if kind == "metric"]


def _text(st, kinds=("caption", "subheader", "info", "error", "markdown")):
    return " ".join(str(v) for k, v, _ in st.calls if k in kinds)


def test_the_compare_page_runs_outside_app_py():
    st, _after, _before = run_page()
    kinds = [k for k, _, _ in st.calls]
    assert kinds.count("metric") >= 6        # two revenue figures, a shared-customer figure, the bridge
    assert kinds.count("dataframe") == 3     # customers, weekdays, products
    assert "date_input" in kinds
    # the first table is the customer table, with its translated headings and the shared customers in it
    first = [v for k, v, _ in st.calls if k == "dataframe"][0]
    t = lambda key: i18n.tr("en", key)
    assert list(first.columns) == [t("cmp_col_name"), t("cmp_col_a"), t("cmp_col_b"),
                                   t("cmp_col_delta"), t("cmp_col_pct")]
    assert "A" in [str(x) for x in first[t("cmp_col_name")]]


def test_the_compare_page_speaks_every_language_it_ships():
    for lang in LANGS:
        st, _, _ = run_page(lang)
        shown = _text(st)
        assert i18n.tr(lang, "cmp_lead") in shown, lang
        assert i18n.tr(lang, "cmp_bridge_title") in shown, lang
        for key in ("cmp_lead", "cmp_bridge_title", "cmp_cust_title", "cmp_prod_title", "cmp_note"):
            assert key not in shown, (lang, key)


def test_the_bridge_adds_up_to_the_change_it_explains():
    """Same customers, lost customers and new customers must add up to the change in revenue."""
    st, _after, _before = run_page()
    rows = _metrics(st)              # a list, not a dict: two metrics carry the shared-customer label
    t = lambda key: i18n.tr("en", key)
    a = float(rows[0][1])            # period A revenue
    b = float(rows[1][1])            # period B revenue
    kpi_shared = float(rows[2][1])   # the third box: what the shared customers did
    same, lost, new = (float(v) for _, v in rows[3:6])
    assert round(same + lost + new, 2) == round(b - a, 2)
    assert round(kpi_shared, 2) == round(same, 2)   # the box and the bridge must not disagree


def test_the_dates_the_reader_picks_are_the_dates_that_are_compared():
    """The page must compare the two periods the reader chose, not the ones it suggested."""
    answers = {"cmp_a1": pd.Timestamp("2025-01-01").date(), "cmp_a2": pd.Timestamp("2025-01-31").date(),
               "cmp_b1": pd.Timestamp("2025-02-01").date(), "cmp_b2": pd.Timestamp("2025-02-28").date()}
    st, _after, _before = run_page(answers=answers)
    rows = dict(_metrics(st))
    t = lambda key: i18n.tr("en", key)
    assert float(rows[f"{t('cmp_col_a')} · {t('cmp_revenue')}"]) == 290.0   # A 200 + B 50 + C 40
    assert float(rows[f"{t('cmp_col_b')} · {t('cmp_revenue')}"]) == 320.0   # A 240 + B 50 + D 30


def test_a_period_that_runs_backwards_is_refused_with_a_message():
    answers = {"cmp_a1": pd.Timestamp("2025-02-28").date(), "cmp_a2": pd.Timestamp("2025-01-01").date()}
    st, _after, _before = run_page(answers=answers)
    assert i18n.tr("en", "cmp_no_shared") in _text(st, ("error",))
    assert _metrics(st) == []


def test_a_file_with_no_dates_gets_a_message_and_no_figures():
    frame = pd.DataFrame({"revenue": [10.0, 20.0], "customer": ["A", "B"]})
    st, _after, _before = run_page(frame=frame)
    assert i18n.tr("en", "cmp_no_shared") in _text(st, ("info",))
    assert _metrics(st) == []


def test_two_periods_with_no_customers_in_common_say_so():
    """When nobody bought in both periods there is nothing to compare, and the page has to say that
    rather than print an empty table."""
    rows = [{"date": "2025-01-06", "order_id": "o1", "customer": "A", "product": "Chair",
             "quantity": 1, "price": 100.0, "revenue": 100.0, "cost": 60.0, "profit": 40.0,
             "status": "completed"},
            {"date": "2025-02-03", "order_id": "o2", "customer": "B", "product": "Desk",
             "quantity": 1, "price": 90.0, "revenue": 90.0, "cost": 50.0, "profit": 40.0,
             "status": "completed"}]
    frame = schema.standardize(pd.DataFrame(rows), schema.detect_mapping(pd.DataFrame(rows)))
    answers = {"cmp_a1": pd.Timestamp("2025-01-01").date(), "cmp_a2": pd.Timestamp("2025-01-31").date(),
               "cmp_b1": pd.Timestamp("2025-02-01").date(), "cmp_b2": pd.Timestamp("2025-02-28").date()}
    st, _after, _before = run_page(frame=frame, answers=answers)
    assert i18n.tr("en", "cmp_no_shared") in _text(st)


def test_with_no_data_loaded_the_page_draws_nothing():
    st, _after, _before = run_page(has_data=False)
    assert _metrics(st) == []
    assert [k for k, _, _ in st.calls].count("dataframe") == 0


def test_the_compare_page_does_not_change_the_numbers_it_shows():
    _, after, before = run_page()
    pd.testing.assert_frame_equal(after, before)
