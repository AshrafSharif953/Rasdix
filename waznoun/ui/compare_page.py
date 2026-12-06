"""The compare page, out of app.py.

Two periods on a fixed population: the same customers, the same products, the same weekdays. It takes
its own small context instead of reaching into the app, so the page can be run and tested on its own.
The body below is the same code that used to sit in app.py, with the names it needs bound at the top.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import pandas as pd

from waznoun import i18n


@dataclass
class CompareCtx:
    st: Any
    t: Callable[..., str]
    page_title: Callable[..., None]
    need_data: Callable[..., bool]
    frame: Callable[[], Any]
    compare: Any
    M: Callable[..., str]
    P: Callable[..., str]
    iso: Callable[[Any], str]
    page_icons: dict


def compare_page(c: CompareCtx) -> None:
    """Two periods on a fixed population: the same customers, the same products, the same weekdays."""
    st, t, page_title = c.st, c.t, c.page_title
    need_data, frame, compare = c.need_data, c.frame, c.compare
    M, P, _iso = c.M, c.P, c.iso
    PAGE_ICONS = c.page_icons
    page_title(t("nav_compare"), PAGE_ICONS.get("nav_compare", "chart"))
    if not need_data():
        return
    df = frame()
    if "date" not in df or df["date"].notna().sum() == 0:
        st.info(t("cmp_no_shared"))
        return
    st.caption(t("cmp_lead"))
    dmin, dmax = df["date"].min().date(), df["date"].max().date()
    span = max((dmax - dmin).days + 1, 2)
    half = max(span // 2, 1)
    b_end = dmax
    b_start = b_end - pd.Timedelta(days=half - 1)
    a_end = b_start - pd.Timedelta(days=1)
    a_start = max(a_end - pd.Timedelta(days=half - 1), dmin)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**{t('cmp_period_a')}**")
        x1, x2 = st.columns(2)
        pa1 = x1.date_input(t("cmp_from"), value=a_start, min_value=dmin, max_value=dmax, key="cmp_a1")
        pa2 = x2.date_input(t("cmp_to"), value=a_end, min_value=dmin, max_value=dmax, key="cmp_a2")
    with c2:
        st.markdown(f"**{t('cmp_period_b')}**")
        y1, y2 = st.columns(2)
        pb1 = y1.date_input(t("cmp_from"), value=b_start, min_value=dmin, max_value=dmax, key="cmp_b1")
        pb2 = y2.date_input(t("cmp_to"), value=b_end, min_value=dmin, max_value=dmax, key="cmp_b2")
    try:
        res = compare.compare_periods(df, pa1, pa2, pb1, pb2)
    except ValueError:
        st.error(t("cmp_no_shared"))
        return

    head = compare.headline(res)
    ov = res["overall"]
    k1, k2, k3 = st.columns(3)
    k1.metric(f"{t('cmp_col_a')} · {t('cmp_revenue')}", M(ov["revenue"]["a"]))
    k2.metric(f"{t('cmp_col_b')} · {t('cmp_revenue')}", M(ov["revenue"]["b"]), _iso(P(ov["revenue"]["pct"])) if not np.isnan(ov["revenue"]["pct"]) else None)
    k3.metric(t("cmp_same_cust"), M(res["customers"]["rev_b_shared"] - res["customers"]["rev_a_shared"]),
              _iso(P(head["same_pct"])) if not np.isnan(head["same_pct"]) else None)

    st.subheader(t("cmp_bridge_title"))
    b = res["bridge"]
    b1, b2, b3 = st.columns(3)
    b1.metric(t("cmp_same_cust"), M(b["same_customers"]))
    b2.metric(t("cmp_lost"), M(b["lost_customers"]))
    b3.metric(t("cmp_new"), M(b["new_customers"]))
    if head["verdict"] in ("same_cases", "mix"):
        st.caption(t("cmp_verdict_same") if head["verdict"] == "same_cases" else t("cmp_verdict_mix"))
    if not np.isnan(res["weekday_shift"]):
        st.caption(t("cmp_shift", pct=_iso(P(res["weekday_shift"]))))

    def _table(part: dict, title: str) -> None:
        st.subheader(title)
        shared = part["shared"]
        if shared is None or shared.empty:
            st.caption(t("cmp_no_shared"))
            return
        show = pd.concat([shared.head(5), shared.tail(5)]).drop_duplicates()
        rows = []
        for name, r in show.iterrows():
            rows.append({t("cmp_col_name"): _iso(str(name)), t("cmp_col_a"): M(r["a"]), t("cmp_col_b"): M(r["b"]),
                         t("cmp_col_delta"): M(r["delta"]),
                         t("cmp_col_pct"): _iso(P(r["pct"])) if not np.isnan(r["pct"]) else "—"})
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    _table(res["customers"], t("cmp_cust_title"))

    st.subheader(t("cmp_week_title"))
    st.caption(t("cmp_week_hint"))
    names = t("weekdays").split(",")
    days = res["weekdays"]
    rows = []
    for _, r in days.iterrows():
        if np.isnan(r["a"]) and np.isnan(r["b"]):
            continue
        rows.append({t("cmp_col_name"): names[i18n.WEEKDAY_ORDER.index(r["key"])] if hasattr(i18n, "WEEKDAY_ORDER") else names[("mon", "tue", "wed", "thu", "fri", "sat", "sun").index(r["key"])],
                     t("cmp_col_a"): M(r["a"]) if not np.isnan(r["a"]) else "—",
                     t("cmp_col_b"): M(r["b"]) if not np.isnan(r["b"]) else "—",
                     t("cmp_col_delta"): M(r["delta"]) if not np.isnan(r["delta"]) else "—",
                     t("cmp_col_pct"): _iso(P(r["pct"])) if not np.isnan(r["pct"]) else "—"})
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    _table(res["products"], t("cmp_prod_title"))
    st.caption(t("cmp_note"))
