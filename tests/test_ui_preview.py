"""The preview page runs outside app.py, with a stand-in for Streamlit."""
import pandas as pd

from waznoun import cleaning, i18n, schema, shop
from waznoun.ui import preview as ui_preview


class FakeSt:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def call(*a, **k):
            self.calls.append((name, a[0] if a else ""))
            return FakeSt()
        return call

    def __enter__(self):
        return self

    def __exit__(self, *x):
        return False

    def columns(self, n, **k):
        return [FakeSt() for _ in range(n if isinstance(n, int) else len(n))]

    def expander(self, *a, **k):
        class E:
            def __enter__(self_inner):
                return FakeSt()

            def __exit__(self_inner, *x):
                return False
        return E()


def _frame():
    rows = [dict(order_id=f"o{i}", date="2025-01-05", product="A", quantity=2, price=100, cost=60,
                 status="Completed", customer=f"c{i%3}", revenue=200, profit=80) for i in range(9)]
    df = pd.DataFrame(rows)
    return schema.standardize(df, schema.detect_mapping(df))


def run_page(lang="ar", record=None):
    frame = _frame()
    raw = frame.copy(deep=True)
    before = frame.copy(deep=True)
    st = FakeSt()
    c = ui_preview.PreviewCtx(
        st=st, t=lambda key, **kw: i18n.tr(lang, key, **kw),
        S=lambda k, d=None: {"frame_orig": raw, "raw": raw}.get(k, d),
        page_title=lambda *a, **k: None, need_data=lambda *a, **k: True, frame=lambda: frame,
        kpi_card=(lambda *a, **k: record.append(a)) if record is not None else (lambda *a, **k: None),
        currency_notice=lambda: None, trust_panel=lambda *a, **k: None,
        cleaning=cleaning, schema=schema, shop=shop, page_icons={"preview_title": "eye"},
    )
    ui_preview.preview(c)
    return st, frame, before


def test_the_preview_page_runs_outside_app_py():
    st, _after, _before = run_page()
    kinds = [k for k, _ in st.calls]
    assert "dataframe" in kinds and "subheader" in kinds


def test_the_preview_page_speaks_the_chosen_language():
    for lang in ("ar", "en"):
        st, _, _ = run_page(lang)
        seen = [str(v) for k, v in st.calls if k in ("subheader", "success", "warning", "caption", "info")]
        assert i18n.tr(lang, "col_types") in seen, lang
        assert i18n.tr(lang, "preview_title") in seen, lang


def test_the_preview_page_puts_the_right_numbers_in_the_boxes():
    """This page is where a reader checks the file they just loaded, so the values matter, not only
    that something was drawn."""
    record = []
    st, after, _ = run_page("en", record=record)
    values = {str(a[0]): str(a[1]) for a in record}
    assert values[i18n.tr("en", "rows")] == f"{len(after):,}"
    assert values[i18n.tr("en", "columns")] == str(len(after.columns))
    kinds = [k for k, _ in st.calls]
    assert kinds.count("dataframe") == 2
    shown = " ".join(str(v) for k, v in st.calls
                     if k in ("subheader", "caption", "info", "success", "warning"))
    for key in ("col_types", "preview_title", "dq_title", "what_we_can"):
        assert key not in shown


def test_the_preview_page_does_not_change_the_numbers_it_shows():
    """A page that reads the frame must leave it exactly as it found it."""
    _, after, before = run_page()
    pd.testing.assert_frame_equal(after, before)
