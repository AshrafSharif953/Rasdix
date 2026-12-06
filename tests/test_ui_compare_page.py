"""The compare page runs outside app.py, with a stand-in for Streamlit."""
import pandas as pd

from rasdix import compare, i18n, schema
from rasdix.ui import compare_page as ui_compare


class FakeSt:
    """A stand-in that records every call on one shared list, including calls made on a column."""

    def __init__(self, log=None):
        self.calls = log if log is not None else []

    def __getattr__(self, name):
        def call(*a, **k):
            self.calls.append((name, a[0] if a else "", a[1] if len(a) > 1 else None))
            return FakeSt()
        return call

    def __enter__(self):
        return self

    def __exit__(self, *x):
        return False

    def columns(self, n, **k):
        return [FakeSt(self.calls) for _ in range(n if isinstance(n, int) else len(n))]

    def date_input(self, label, value=None, **k):
        self.calls.append(("date_input", label, value))
        return value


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


def run_page(lang="en", frame=None):
    frame = _frame() if frame is None else frame
    before = frame.copy(deep=True)
    st = FakeSt()
    c = ui_compare.CompareCtx(
        st=st, t=lambda key, **kw: i18n.tr(lang, key, **kw),
        page_title=lambda *a, **k: None, need_data=lambda *a, **k: True, frame=lambda: frame,
        compare=compare, M=lambda v: f"{v:.2f}", P=lambda v: f"{v:.4f}", iso=str,
        page_icons={"nav_compare": "chart"},
    )
    ui_compare.compare_page(c)
    return st, frame, before


def _metrics(st):
    return [(str(label), str(value)) for kind, label, value in st.calls if kind == "metric"]


def test_the_compare_page_runs_outside_app_py():
    st, _after, _before = run_page()
    kinds = [k for k, _, _ in st.calls]
    assert kinds.count("metric") >= 6      # two revenue figures, one shared-customer figure, the bridge
    assert kinds.count("dataframe") >= 1   # the customer and product tables
    assert "date_input" in kinds


def test_the_compare_page_speaks_the_chosen_language():
    for lang in ("ar", "en"):
        st, _, _ = run_page(lang)
        shown = " ".join(str(v) for k, v, _ in st.calls if k in ("caption", "subheader", "info", "error", "markdown"))
        assert i18n.tr(lang, "cmp_lead") in shown, lang
        assert i18n.tr(lang, "cmp_bridge_title") in shown, lang
        for key in ("cmp_lead", "cmp_bridge_title", "cmp_cust_title", "cmp_note"):
            assert key not in shown, (lang, key)


def test_the_bridge_adds_up_to_the_change_it_explains():
    """Same customers, lost customers and new customers must add up to the change in revenue."""
    st, _after, _before = run_page()
    rows = _metrics(st)
    labels = [label for label, _ in rows]
    t = lambda key: i18n.tr("en", key)
    a = float(dict(rows)[f"{t('cmp_col_a')} · {t('cmp_revenue')}"])
    b = float(dict(rows)[f"{t('cmp_col_b')} · {t('cmp_revenue')}"])
    bridge = (float(dict(rows)[t("cmp_same_cust")]) + float(dict(rows)[t("cmp_lost")])
              + float(dict(rows)[t("cmp_new")]))
    assert round(bridge, 2) == round(b - a, 2), (labels, bridge, b - a)


def test_the_compare_page_does_not_change_the_numbers_it_shows():
    _, after, before = run_page()
    pd.testing.assert_frame_equal(after, before)
