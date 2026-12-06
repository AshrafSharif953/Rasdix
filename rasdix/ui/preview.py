"""The preview page, out of app.py.

It takes its own small context instead of reaching into the app, so the page can be run and tested on
its own. The body below is the same code that used to sit in app.py, with the names it needs bound at
the top.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import pandas as pd


@dataclass
class PreviewCtx:
    st: Any
    t: Callable[..., str]
    S: Callable[..., Any]
    page_title: Callable[..., None]
    need_data: Callable[..., bool]
    frame: Callable[[], Any]
    kpi_card: Callable[..., None]
    currency_notice: Callable[[], None]
    trust_panel: Callable[..., None]
    cleaning: Any
    schema: Any
    shop: Any
    page_icons: dict


def preview(c: PreviewCtx) -> None:
    st, t, S, page_title = c.st, c.t, c.S, c.page_title
    need_data, frame, kpi_card = c.need_data, c.frame, c.kpi_card
    currency_notice, _trust_panel = c.currency_notice, c.trust_panel
    cleaning, schema, shop = c.cleaning, c.schema, c.shop
    PAGE_ICONS = c.page_icons
    currency_notice()
    page_title(t("preview_title"), PAGE_ICONS.get("preview_title", "chart"))
    if not need_data("preview"):
        return
    df = S("frame_orig")
    raw = S("raw")
    score, parts = cleaning.health_score(frame())
    kind, conf = schema.detect_kind(raw.columns)
    if conf >= 0.5:
        st.info(t("kind_line", kind=t("kind_" + kind)) + (" " + t("kind_note") if kind != "sales" else ""))
    cols = st.columns(4)
    with cols[0]:
        kpi_card(t("rows"), f"{len(frame()):,}", ic="db")
    with cols[1]:
        kpi_card(t("columns"), f"{len(raw.columns)}", ic="sliders")
    with cols[2]:
        rng = (f"\u2066{frame()['date'].min():%Y-%m-%d} \u2192 {frame()['date'].max():%Y-%m-%d}\u2069"
               if "date" in frame() and frame()["date"].notna().any() else "-")
        kpi_card(t("date_range"), f'<span style="font-size:1.05rem">{rng}</span>', ic="calendar")
    with cols[3]:
        color = "bl-up" if score >= 85 else ("bl-flat" if score >= 65 else "bl-down")
        kpi_card(t("health"), f'<span class="{color}">{score}/100</span>', ic="pulse")
    with st.expander(t("health"), expanded=False):
        for k, v in parts.items():
            st.progress(min(max(v / 100, 0.0), 1.0), text=f"{t('health_' + k)}: {v:.0f}%")
    meta = []
    if S("encoding"):
        meta.append(t("det_encoding", enc=S("encoding")))
    if S("currency_detected"):
        meta.append(t("det_currency", cur=S("currency_detected")))
    if meta:
        st.caption(" · ".join(meta))
    _trust_panel(frame(), raw)
    st.subheader(t("what_we_can"))
    caps = schema.capabilities(frame())
    cc = st.columns(5)
    for i, (k, ok) in enumerate(caps.items()):
        cc[i % 5].markdown(f"{'✅' if ok else '⚪'} {t('cap_' + k)}")
    st.subheader(t("col_types"))
    mapping = S("mapping") or {}
    inv = {v: k for k, v in mapping.items() if v}
    info = pd.DataFrame({"column": raw.columns, "mapped_to": [t(f"f_{inv[c]}") if c in inv else "-" for c in raw.columns],
                         "missing": [int(raw[c].isna().sum()) for c in raw.columns], "unique": [int(raw[c].nunique()) for c in raw.columns],
                         "example": [str(raw[c].dropna().iloc[0]) if raw[c].notna().any() else "" for c in raw.columns]})
    st.dataframe(info, width="stretch", hide_index=True)
    st.subheader(t("preview_title"))
    st.dataframe(raw.head(200), width="stretch", hide_index=True)
    q = shop.quality_report(frame())
    st.subheader(t("dq_title"))
    if q["total"] == 0:
        st.success(t("dq_clean"))
    else:
        st.caption(t("dq_sub"))
        for key in ("dupes", "neg", "missing", "outliers"):
            if q[key]:
                st.warning(t("dq_" + key if key != "dupes" else "dq_dupes", n=q[key]))
        st.caption(t("dq_fix"))
