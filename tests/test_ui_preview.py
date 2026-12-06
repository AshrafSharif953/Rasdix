"""The preview page runs outside app.py, with a stand-in for Streamlit."""
import pandas as pd

from rasdix import cleaning, i18n, schema, shop
from rasdix.ui import preview as ui_preview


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


def test_the_preview_page_runs_outside_app_py():
    frame = _frame()
    raw = frame.copy()
    st = FakeSt()
    c = ui_preview.PreviewCtx(
        st=st, t=lambda key, **kw: i18n.tr("ar", key, **kw),
        S=lambda k, d=None: {"frame_orig": raw, "raw": raw}.get(k, d),
        page_title=lambda *a, **k: None, need_data=lambda *a, **k: True, frame=lambda: frame,
        kpi_card=lambda *a, **k: None, currency_notice=lambda: None, trust_panel=lambda *a, **k: None,
        cleaning=cleaning, schema=schema, shop=shop, page_icons={"preview_title": "eye"},
    )
    ui_preview.preview(c)
    kinds = [k for k, _ in st.calls]
    assert "dataframe" in kinds and "subheader" in kinds
