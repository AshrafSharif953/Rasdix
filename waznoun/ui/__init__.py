"""Pages that no longer belong inside app.py.

app.py was one 2,774-line file and every page read the app's globals. This is the second step of
splitting it: the privacy page and the reports page live here and take a small context object instead.
Each function binds the names it needs at the top, so the page body reads exactly as it did before, and
a page can be tested or moved again without dragging the whole app along.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .. import __version__, feedback, opens


@dataclass
class Ctx:
    """What a page needs from the app: Streamlit, the app's helpers, and the modules it calls."""

    st: Any
    t: Callable[..., str]
    lang: Callable[[], str]
    S: Callable[..., Any]
    page_title: Callable[..., None]
    require: Callable[[str], bool]
    need_data: Callable[..., bool]
    filter_bar: Callable[..., Any]
    frame: Callable[[], Any]
    excluded_note: Callable[..., str]
    reports: Any
    brief: Any
    log: Callable[..., None]
    webmode: Any
    page_icons: dict


def privacy(c: Ctx) -> None:
    st, t, lang, page_title = c.st, c.t, c.lang, c.page_title
    webmode, PAGE_ICONS = c.webmode, c.page_icons
    page_title(t("prv_title"), PAGE_ICONS.get("prv_title", "chart"))
    if webmode.is_web():
        st.warning(t("web_privacy_line"), icon="⚠️")
    st.write(t("prv_lead"))
    online = webmode.is_web()
    for key in ("prv_off_web" if online else "prv_off", "prv_store_web" if online else "prv_store",
                "prv_out_web" if online else "prv_out", "prv_count", "prv_lic"):
        st.markdown(f'<div class="bl-card" style="margin-bottom:8px">{t(key)}</div>', unsafe_allow_html=True)
    base = "https://github.com/AshrafSharif953/Waznoun/blob/main/docs/legal/"
    ar = lang() == "ar"
    sfx = "ar" if ar else "en"
    lbl_t, lbl_p = ("شروط الاستخدام", "سياسة الخصوصية الكاملة") if ar else ("Terms of use", "Full privacy policy")
    st.markdown(f'<div class="bl-card" style="margin-bottom:8px"><a href="{base}terms.{sfx}.md" target="_blank" rel="noopener">{lbl_t}</a>'
                f' &nbsp;·&nbsp; <a href="{base}privacy.{sfx}.md" target="_blank" rel="noopener">{lbl_p}</a></div>',
                unsafe_allow_html=True)


def _report_made(log: Callable[..., None], kind: str) -> None:
    """A report was built. That is the event that counts as use, and it may unlock the rating question."""
    try:
        feedback.report_made()
    except Exception:
        pass                      # a counter must never be the reason a report fails
    try:
        opens.record_report(__version__)
    except Exception:
        pass


def _rating_box(st: Any, t: Callable[..., str], log: Callable[..., None]) -> None:
    """The one rating question: after the first report, answered here, sent nowhere."""
    if not feedback.should_ask():
        return
    st.divider()
    st.subheader(t("rate_title"))
    st.caption(t("rate_sub"))
    left, right = st.columns([2, 3])
    stars = left.radio(t("rate_q"), [5, 4, 3, 2, 1], format_func=lambda n: "★" * n, index=None,
                       horizontal=True, key="rate_stars")
    note = right.text_input(t("rate_note"), key="rate_note")
    b1, b2 = st.columns(2)
    if b1.button(t("rate_send"), type="primary", width="stretch"):
        if not stars:
            st.caption(t("rate_pick"))
        else:
            feedback.save_rating(int(stars), note)
            log("rate_saved", f"{stars}/5")
            st.success(t("rate_thanks"))
            st.caption(t("rate_local"))
    if b2.button(t("rate_later"), width="stretch"):
        feedback.dismiss()
        st.rerun()


def reports_page(c: Ctx) -> None:
    st, t, lang, S = c.st, c.t, c.lang, c.S
    page_title, require, need_data = c.page_title, c.require, c.need_data
    filter_bar, frame, excluded_note = c.filter_bar, c.frame, c.excluded_note
    reports, brief, log = c.reports, c.brief, c.log
    PAGE_ICONS = c.page_icons
    page_title(t("reports_title"), PAGE_ICONS.get("reports_title", "chart"))
    if not require("report"):
        return
    st.caption(t("report_intro"))
    if not need_data():
        return
    c1, c2, c3 = st.columns(3)
    rl = c1.radio(t("report_lang"), ["ar", "en"], format_func=lambda x: "العربية" if x == "ar" else "English", index=0 if lang() == "ar" else 1, horizontal=True)
    biz = c2.text_input(t("report_name"), value="")
    mask = c3.checkbox(t("report_pii"), value=True)
    df, f, _ = filter_bar(frame(), "rf", compare=False)
    if df.empty:
        return
    period = f"{f.start:%Y-%m-%d} - {f.end:%Y-%m-%d}" if f.start is not None else ""
    cur = S("currency", "")
    b1, b2, b3 = st.columns(3)
    if b1.button(t("gen_pdf"), type="primary", width="stretch"):
        with st.spinner(t("creating")):
            st.session_state["rep_pdf"] = reports.build_pdf(df, rl, cur, biz, mask, period, excluded=excluded_note(df, rl))
            log("export_pdf", f"{len(df):,} · {rl}")
            _report_made(log, "pdf")
    if b2.button(t("gen_xlsx"), width="stretch"):
        with st.spinner(t("creating")):
            st.session_state["rep_xlsx"] = reports.build_excel(df, rl, cur, mask, excluded=excluded_note(df, rl))
            log("export_xlsx", f"{len(df):,} · {rl}")
            _report_made(log, "xlsx")
    if b3.button(t("gen_csv"), width="stretch"):
        st.session_state["rep_csv"] = reports.build_csv(df, mask)
        log("export_csv", f"{len(df):,}")
        _report_made(log, "csv")
    if st.button(t("gen_brief"), width="stretch"):
        with st.spinner(t("creating")):
            st.session_state["rep_brief"] = brief.build_brief(df, rl, cur, biz, excluded=excluded_note(df, rl))
            _report_made(log, "brief")
    if S("rep_brief"):
        st.download_button(t("dl_brief"), S("rep_brief"), "waznoun_brief.pdf", "application/pdf", width="stretch")
    if st.button(t("dec_pdf"), width="stretch"):
        with st.spinner(t("creating")):
            st.session_state["rep_dec"] = brief.build_decisions(df, rl, cur, S("raw"), excluded=excluded_note(df, rl))
            _report_made(log, "decisions")
    if S("rep_dec"):
        st.download_button(t("dec_pdf"), S("rep_dec"), "waznoun_decisions.pdf", "application/pdf", width="stretch")
    d1, d2, d3 = st.columns(3)
    if S("rep_pdf"):
        d1.download_button(t("dl_pdf"), S("rep_pdf"), "waznoun_report.pdf", "application/pdf", width="stretch")
    if S("rep_xlsx"):
        d2.download_button(t("dl_xlsx"), S("rep_xlsx"), "waznoun_report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    if S("rep_csv"):
        d3.download_button(t("dl_csv"), S("rep_csv"), "waznoun_data.csv", "text/csv", width="stretch")
    if S("rep_pdf") or S("rep_xlsx") or S("rep_csv"):
        st.success(t("report_ready"))
    st.caption(t("rep_note"))
    _rating_box(st, t, log)
