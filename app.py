"""Waznoun - See Your Business Clearly.

Run with:  streamlit run app.py

The online trial and the Windows build run this same file. Where they differ (saving, the trial
banner, accounts) it is decided by waznoun/webmode.py, never by a separate copy of the app.
"""
from __future__ import annotations

import html
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from waznoun import icons, ui as ui_pages, uilabels
from waznoun.ui import preview as ui_preview
from waznoun.ui import compare_page as ui_compare
from waznoun import __version__
from waznoun import anomaly as anom
from waznoun import imports
from waznoun import dbconnect
from waznoun import reconcile
from waznoun import assistant as asst
from waznoun import charts, cleaning, compare, customers as cust, forecast as fc, i18n, brief, insights, llm, loader, metrics as mt, shop
from waznoun import accounts, audit, backup, bridge, debt, decisions, fx, health, names, outliers, paths, peak, sources, store, trust, webmode
from waznoun import status
from waznoun import opens
from waznoun import feedback
from waznoun import profiles, targets, discounts, channels, breakeven, clv
from waznoun import retention, affinity
from waznoun import forecast_ledger as ledger
from waznoun import autodash
from waznoun import dashboards as dash
from waznoun import products as prod
from waznoun import templates as tpl
from waznoun import reports, schema, theme
from waznoun.filters import Filters, apply_filters, previous_period

ROOT = Path(__file__).parent
DEMOS = {"demo_store": "sample_store.csv", "demo_messy": "sample_messy.csv", "demo_arabic": "sample_store_ar.xlsx",
         "demo_expenses": "sample_expenses.csv"}
PAGES = ["home", "data", "upload", "preview", "cleaning", "overview", "sales", "products", "customers", "insights", "compare", "dashboards", "assistant", "shop", "reports", "sources", "settings", "privacy"]
NEEDS_DATA = set(PAGES) - {"home", "upload", "settings"}

st.set_page_config(page_title="Waznoun — تحليل مبيعات وتقارير Excel", page_icon="static/icon.png", layout="wide", initial_sidebar_state="auto")


# ------------------------------------------------------------------ state and helpers
def S(key, default=None):
    return st.session_state.get(key, default)


def init_state():
    for k, v in {"lang": os.environ.get("WAZNOUN_LANG", "ar") if os.environ.get("WAZNOUN_LANG", "ar") in i18n.STRINGS else "ar", "dark": False, "currency": "EGP", "page": "home", "chat": [], "llm_on": False, "raw": None, "mapping": None,
                 "frame_orig": None, "clean_frame": None, "clean_log": [], "file_names": []}.items():
        st.session_state.setdefault(k, v)


def lang() -> str:
    return S("lang", os.environ.get("WAZNOUN_LANG", "ar"))


def t(key: str, **kw) -> str:
    return i18n.tr(lang(), key, **kw)


def data_folder_banner() -> None:
    """A read-only or locked profile: say it once, instead of failing at the first save."""
    if "_data_ok" not in st.session_state:
        st.session_state["_data_ok"] = paths.writable()
    if not st.session_state["_data_ok"]:
        st.error(t("data_folder_error", path=str(paths.data_dir())))


def tw(key: str, **kw) -> str:
    """On the online copy some lines have to say the file goes to a server, not stay on the device."""
    if webmode.is_web():
        alt = key + "_web"
        if alt in i18n.STRINGS.get(lang(), {}) or alt in i18n.EN:
            return i18n.tr(lang(), alt, **kw)
    return i18n.tr(lang(), key, **kw)


def M(v) -> str:
    return uilabels.money(v, S("currency", ""), lang())


def P(v) -> str:
    return uilabels.pct(v, lang())


def rtl() -> bool:
    return lang() == "ar"


def _iso(x):
    return uilabels.iso(x)


def go(page: str):
    """Queue a page change. It is applied at the top of the next run, before the nav widget exists."""
    st.session_state["_nav_to"] = page


def frame() -> pd.DataFrame | None:
    df = frame_all()
    if S("fx_on"):
        conv = fx.convert(df, S("fx_base", ""), S("fx_rates") or {})
        if conv is not None:
            return conv
    return one_currency(df)


def frame_all() -> pd.DataFrame | None:
    cf = S("clean_frame")
    return cf if cf is not None else S("frame_orig")


def one_currency(df: pd.DataFrame | None) -> pd.DataFrame | None:
    """Rows in a second currency are never added to the first one: the page analyses one currency at a time."""
    if df is None or "currency" not in df:
        return df
    cur = S("currency", "")
    codes = df["currency"].fillna("").astype(str)
    if not cur or not codes.ne("").any():
        return df
    # rows with no currency are never silently counted: they stay out until the user says what they are
    assume = S("blank_currency_as", "")
    keep = codes.eq(cur) | (codes.eq("") & bool(assume) & (assume == cur))
    return df[keep] if keep.any() else df


def excluded_note(df: pd.DataFrame | None = None, rl: str | None = None) -> str:
    """The lines the report and the workbook must carry: rows the currency choice leaves out, and rows
    whose amount was turned round because the status says returned.

    A report that silently drops rows reads as the whole truth, and a number that changed without a word
    is worse. Two bases, on purpose: the return count describes the rows the figures come from, so a
    filtered report cannot claim rows it left out, while the currency line describes the file that was
    loaded, because the rows it names are exactly the ones the report does not contain. The wording
    follows the report's own language, not the language of the page it was asked from.
    """
    fa = frame_all()
    said = rl or lang()
    note = uilabels.return_note(df if df is not None else fa, said, schema.RETURN_FIX_COL)
    if note:
        srcs = S("file_names") or []
        if len(srcs) == 1:
            note += " " + i18n.tr(said, "rep_return_src", src=str(srcs[0]))
    if fa is None or "currency" not in fa or S("fx_on"):
        return note
    cur = S("currency", "")
    if not cur:
        return note
    codes = fa["currency"].fillna("").astype(str)
    keep = codes.eq(cur) | (codes.eq("") & (S("blank_currency_as", "") == cur))
    out = fa[~keep]
    if out.empty:
        return note
    counts = out["currency"].fillna("").astype(str).replace("", "?").value_counts()
    detail = " · ".join(f"{c} {int(n):,}" for c, n in counts.items())
    line = t("rep_excluded", n=f"{len(out):,}", detail="\u2066" + detail + "\u2069")
    return (line + " " + note).strip() if note else line


def currency_notice():
    """Say which currencies the file holds and let the user pick the one the numbers are in."""
    curmap = S("currencies") or {}
    _fa = frame_all()
    if _fa is not None and "currency" in _fa and curmap and not S("_blank_cur_shown"):
        _blank = int(_fa["currency"].fillna("").astype(str).eq("").sum())
        if _blank:
            st.session_state["_blank_cur_shown"] = True
            st.warning(t("blank_cur_warn", n=f"{_blank:,}"))
            st.selectbox(t("blank_cur_pick"), [""] + sorted(curmap), key="blank_currency_as",
                         format_func=lambda c: t("blank_cur_leave") if not c else c, on_change=_save_fx)
    if len(curmap) < 2 or S("_cur_notice_shown"):
        return
    st.session_state["_cur_notice_shown"] = True
    codes = sorted(curmap, key=lambda k: -curmap[k])
    detail = " · ".join(f"{c} {curmap[c]:,}" for c in codes)
    st.warning(t("multi_currency_warn", n=len(codes), detail="\u2066" + detail + "\u2069"))
    st.radio(t("currency_pick"), codes, index=codes.index(S("currency")) if S("currency") in codes else 0,
             horizontal=True, key="currency_pick_radio", on_change=_pick_currency,
             format_func=lambda c: f"{c} ({curmap[c]:,})")
    others = sum(v for k, v in curmap.items() if k != S("currency"))
    if others and not S("fx_on"):          # nothing is left out once everything is converted
        st.caption(t("currency_excluded", n=others))
    fx_panel(curmap)


def fx_panel(curmap: dict):
    """Let the user turn the whole file into one currency with rates they type. No rate is ever guessed."""
    base = S("currency", "")
    with st.expander(t("fx_title"), expanded=bool(S("fx_on"))):
        st.caption(t("fx_help", base=base))
        default = "\n".join(f"{c} " for c in curmap if c != base)
        text = st.text_area(t("fx_rates"), value=S("fx_rates_text", default), height=110, key="fx_rates_text",
                            on_change=_save_fx)
        rates, bad = fx.parse_rates(text)
        st.session_state["fx_rates"] = rates
        st.session_state["fx_base"] = base
        if bad:
            st.warning(t("fx_bad", lines=" · ".join("\u2066" + b + "\u2069" for b in bad[:3])))
        missing = fx.missing_rates(frame_all(), base, rates)
        if missing:
            st.caption(t("fx_missing", codes="\u2066" + ", ".join(missing) + "\u2069"))
            st.session_state["fx_on"] = False
        else:
            st.session_state["fx_on"] = True
            detail = " · ".join(f"{c} {rates[c]:g}" for c in sorted(rates))
            st.caption(t("fx_note", base=base, rates="\u2066" + detail + "\u2069"))


def _pick_currency():
    v = st.session_state.get("currency_pick_radio")
    if v:
        st.session_state["currency"] = v
    _save_fx()


def _save_fx() -> None:
    """Save the currency settings the moment they change, not only after the next cleaning step.

    Without this, a user who types a rate after uploading loses it on the next visit, and the rows in the
    other currency quietly drop out of the numbers again.
    """
    text = st.session_state.get("fx_rates_text")
    if text is not None:
        rates, _bad = fx.parse_rates(text)
        st.session_state["fx_rates"] = rates
        st.session_state["fx_base"] = st.session_state.get("currency", "")
    save_now()


def current_user() -> str:
    return S("user", "")


def current_role() -> str | None:
    name = current_user()
    if not name:
        return None
    for rec in accounts.users():
        if rec["name"] == name:
            return rec["role"]
    return None


def allowed(action: str) -> bool:
    """No accounts configured yet means a fresh clone: everything works like it always did."""
    if not accounts.has_users():
        return True
    return accounts.can(current_role(), action)


def require(action: str) -> bool:
    if allowed(action):
        return True
    st.warning(t("no_perm"))
    return False


def project_user() -> str:
    """Whose saved work this is: the signed-in name, or one shared project on a fresh clone."""
    return current_user() or "default"


def log(action: str, detail: str = "") -> None:
    """Write one line in the local change log. Never gets in the way of the page, never writes on the trial."""
    if webmode.is_web():
        return
    audit.record(action, project_user(), detail)


def bar(pct: float, label: str = "") -> None:
    """A progress bar that fills from the right in Arabic. st.progress only ever fills from the left."""
    p = max(0.0, min(float(pct or 0), 100.0))
    side = "right" if rtl() else "left"
    if label:
        st.markdown(f'<div style="font-size:.82rem;font-weight:700;color:{theme.BRAND};text-align:{side}">{label}</div>',
                    unsafe_allow_html=True)
    st.markdown(
        f'<div style="position:relative;height:10px;border-radius:999px;background:{theme.BRAND_SOFT};overflow:hidden;margin:6px 0">'
        f'<div style="position:absolute;{side}:0;top:0;bottom:0;width:{p:.1f}%;background:{theme.BRAND};border-radius:999px"></div>'
        f'</div>', unsafe_allow_html=True)


def _act_label(action) -> str:
    key = "act_" + str(action or "")
    return t(key) if key in i18n.STRINGS.get(lang(), {}) else str(action or "")


def save_now() -> None:
    """Keep the work on this machine so a reload does not lose it. Never blocks the page.

    The online trial has no machine to save to: the session is the whole life of the work there.
    """
    if S("frame_orig") is None or webmode.is_web():
        return
    try:
        store.save_project(project_user(), raw=S("raw"), mapping=S("mapping"), names=S("file_names") or [],
                           clean=S("clean_frame"), clean_log=S("clean_log") or [],
                           currency=S("currency"), date_order=S("date_order"), extras=_fx_extras())
        st.session_state["_saved_at"] = store.info(project_user()).get("saved_at")
        st.session_state.pop("_save_error", None)
    except ValueError as e:
        st.session_state["_save_error"] = str(e)
    except Exception as e:                      # a full disk must not take the page down
        st.session_state["_save_error"] = str(e)


def _fx_extras() -> dict:
    """The currency settings a restored project must come back with, or its numbers change."""
    return {k: S(k) for k in ("currencies", "fx_on", "fx_base", "fx_rates", "fx_rates_text", "blank_currency_as")
            if S(k) is not None}


def _open_saved(data: dict) -> None:
    """Put a saved project back in the session, settings included."""
    st.session_state["date_order"] = data.get("date_order")
    set_dataset(data["raw"], data.get("names") or [], data.get("mapping") or None, save=False)
    if data.get("clean") is not None:
        st.session_state["clean_frame"] = data["clean"]
        st.session_state["clean_log"] = data.get("clean_log") or []
    if data.get("currency"):
        st.session_state["currency"] = data["currency"]
    for k, v in (data.get("extras") or {}).items():
        if k in ("currencies", "fx_on", "fx_base", "fx_rates", "fx_rates_text", "blank_currency_as") and v is not None:
            st.session_state[k] = v
    st.session_state["_restored"] = True
    save_now()          # only now, with the saved settings back in the session: an early save loses them


def restore_offer() -> None:
    """A returning user should not have to find the same file again."""
    if S("frame_orig") is not None or S("_restore_skipped") or webmode.is_web():
        return
    meta = store.info(project_user())
    if not meta or meta.get("corrupt"):
        # nothing saved for this account: show nothing rather than someone else's work. A saved
        # project is that account's data, and offering it to whoever signs in next is not separation.
        return
    c1, c2, c3 = st.columns([4, 1, 1], vertical_alignment="center")
    with c1:
        st.markdown(f"**{t('restore_title')}**")
        st.caption(t("restore_sub", rows=f"{meta.get('rows', 0):,}", when=meta.get("saved_at", "-"),
                     names=", ".join(meta.get("names") or []) or "-"))
    if c2.button(t("restore_go"), type="primary", width="stretch"):
        data = store.load_project(project_user())
        if data:
            _open_saved(data)
            st.rerun()
    if c3.button(t("restore_skip"), width="stretch"):
        st.session_state["_restore_skipped"] = True
        st.rerun()


def _sign_out():
    log("sign_out")
    for k in ("user", "raw", "mapping", "frame_orig", "clean_frame", "chat", "currencies", "fx_on"):
        st.session_state[k] = None
    st.session_state["page"] = "home"


def auth_gate():
    """Sign in, or create the first account. Only shown once an accounts file exists."""
    st.markdown(theme.css(dark(), rtl(), i18n.tr(lang(), "menu_label"), t("up_drop"), t("up_browse"), t("up_limit")), unsafe_allow_html=True)
    codes = list(i18n.LANG_NAMES)
    _, corner = st.columns([4, 1])
    with corner:
        pick = st.selectbox("lang", codes, format_func=lambda x: i18n.LANG_NAMES[x], label_visibility="collapsed",
                            index=codes.index(lang()) if lang() in codes else 0, key="gate_lang")
    if pick != lang():
        st.session_state["lang"] = pick
        st.rerun()
    st.markdown("#### \U0001f50d Waznoun | \u0631\u0635\u062f\u0643\u0633")
    page_title(t("auth_title"), PAGE_ICONS.get("auth_title", "chart"))
    st.caption(t("auth_sub"))
    if not accounts.has_users():
        st.info(t("auth_first"))
        with st.form("first_admin"):
            name = st.text_input(t("auth_user"))
            pw = st.text_input(t("auth_pass"), type="password")
            role = st.selectbox(t("users_role"), ["admin"], format_func=lambda r: t("role_" + r))
            if st.form_submit_button(t("auth_create"), type="primary"):
                try:
                    accounts.create_user(name, pw, role)
                    st.session_state["user"] = name.strip()
                    log("user_add", f"{name.strip()} · {role}")
                    log("sign_in")
                    st.rerun()
                except ValueError as e:
                    st.error(t("auth_err_" + str(e)))
        return
    with st.form("signin"):
        name = st.text_input(t("auth_user"))
        pw = st.text_input(t("auth_pass"), type="password")
        if st.form_submit_button(t("auth_go"), type="primary"):
            status, u = accounts.login(name, pw)
            if u:
                st.session_state["user"] = u.name
                log("sign_in")
                st.rerun()
            if status == "locked":
                st.error(t("auth_locked", mins=max(1, round(accounts.locked_for(name) / 60))))
            else:
                st.error(t("auth_bad"))


def users_panel():
    """Admin only: who can sign in, and what they may do. Also where the very first account is made."""
    if not accounts.has_users():
        st.subheader(t("users_title"))
        st.caption(t("auth_first"))
        with st.form("first_admin"):
            name = st.text_input(t("auth_user"), key="first_name")
            pw = st.text_input(t("auth_pass"), type="password", key="first_pass")
            if st.form_submit_button(t("auth_create"), type="primary"):
                try:
                    accounts.create_user(name, pw, "admin")
                    log("user_add", f"{name.strip()} · admin")
                    st.success(t("users_created"))
                    st.rerun()
                except ValueError as e:
                    st.error(t("auth_err_" + str(e)))
        return
    st.subheader(t("users_title"))
    st.caption(t("users_note"))
    for rec in accounts.users():
        c1, c2, c3 = st.columns([3, 2, 1], vertical_alignment="center")
        c1.write(f"**{rec['name']}**")
        if rec["name"] == current_user():
            c2.write(t("role_" + rec["role"]))
            c3.caption(t("users_you"))
            continue
        new_role = c2.selectbox(t("users_role"), accounts.ROLES, index=accounts.ROLES.index(rec["role"]),
                                key=f"role_{rec['name']}", label_visibility="collapsed",
                                format_func=lambda r: t("role_" + r))
        if new_role != rec["role"]:
            accounts.set_role(rec["name"], new_role)
            log("role_change", f"{rec['name']}: {rec['role']} -> {new_role}")
            st.rerun()
        if c3.button(t("users_delete"), key=f"del_{rec['name']}"):
            try:
                accounts.delete_user(rec["name"])
                log("user_delete", rec["name"])
                st.rerun()
            except ValueError as e:
                st.error(t("auth_err_" + str(e)))
    with st.expander(t("users_add")):
        with st.form("add_user"):
            n = st.text_input(t("auth_user"), key="new_user_name")
            p = st.text_input(t("auth_pass"), type="password", key="new_user_pass")
            r = st.selectbox(t("users_role"), accounts.ROLES, index=1, key="new_user_role", format_func=lambda x: t("role_" + x))
            if st.form_submit_button(t("users_create"), type="primary"):
                try:
                    accounts.create_user(n, p, r)
                    log("user_add", f"{n.strip()} · {r}")
                    st.success(t("users_created"))
                except ValueError as e:
                    st.error(t("auth_err_" + str(e)))


MOBILE_NAV_CSS = """
<style>
@media (max-width: 640px) {
  .st-key-navside { display: none !important; }
  .st-key-mnav { display: block !important; }
}
@media (min-width: 641px) {
  .st-key-mnav { display: none !important; }
}
</style>
"""


def _pick_mobile():
    v = st.session_state.get("nav_mobile")
    if v:
        st.session_state["nav_radio"] = v


def mobile_nav() -> None:
    """A phone gets the page picker at the top; the desktop keeps its fixed sidebar."""
    st.markdown(MOBILE_NAV_CSS, unsafe_allow_html=True)
    with st.container(key="mnav"):
        cur = S("nav_radio")
        st.selectbox(t("menu_label"), PAGES, index=PAGES.index(cur) if cur in PAGES else 0,
                     format_func=lambda p: i18n.tr(lang(), NAV_KEYS[p]), key="nav_mobile",
                     on_change=_pick_mobile, label_visibility="collapsed")


def need_data(key: str = "need") -> bool:
    """No data yet: say so once per place, with its own button id so three tabs never collide."""
    if frame() is None:
        st.info(t("needs_data"))
        st.button(t("go_to_upload"), on_click=go, args=("upload",), type="primary", key=f"need_{key}")
        return False
    return True


@st.cache_data(show_spinner=False, max_entries=6)
def cached_load(name: str, data: bytes, sheet: str | None):
    return loader.load_bytes(name, data, sheet)


def set_dataset(raw: pd.DataFrame, names: list[str], mapping: dict | None = None, save: bool = True):
    mapping = mapping or schema.detect_mapping(raw)
    dayfirst = {"dmy": True, "mdy": False}.get(st.session_state.get("date_order"))
    st.session_state.update(raw=raw, mapping=mapping, file_names=names, clean_frame=None, clean_log=[], chat=[])
    problems = schema.validate(mapping)
    st.session_state["frame_orig"] = schema.standardize(raw, mapping, dayfirst) if not problems else None
    st.session_state["problems"] = problems
    cur = schema.detect_currency(raw)          # the file decides the money unit, not the interface language
    st.session_state["currency_detected"] = cur
    if cur:
        st.session_state["currency"] = cur
    curmap = schema.frame_currencies(st.session_state.get("frame_orig"))
    st.session_state["currencies"] = curmap
    st.session_state["fx_on"] = False          # a new file starts unconverted
    if len(curmap) > 1:                        # several currencies: start on the one most rows use
        st.session_state["currency"] = max(curmap, key=curmap.get)
    st.session_state["_restore_skipped"] = True   # the user has their own file now
    if save:                                     # a restore passes save=False and saves after its settings are back
        save_now()
    log("upload", f"{', '.join(names) or '-'} · {len(raw):,}")


PAGE_ICONS = {
    "auth_title": "lock", "prv_title": "eye", "upload_title": "upload", "preview_title": "eye",
    "clean_title": "clean", "overview_title": "chart", "sales_title": "chart", "products_title": "box",
    "customers_title": "users", "nav_insights": "chart", "dash_title": "chart", "assistant_title": "ask",
    "reports_title": "report", "src_title": "db", "settings_title": "sliders", "users_title": "users",
    "nav_compare": "chart",
}


def page_title(text: str, ic: str = "chart") -> None:
    """Page heading with its icon, so every screen opens the same way."""
    st.markdown(f'<h1 class="bl-h1">{icons.icon(ic, "bl-ic-svg")}<span class="bl-h1-text">{text}</span></h1>',
                unsafe_allow_html=True)


HOME_ICONS = {1: "upload", 2: "clean", 3: "chart", 4: "ask", 5: "report"}

KPI_ICONS = {"revenue": "money", "profit": "trend", "orders": "box", "aov": "money",
             "margin": "percent", "customers": "users", "cancel": "alert", "growth": "trend",
             "money": "money", "records": "db", "avg": "chart", "change": "trend"}


def _bdi_dir() -> str:
    return "rtl" if rtl() else "ltr"


def kpi_card(label: str, value: str, delta: float | None = None, sub: str = "", ic: str = ""):
    sub = "" if sub is None else str(sub)
    d = ""
    if delta is not None and not (isinstance(delta, float) and np.isnan(delta)):
        cls = "bl-up" if delta > 0 else ("bl-down" if delta < 0 else "bl-flat")
        d = f'<div class="dlt {cls}"><bdi dir="{_bdi_dir()}">{i18n.fmt_delta(delta)}</bdi> <span class="bl-muted" style="font-weight:500">{html.escape(sub)}</span></div>'
    elif sub:   # a line under the number with no change to compare it to
        d = f'<div class="dlt bl-flat"><span class="bl-muted" style="font-weight:500">{html.escape(sub)}</span></div>'
    lab = f'{icons.icon(ic, "bl-ic-k")}{label}' if ic else label
    st.markdown(f'<div class="bl-kpi"><div class="lbl">{lab}</div><div class="val"><bdi dir="{_bdi_dir()}">{value}</bdi></div>{d}</div>', unsafe_allow_html=True)


def tbl(df: pd.DataFrame, money: tuple = (), pct: tuple = (), height: int | None = None):
    """Show a table with translated headers and tidy numbers."""
    if df is None or df.empty:
        st.caption(t("none_found"))
        return
    d = df.copy()
    if "city" in d.columns:
        d["city"] = d["city"].map(lambda v: i18n.city_label(v, lang()))
    for c in d.columns:
        if c in money:
            d[c] = d[c].map(M)
        elif c in pct or c in ("margin_pct", "change_pct"):
            d[c] = d[c].map(lambda v: P(v))
        elif pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].round(1)
        elif pd.api.types.is_datetime64_any_dtype(d[c]):
            d[c] = d[c].dt.strftime("%Y-%m-%d")
    d = d.rename(columns={c: (t(f"c_{c}") if f"c_{c}" in i18n.EN else c) for c in d.columns})
    if rtl():  # Arabic tables read right to left: first column on the right
        d = d[list(reversed(list(d.columns)))]
    kw = {"height": height} if height else {}
    st.dataframe(d, width="stretch", hide_index=True, row_height=44, **kw)


def trend_fig(ts: pd.DataFrame, value: str, title: str, key: str, **kw):
    """Trend line with month ticks a reader recognises ("يناير 2025"), whatever the series length."""
    labels, ticks = None, None
    if "period" in ts and len(ts):
        periods = list(ts["period"])
        if len(periods) <= 12:
            ticks, labels = periods, [i18n.month_label(d, lang(), True) for d in periods]
        else:
            n = 10
            idx = sorted({int(round(i * (len(periods) - 1) / (n - 1))) for i in range(n)})
            ticks = [periods[i] for i in idx]
            labels = [i18n.month_label(d, lang(), True) for d in ticks]
    return chart(charts.trend(ts, value, title, dark(), rtl(), labels=labels, tickvals=ticks, **kw), key)


COL_ALIAS = uilabels.COL_ALIAS


def col_label(col: str) -> str:
    return uilabels.col_label(col, lang())


PLOT_CFG = {"displayModeBar": False, "displaylogo": False}   # no floating toolbar over the page


def chart(fig, key: str, select: bool = False):
    """Draw a chart. With select=True a click on a bar returns that point (or None)."""
    if fig is None:
        return None
    if not select:
        st.plotly_chart(fig, width="stretch", key=key, config=PLOT_CFG)
        return None
    ev = st.plotly_chart(fig, width="stretch", key=key, config=PLOT_CFG, on_select="rerun", selection_mode="points")
    try:
        pts = ev.selection.points
    except Exception:
        pts = []
    return pts[0] if pts else None


def product_panel(df, names, clicked=None):
    """Details for one product: picked by clicking a bar or from the list."""
    live = df[~df["cancelled"]] if "cancelled" in df else df
    st.subheader(t("drill_title"))
    names = list(names)
    start = clicked if clicked in names else names[0]
    if st.session_state.get("drill_pick_sel") in names:
        start = st.session_state["drill_pick_sel"]
    name = st.selectbox(t("drill_pick"), names, index=names.index(start), key="drill_pick_sel")
    p = live[live["product"] == name]
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card(t("c_revenue"), M(p["revenue"].sum()), ic="money")
    if "profit" in p and p["profit"].notna().any():
        c2_val = float(p["profit"].sum())
    else:
        c2_val = float("nan")
    with c2:
        kpi_card(t("c_profit"), M(c2_val), ic="trend")
    with c3:
        kpi_card(t("c_orders"), f"{p['order_id'].nunique() if 'order_id' in p else len(p):,}", ic="box")
    with c4:
        kpi_card(t("c_quantity"), f"{p['quantity'].sum():,.0f}" if "quantity" in p else "-", ic="box")
    ts = p.set_index("date")["revenue"].resample("MS").sum()
    if len(ts) > 1:
        tdf = pd.DataFrame({"period": ts.index, "revenue": ts.values})
        chart(charts.trend(tdf, "revenue", "", dark(), rtl(),
                           labels=[i18n.month_label(x, lang()) for x in tdf["period"]]), f"prod_trend_{name}")
    cols = [c for c in ("date", "order_id", "customer", "city", "quantity", "revenue", "profit") if c in p.columns]
    rows = p[cols].copy()
    st.caption(t("drill_note", n=f"{len(rows):,}"))
    heads = {"date": t("c_date"), "order_id": t("c_order_no"), "customer": t("c_customer"), "city": t("c_city"),
             "quantity": t("c_quantity"), "revenue": t("c_revenue"), "profit": t("c_profit")}
    view = rows.copy()
    if "city" in view.columns:
        view["city"] = view["city"].map(lambda v: i18n.city_label(v, lang()))
    if "date" in view:
        view["date"] = pd.to_datetime(view["date"]).dt.strftime("%d/%m/%Y")
    for mc in ("revenue", "profit"):
        if mc in view:
            view[mc] = view[mc].map(lambda v: f"{v:,.2f}" if pd.notna(v) else "")
    view = view.rename(columns=heads)
    if rtl():
        view = view[view.columns[::-1]]
    st.dataframe(view.head(200), hide_index=True, width="stretch")
    st.download_button(t("drill_dl"), data=rows.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"waznoun_product_{name}.csv".replace(" ", "_"), mime="text/csv",
                       key=f"dl_prod_{name}")


def dark() -> bool:
    return bool(S("dark"))


# ------------------------------------------------------------------ filters
def filter_bar(df: pd.DataFrame, key: str = "flt", compare: bool = True):
    """Returns (filtered, filters, previous-period frame or None)."""
    with st.expander(t("filters"), expanded=False):
        c1, c2 = st.columns([2, 1])
        f = Filters()
        if "date" in df and df["date"].notna().any():
            lo, hi = df["date"].min().date(), df["date"].max().date()
            with c1:
                preset = st.radio(t("preset"), ["all", "7", "30", "90"], horizontal=True, key=f"{key}_preset",
                                  format_func=lambda x: t("pr_all") if x == "all" else t("pr_" + x))
                rng = st.date_input(t("period"), value=(lo, hi), min_value=lo, max_value=hi, key=f"{key}_date")
            if preset != "all":
                f.start, f.end = pd.Timestamp(hi) - pd.Timedelta(days=int(preset) - 1), pd.Timestamp(hi)
            elif isinstance(rng, (tuple, list)) and len(rng) == 2:
                f.start, f.end = pd.Timestamp(rng[0]), pd.Timestamp(rng[1])
            else:
                f.start, f.end = pd.Timestamp(lo), pd.Timestamp(hi)
        with c2:
            f.include_cancelled = st.toggle(t("show_cancelled"), value=True, key=f"{key}_canc")
            cmp_on = st.toggle(t("compare_prev"), value=True, key=f"{key}_cmp") if compare else False
        cols = st.columns(4)
        for i, (col, label, attr) in enumerate((("product", "all_products", "products"), ("city", "all_cities", "cities"),
                                                ("payment", "all_payments", "payments"), ("category", "all_categories", "categories"))):
            if col in df and df[col].notna().any():
                opts = sorted(df[col].dropna().astype(str).unique().tolist())
                with cols[i]:
                    setattr(f, attr, st.multiselect(t(label), opts, key=f"{key}_{col}",
                                                     placeholder=t("choose_options")))
        with st.expander(t("any_col_filters"), expanded=False):
            st.caption(t("any_col_hint"))
            skip = {"date", "cancelled", "product", "city", "payment", "category", "month"}
            made = 0
            for col in df.columns:
                if col in skip or df[col].isna().all():
                    continue
                vals = df[col].dropna()
                if pd.api.types.is_datetime64_any_dtype(df[col]):
                    continue
                if pd.api.types.is_numeric_dtype(df[col]):
                    lo, hi = float(pd.to_numeric(vals, errors="coerce").min()), float(pd.to_numeric(vals, errors="coerce").max())
                    if not np.isfinite(lo) or not np.isfinite(hi) or lo == hi:
                        continue
                    picked = st.slider(f"{col_label(col)}  {_iso(f'{lo:,.2f} - {hi:,.2f}')}", lo, hi, (lo, hi),
                                       key=f"{key}_ac_{col}")
                    made += 1
                    if picked[0] > lo or picked[1] < hi:
                        f.extra[col] = ("range", (picked[0], picked[1]))
                elif vals.astype(str).nunique() <= 40:
                    opts = sorted(vals.astype(str).unique().tolist())
                    picked = st.multiselect(col_label(col), opts, key=f"{key}_ac_{col}",
                                            placeholder=t("choose_options"))
                    made += 1
                    if picked:
                        f.extra[col] = ("in", picked)
                else:
                    txt = st.text_input(f"{col_label(col)} - {t('col_contains')}", key=f"{key}_ac_{col}")
                    made += 1
                    if txt.strip():
                        f.extra[col] = ("contains", txt)
            if not made:
                st.caption(t("any_col_none"))
    out = apply_filters(df, f)
    on = []
    if f.products:
        on.append("، ".join(f.products[:3]))
    if f.cities:
        on.append("، ".join(f.cities[:3]))
    if f.payments:
        on.append("، ".join(f.payments[:3]))
    if f.categories:
        on.append("، ".join(f.categories[:3]))
    for col, (how, val) in f.extra.items():
        on.append(col_label(col) if how != "range" else f"{col_label(col)} {_iso('%g - %g' % val)}")
    if not f.include_cancelled:
        on.append(t("flt_off"))
    _line = t("flt_showing", n=f"{len(out):,}", m=f"{len(df):,}")
    if on:
        _line += " · " + t("flt_active", what="، ".join(on))
    st.caption("\u25b8 " + _line)
    prev = None
    if compare and cmp_on:
        pr = previous_period(df, f)
        if pr:
            base = apply_filters(df, Filters(start=pr[0], end=pr[1], products=f.products, cities=f.cities, payments=f.payments,
                                             categories=f.categories, include_cancelled=f.include_cancelled, extra=f.extra))
            prev = base if len(base) else None
    if out.empty:
        st.warning(t("no_data_filters"))
    return out, f, prev


# ------------------------------------------------------------------ pages
def guide_box() -> None:
    """The user guide, inside the app. Arabic and English exist; other languages show the English one."""
    path = ROOT / "docs" / ("USER_GUIDE.ar.md" if lang() == "ar" else "USER_GUIDE.en.md")
    if path.exists():
        with st.expander(t("guide_title")):
            st.markdown(path.read_text(encoding="utf-8").split("\n", 2)[2] if path.read_text(encoding="utf-8").startswith("#") else path.read_text(encoding="utf-8"))


def five_lines(df):
    """The whole month in five sentences: what earned, what it cost, the best and worst mover, and the one thing to do."""
    if df is None or len(df) == 0:
        return
    k = mt.kpis(df)
    b = bridge.bridge(df)
    rows = []
    if b:
        pct = mt.growth(float(b["cur_rev"]), float(b["prev_rev"]))
        rows.append(t("fl_rev", rev=_iso(M(b["cur_rev"])), month=_iso(i18n.month_label(b["cur"], lang())), pct=_iso(P(pct))))
    elif not np.isnan(k["revenue"]):
        rows.append(t("fl_rev", rev=_iso(M(k["revenue"])), month="-", pct="-"))
    if b and "profit" in df:
        cur_p = pd.Timestamp(b["cur"]).to_period("M")
        m = df[df["date"].dt.to_period("M") == cur_p]
        if "cancelled" in m:
            m = m[~m["cancelled"]]
        mrev, mprof = float(m["revenue"].sum()), float(m["profit"].sum())
        if mrev:
            rows.append(t("fl_profit", profit=_iso(M(mprof)), margin=_iso(P(mprof / mrev * 100))))
    elif not np.isnan(k.get("profit", float("nan"))):
        rows.append(t("fl_profit", profit=_iso(M(k["profit"])), margin=_iso(P(k["margin"]))))
    if b and b.get("top_up"):
        name, v = b["top_up"][0]
        rows.append(t("fl_gain", name="\u2068" + str(name) + "\u2069", v=_iso(M(abs(v)))))
    if b and b.get("top_down"):
        name, v = b["top_down"][0]
        rows.append(t("fl_loss", name="\u2068" + str(name) + "\u2069", v=_iso(M(abs(v)))))
    top = decisions.rank(df, S("raw"), 1)
    if top:
        rows.append(t("fl_do", action=i18n.render_decision(lang(), top[0], S("currency", ""))))
    if not rows:
        return
    body = "".join(f'<div style="margin:4px 0"><span style="color:{theme.BRAND};font-weight:800">{i}.</span> {r}</div>'
                   for i, r in enumerate(rows, 1))
    st.markdown(f'<div class="bl-card" style="border-inline-start:6px solid {theme.BRAND}">'
                f'<div class="lbl" style="font-weight:800;margin-bottom:6px">{t("fl_title")}</div>{body}</div>',
                unsafe_allow_html=True)


def _ui_ctx() -> ui_pages.Ctx:
    """The things a moved page needs from here, passed in instead of reached for."""
    return ui_pages.Ctx(st=st, t=t, lang=lang, S=S, page_title=page_title, require=require,
                        need_data=need_data, filter_bar=filter_bar, frame=frame,
                        excluded_note=excluded_note, reports=reports, brief=brief, log=log,
                        webmode=webmode, page_icons=PAGE_ICONS)


def page_privacy():
    ui_pages.privacy(_ui_ctx())


def page_home():
    if not webmode.is_web():
        for _r in imports.unseen():
            st.info(t("wk_new", source=_r.get("label") or _r.get("path"), rows=f"{_r.get('last_import_rows') or 0:,}"))
    st.markdown(f'<div class="bl-hero"><h1>Waznoun</h1><p style="font-size:1.25rem;font-weight:700;margin-bottom:6px">{t("tagline")}</p>'
                f'<p>{tw("hero_sub")}</p></div>', unsafe_allow_html=True)
    st.caption(t("home_seo"))     # the words people actually search for, in plain text on the page
    if frame() is not None:
        hero_line(frame())
        five_lines(frame())
        c1, c2, _ = st.columns([1, 1, 2])
        c1.button(t("home_continue"), on_click=go, args=("overview",), type="primary", width="stretch")
        c2.button(t("go_upload"), on_click=go, args=("upload",), width="stretch")
        st.caption(t("home_loaded", names=_iso(", ".join(S("file_names", []))), rows=_iso(f"{len(frame_all()):,}")))
        _top = decisions.rank(frame(), S("raw"), 3)
        if _top:
            st.subheader(t("home_top3"))
            for r in _top:
                st.markdown(f'<div class="bl-rec"><span class="bl-pill bl-{r["level"]}">{t("h_" + r["level"]) if ("h_" + r["level"]) in i18n.EN else r["level"].upper()}</span> &nbsp; {i18n.render_decision(lang(), r, S("currency", ""))}</div>',
                            unsafe_allow_html=True)
            st.caption(t("dec_note"))
        guide_box()
        st.markdown(
            f'<div class="bl-muted bl-lockline">{icons.icon("lock", "bl-ic-inline")}<span>{tw("home_privacy")}</span></div>',
            unsafe_allow_html=True)
        return
    c1, c2, _ = st.columns([1, 1, 2])
    c1.button(t("go_upload"), on_click=go, args=("upload",), type="primary", width="stretch")
    if c2.button(t("try_sample"), width="stretch"):
        _load_demo("demo_store")
        go("overview")
        st.rerun()
    cols = st.columns(5)
    for i, n in enumerate(range(1, 6)):
        with cols[i]:
            st.markdown(f'<div class="bl-card">{icons.icon(HOME_ICONS[n])}<b>{t(f"home_cap{n}_t")}</b>'
                        f'<div class="bl-muted" style="margin-top:6px;font-size:.88rem">{t(f"home_cap{n}_d")}</div></div>',
                        unsafe_allow_html=True)
    guide_box()
    st.markdown(
        f'<div class="bl-muted bl-lockline">{icons.icon("lock", "bl-ic-inline")}<span>{tw("home_privacy")}</span></div>',
        unsafe_allow_html=True)


def _load_demo(key: str):
    path = ROOT / "data" / DEMOS[key]
    lf = cached_load(path.name, path.read_bytes(), None)
    set_dataset(lf.df, [path.name])


def page_upload():
    page_title(t("upload_title"), PAGE_ICONS.get("upload_title", "chart"))
    if not require("upload"):
        return
    st.caption(t("upload_help", mb=loader.MAX_BYTES // (1024 * 1024)))
    files = st.file_uploader(t("upload_drop"), type=["xlsx", "xlsm", "csv", "tsv", "txt", "json", "xml", "parquet"],
                             accept_multiple_files=True, key="uploader")
    if files:
        loaded, errors = [], []
        for f in files:
            data = f.getvalue()
            sheet = None
            if f.name.lower().endswith((".xlsx", ".xlsm")):
                try:
                    sheets = loader.excel_sheets(data)
                    if len(sheets) > 1:
                        sheet = st.selectbox(f"{t('sheet_pick')} - {f.name}", sheets, key=f"sheet_{f.name}")
                except loader.LoadError as e:
                    errors.append(t(f"err_{e.key}", **e.kw))
                    continue
            try:
                lf = cached_load(f.name, data, sheet)
                st.session_state["encoding"] = lf.encoding or ""
                loaded.append(lf)
            except loader.LoadError as e:
                errors.append(f"{f.name}: " + t(f"err_{e.key}", **e.kw))
        for e in errors:
            st.error(e)
        if loaded:
            st.markdown(f"**{t('files_in_project')}**")
            for lf in loaded:
                st.caption("• " + t("file_loaded", name=lf.name, rows=f"{len(lf.df):,}", cols=len(lf.df.columns)))
            if len(loaded) > 1:
                st.caption(t("merge_note"))
            import hashlib
            sig = tuple((lf.name, lf.sheet, len(lf.df), hashlib.sha1(lf.df.to_csv(index=False).encode()).hexdigest()[:12]) for lf in loaded)
            if S("upload_sig") != sig:
                raw = pd.concat([lf.df.assign(**{"_source_file": lf.name}) if len(loaded) > 1 else lf.df for lf in loaded], ignore_index=True, sort=False)
                set_dataset(raw, [lf.name for lf in loaded])
                st.session_state["upload_sig"] = sig
    st.markdown("---")
    st.markdown(f"**{t('try_sample')}**")
    cols = st.columns(len(DEMOS))
    for i, key in enumerate(DEMOS):
        if cols[i].button(t(key), key=f"demo_{key}", width="stretch"):
            _load_demo(key)
            st.session_state.pop("upload_sig", None)
            st.success(t("demo_loaded"))
    raw = S("raw")
    if raw is not None:
        st.markdown("---")
        st.subheader(t("mapping_title"))
        st.caption(t("mapping_help"))
        mapping = dict(S("mapping") or {})
        _saved = profiles.names()
        _pick = t("pf_none")
        if _saved:
            _pc1, _pc2 = st.columns([2, 1])
            _pick = _pc1.selectbox(t("pf_pick"), [t("pf_none")] + _saved, key="pf_pick")
            if _pick != t("pf_none"):
                if st.session_state.get("pf_applied") != _pick:
                    _prof = profiles.get(_pick) or {}
                    _want = profiles.apply(_prof, raw.columns) or {}
                    for _k2 in schema.CANONICAL:                 # every box follows the profile, none keeps a stale pick
                        st.session_state[f"map_{_k2}"] = _want.get(_k2)   # set before the boxes exist this run
                    if _prof.get("dayfirst") is not None:
                        st.session_state["date_order"] = "dmy" if _prof["dayfirst"] else "mdy"
                    if _prof.get("currency"):
                        st.session_state["currency"] = _prof["currency"]   # the money unit travels with the mapping
                    st.session_state["pf_applied"] = _pick
                    st.rerun()                                  # once, on selection: a later manual edit is not undone
                if _pc2.button(t("pf_delete"), key="pf_delete_btn"):
                    profiles.delete(_pick)
                    st.session_state.pop("pf_pick", None)
                    st.session_state.pop("pf_applied", None)
                    st.session_state["pf_msg"] = t("pf_deleted")
                    st.rerun()
            else:
                st.session_state.pop("pf_applied", None)
        _pf_msg = st.session_state.pop("pf_msg", None)
        if _pf_msg:
            st.success(_pf_msg)
        if _pick == t("pf_none"):
            _auto, _share = profiles.match(raw.columns)
            if _auto and _share >= 0.9:
                st.caption(t("pf_match", name=_auto))
        opts = [None] + list(raw.columns)
        cols = st.columns(4)
        new = {}
        for i, key in enumerate(schema.CANONICAL):
            cur = mapping.get(key)
            idx = opts.index(cur) if cur in opts else 0
            with cols[i % 4]:
                new[key] = st.selectbox(t(f"f_{key}"), opts, index=idx, format_func=lambda v: t("not_mapped") if v is None else str(v), key=f"map_{key}")
        order = schema.date_order(raw, new)
        if order["state"] in ("ambiguous", "mixed"):
            st.warning(t("date_order_warn", sample=order["sample"]))
            st.session_state.setdefault("date_order", order.get("best", "dmy"))
            st.radio(t("date_order"), ["dmy", "mdy"], horizontal=True, key="date_order",
                     format_func=lambda v: t("date_order_" + v))
        if S("date_order_applied") != S("date_order"):
            st.session_state["date_order_applied"] = S("date_order")
            set_dataset(raw, S("file_names", []), new)
        if new != mapping:
            set_dataset(raw, S("file_names", []), new)
            st.rerun()
        _sc1, _sc2 = st.columns([2, 1])
        _pname = _sc1.text_input(t("pf_name"), key="pf_name_input")
        if _sc2.button(t("pf_save"), key="pf_save_btn"):
            try:
                profiles.save(_pname, new, dayfirst=(S("date_order") == "dmy"), currency=S("currency", ""))
                st.success(t("pf_saved", name=_pname.strip()))
            except ValueError:
                st.error(t("pf_need_name"))
        for p in S("problems", []):
            st.error(t(f"err_{p}"))
        currency_notice()
        if frame() is not None:
            st.success(f"{', '.join(S('file_names', []))}: {len(frame_all()):,} {t('rows')}")
            st.button(t("start"), on_click=go, args=("overview",), type="primary")


def _preview_ctx() -> ui_preview.PreviewCtx:
    """What the preview page needs from here."""
    return ui_preview.PreviewCtx(st=st, t=t, S=S, page_title=page_title, need_data=need_data, frame=frame,
                                 kpi_card=kpi_card, currency_notice=currency_notice, trust_panel=_trust_panel,
                                 cleaning=cleaning, schema=schema, shop=shop, page_icons=PAGE_ICONS)


def page_preview():
    ui_preview.preview(_preview_ctx())


def page_data():
    """Upload, check and clean in one place: three tabs instead of three sidebar entries."""
    tabs = st.tabs([t("nav_upload"), t("nav_preview"), t("nav_cleaning")])
    with tabs[0]:
        page_upload()
    with tabs[1]:
        page_preview()
    with tabs[2]:
        page_cleaning()


_STEP_KEYS = uilabels.STEP_KEYS


def _step_label(name: str) -> str:
    return uilabels.step_label(name, lang())


def _col_label(col: str) -> str:
    return uilabels.col_label_field(col, lang())


def _change_rows(log: list) -> list:
    return uilabels.change_rows(log, lang())


def page_cleaning():
    if not require("clean"):
        return
    page_title(t("clean_title"), PAGE_ICONS.get("clean_title", "chart"))
    st.caption(t("clean_intro"))
    if not need_data("cleaning"):
        return
    orig = S("frame_orig")
    h_before = cleaning.health_score(orig)[0]
    issues = cleaning.detect_issues(orig)
    if not issues:
        st.success(t("no_issues"))
    else:
        rows = []
        for i in issues:
            rows.append({t("issues_head"): t(f"issue_{i.key}"), t("issues_column"): t(f"f_{i.column}") if i.column else "-",
                         t("issues_count"): i.count, t("issues_status"): t("issue_fixable") if i.fixable else t("issue_review"),
                         t("issues_examples"): "; ".join(i.examples)})
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    # 1) the rules that need no decision, in one click, reported step by step
    st.subheader(t("auto_title"))
    st.caption(t("auto_intro"))
    if st.button(t("auto_run"), type="primary", key="auto_run"):
        auto_df, auto_rep, auto_log = cleaning.auto_clean(orig)
        st.session_state["auto_report"] = auto_rep
        st.session_state["auto_ran"] = True
        st.session_state["clean_frame"] = auto_df
        st.session_state["clean_log"] = auto_log
        save_now()
        audit.record("clean_auto", project_user(), f"{len(orig):,}->{len(auto_df):,}")
        st.success(t("auto_done", before=f"{len(orig):,}", after=f"{len(auto_df):,}"))
    auto_rep = S("auto_report") or []
    if auto_rep:
        st.dataframe(pd.DataFrame([{t("changed_step"): _step_label(r["key"]),
                                    t("changed_before"): f"{r['before']:,}",
                                    t("changed_after"): f"{r['after']:,}",
                                    t("auto_removed"): f"{r['removed']:,}"} for r in auto_rep]),
                     width="stretch", hide_index=True)
    elif S("auto_ran"):
        st.caption(t("auto_none"))

    # 1b) the same product written two ways is one product, and two names in two languages need a human
    nb = S("clean_frame") if S("clean_frame") is not None else orig
    if "product" in nb:
        st.subheader(t("names_title"))
        st.caption(t("names_intro"))
        sus = names.suspects(nb["product"].dropna())
        if sus:
            st.caption(t("names_found", n=f"{len(sus):,}"))
            st.dataframe(pd.DataFrame([{t("names_forms"): " · ".join(s["names"]), t("names_count"): len(s["names"])}
                                       for s in sus]), width="stretch", hide_index=True)
        try:                                  # a suggestion is a bonus: it must never take the page down
            sug = names.suggest(nb, "product")
        except Exception:
            sug = []
        if sug:
            st.caption(t("names_sug_intro"))
            labels = {f"{s['a']} → {s['b']} ({t('names_why_' + s['why'])})": s for s in sug}
            pick = st.multiselect(t("names_sug_pick"), list(labels), key="names_sug_pick")
            if pick and st.button(t("names_sug_apply"), key="names_sug_apply"):
                merged = nb
                total = 0
                for label in pick:
                    s_ = labels[label]
                    merged, n = names.apply_aliases(merged, "product", {names.norm(s_["a"]): s_["b"]})
                    total += n
                if total:
                    st.session_state["clean_frame"] = merged
                    st.session_state["clean_log"] = (S("clean_log") or []) + [f"names:product:{total}"]
                    save_now()
                    audit.record("clean_names", project_user(), f"{total}")
                    st.success(t("names_done", n=f"{total:,}"))
                    st.rerun()
        st.text_area(t("names_aliases"), key="names_alias_text", height=90, placeholder=t("names_ph"))
        if st.button(t("names_apply"), key="names_apply"):
            merged, n_auto = names.unify(nb, "product")
            merged, n_alias = names.apply_aliases(merged, "product", names.parse_aliases(S("names_alias_text")))
            total = n_auto + n_alias
            if total:
                st.session_state["clean_frame"] = merged
                st.session_state["clean_log"] = (S("clean_log") or []) + [f"names:product:{total}"]
                save_now()
                audit.record("clean_names", project_user(), f"{total}")
                st.success(t("names_done", n=f"{total:,}"))
            else:
                st.info(t("names_none"))

    # 2) outliers: show them, then let the user decide per column
    base = S("clean_frame") if S("clean_frame") is not None else orig
    outs = outliers.find_outliers(base)
    st.subheader(t("out_title"))
    st.caption(t("out_intro"))
    if not outs:
        st.caption(t("out_none"))
    else:
        st.dataframe(pd.DataFrame([{t("out_col"): _col_label(o.column), t("out_count"): f"{o.count:,}",
                                    t("out_range"): f"{o.low:,.2f} - {o.high:,.2f}",
                                    t("out_examples"): ", ".join(f"{v:,.2f}" for v in o.examples)} for o in outs]),
                     width="stretch", hide_index=True)
        picks = {}
        ocols = st.columns(min(len(outs), 3))
        for i, o in enumerate(outs):
            with ocols[i % len(ocols)]:
                picks[o.column] = st.selectbox(f"{t('out_action')}: {_col_label(o.column)}", list(outliers.ACTIONS),
                                               format_func=lambda v: t("out_" + v), key=f"outact_{o.column}")
        if st.button(t("out_apply"), key="out_apply"):
            out_df, out_log = outliers.apply_outliers(base, picks)
            touched = sum(int(l.rsplit(":", 1)[1]) for l in out_log if l.rsplit(":", 1)[1].isdigit())
            if out_log:
                st.session_state["clean_frame"] = out_df
                st.session_state["clean_log"] = (S("clean_log") or []) + out_log
                save_now()
                audit.record("clean_outliers", project_user(), "; ".join(out_log))
                st.success(t("out_done", n=f"{touched:,}"))
            else:
                st.info(t("out_none"))

    # 3) or pick the fixes by hand
    st.subheader(t("fix_title"))
    keys = {i.key for i in issues}
    a = {}
    c1, c2 = st.columns(2)
    with c1:
        a["trim_text"] = st.checkbox(t("fix_trim"), value=True)
        a["drop_duplicates"] = st.checkbox(t("fix_dups"), value="duplicate_rows" in keys)
        a["drop_missing_dates"] = st.checkbox(t("fix_dates"), value="bad_dates" in keys)
        a["drop_missing_revenue"] = st.checkbox(t("fix_norev"), value=False)
    with c2:
        name_cols = [i.column for i in issues if i.key == "inconsistent_names"]
        a["unify_names"] = name_cols if st.checkbox(t("fix_names"), value=bool(name_cols)) else []
        neg = st.radio(t("fix_neg"), ["none", "abs", "drop"], format_func=lambda v: t({"none": "fix_neg_none", "abs": "fix_neg_abs", "drop": "fix_neg_drop"}[v]),
                       index=0, horizontal=True)
        a["fix_negative"] = None if neg == "none" else neg
        fill = st.checkbox(t("fix_fill"), value=False)
        a["fill_missing_text"] = st.text_input("", value="Unknown", label_visibility="collapsed") if fill else ""
    manual_df, mlog = cleaning.apply_cleaning(orig, a)
    if mlog:
        with st.expander(t("log"), expanded=False):
            for line in mlog:
                st.write("• " + line.replace(":", " : "))
    b1, b2 = st.columns(2)
    if b1.button(t("apply_fix"), width="stretch"):
        st.session_state["clean_frame"] = manual_df
        st.session_state["clean_log"] = mlog
        save_now()
        audit.record("clean", project_user(), f"{len(mlog)} · {len(manual_df):,}")
        st.success(t("fix_applied"))
    if b2.button(t("undo_fix"), width="stretch"):
        st.session_state["clean_frame"] = None
        st.session_state["clean_log"] = []
        st.session_state["auto_report"] = None
        st.session_state["auto_ran"] = False
        save_now()
        audit.record("undo_clean", project_user())
        st.info(t("fix_reset"))

    # 4) what changed, and the cleaned file in both formats
    cur = S("clean_frame") if S("clean_frame") is not None else orig
    reconcile_panel(expanded=True)
    st.subheader(t("changed_title"))
    st.markdown(t("changed_rows", before=f"{len(orig):,}", after=f"{len(cur):,}"))
    st.caption(t("changed_health", before=h_before, after=cleaning.health_score(cur)[0]))
    change_rows = _change_rows(S("clean_log") or [])
    if change_rows:
        st.dataframe(pd.DataFrame(change_rows), width="stretch", hide_index=True)
    else:
        st.caption(t("changed_none"))
    pc1, pc2 = st.columns(2)
    with pc1:
        st.caption(t("before"))
        st.dataframe(orig.drop(columns=["month"], errors="ignore").head(100), width="stretch", hide_index=True, height=260)
    with pc2:
        st.caption(t("after"))
        st.dataframe(cur.drop(columns=["month"], errors="ignore").head(100), width="stretch", hide_index=True, height=260)
    e1, e2 = st.columns(2)
    e1.download_button(t("dl_clean_xlsx"), reports.build_data_excel(cur, change_rows, lang()), "waznoun_cleaned.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    e2.download_button(t("dl_clean_csv"), reports.build_csv(cur), "waznoun_cleaned.csv", "text/csv", width="stretch")


def _orders_series(df: pd.DataFrame, freq: str) -> pd.DataFrame:
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "date" not in live or live.empty:
        return pd.DataFrame(columns=["period", "orders"])
    if "order_id" in live and live["order_id"].notna().any():
        s = live.set_index("date")["order_id"].resample(freq).nunique()
    else:
        s = live.set_index("date")["revenue"].resample(freq).count()
    return s.rename("orders").reset_index().rename(columns={"date": "period"})


def note(notes: dict, key: str):
    if key in notes:
        k, p = notes[key]
        if lang() == "ar" and isinstance(p.get("name"), str):
            p = dict(p, name="\u2068" + p["name"] + "\u2069")
        st.caption("\u25c6 " + t(k, **p))


def quality_line(df):
    """Where the numbers come from: rows used, rows left out, the period, and whether the last month is partial."""
    if df is None or len(df) == 0:
        return
    col = "date" if "date" in df else ("ts" if "ts" in df else None)
    if col is None:
        return
    ts = df[col].dropna()
    if ts.empty:
        return
    rows = len(df)
    cancelled = int(df["cancelled"].sum()) if "cancelled" in df else 0
    start, end = pd.Timestamp(ts.min()), pd.Timestamp(ts.max())
    txt = t("q_line", rows=f"{rows:,}", cancelled=f"{cancelled:,}",
            start=_iso(i18n.month_label(start, lang())), end=_iso(i18n.month_label(end, lang())))
    last = end + pd.offsets.MonthEnd(0)
    if end.day < last.day - 2:
        txt += t("q_partial", d=_iso(end.strftime("%Y-%m-%d")))
    st.caption("\u25c6 " + txt)
    fixed = uilabels.return_note(df, lang(), schema.RETURN_FIX_COL)
    if fixed:
        st.caption("\u25c6 " + fixed)


def status_card(df, prev=None):
    """Five lines the reader can copy and send: what came in, what was left, how many orders, the best
    seller, and who bought. Ashraf asked for this as the ready-to-copy message."""
    lines = status.status_lines(df, lang(), S("currency", ""), prev=prev,
                                issues=shop.quality_report(df)["total"])
    if not lines:
        return
    st.subheader(t("st_title"))
    st.caption(t("st_hint"))
    # drawn as text, not as a code block: a code block is left-to-right, and these lines are Arabic first
    with st.container(border=True):
        for i, line in enumerate(lines, 1):
            st.markdown(f"**{i}.** {line}")


def health_card(df):
    h = health.health_score(df)
    if h["score"] is None:
        return
    col = {"good": theme.OK, "warn": theme.WARN, "risk": theme.BAD, "na": theme.MUTED}[h["level"]]
    chips = "".join(f'<span class="bl-pill bl-info" style="margin:2px 4px">{t(p["key"])}: {p["points"]:g}/{p["max"]}</span>' for p in h["parts"])
    pv = lambda v: (f"\u2066{v:.1f}%\u2069" if v == v else "-")
    weak = min(h["parts"], key=lambda p: p["points"] / p["max"]) if len(h["parts"]) > 1 else None
    extra = ""
    if weak:
        extra += f'<div style="margin:2px 0 4px;font-weight:600">{t("h_weak", name=t(weak["key"]), val=pv(weak["value"]))}</div>'
    if h.get("capped"):
        extra += f'<div class="bl-muted" style="margin:0 0 4px">{t("h_capped")}</div>'
    missing = [k for k in ("h_margin", "h_growth", "h_cancel", "h_losing", "h_repeat") if k not in {q["key"] for q in h["parts"]}]
    if missing:
        extra += f'<div class="bl-muted" style="margin:0 0 4px">{t("h_na_signals", names="، ".join(t(k) for k in missing))}</div>'
    st.markdown(f'''<div class="bl-kpi" style="border-inline-start:6px solid {col};margin-bottom:12px">
      <div class="lbl">{t("health_title")}</div>
      <div class="val" style="color:{col}">{h["score"]}<span style="font-size:.5em;opacity:.7"> / 100</span> &nbsp;<span style="font-size:.5em">{t("h_" + h["level"])}</span></div>
      <div class="bl-muted" style="margin:4px 0 8px">{t("health_sub")}</div>{extra}{chips}</div>''', unsafe_allow_html=True)
    with st.expander(t("why_title")):
        st.caption(t("why_head"))
        rows = [{t("why_val"): (f'{p["value"]:.0f}%' if p["value"] == p["value"] else "-"), t("why_pts"): f'{p["points"]:g}/{p["max"]}', t("why_tip"): t("tip_" + p["key"]), "": t(p["key"])} for p in h["parts"]]
        st.dataframe(pd.DataFrame(rows)[["", t("why_val"), t("why_pts"), t("why_tip")]], hide_index=True, width="stretch")


def _kind() -> tuple[str, float]:
    raw = S("raw")
    if raw is None:
        return "sales", 0.0
    return schema.detect_kind(raw.columns)


def _sales_only() -> bool:
    """False (with an explanation) when the file is clearly not sales data."""
    kind, conf = _kind()
    if kind == "sales" or conf < 0.5:
        return True
    st.info(t("tpl_sales_only", kind=t("kind_" + kind)))
    return False


def template_overview(kind: str, df: pd.DataFrame, raw: pd.DataFrame):
    """A page that fits the file: the figures and sections that matter for this kind of data."""
    s = tpl.summary(df, raw)
    st.caption(t("tpl_kind_line", kind=t("kind_" + kind)))
    vals = {"money": (t("tpl_money"), M(s["money"]) if s["money"] is not None else "-"),
            "records": (t("tpl_records"), f"{s['records']:,}"),
            "avg": (t("tpl_avg"), M(s["avg"]) if s["avg"] is not None else "-"),
            "change": (t("tpl_change"), P(s["change"]) if s["change"] is not None else t("growth_na"))}
    keys = [k for k in tpl.template(kind)["kpis"] if k in vals]
    cols = st.columns(len(keys))
    for col, k in zip(cols, keys):
        lbl, val = vals[k]
        with col:
            kpi_card(lbl, val, ic=KPI_ICONS.get(k, ""))
    if s["last"] is not None:
        st.caption(t("as_of_line", d=f"{s['last']:%d/%m/%Y}"))
    st.subheader(t("dec_title"))
    st.caption(t("dec_sub"))
    _dec = decisions.rank(df, raw, 5)
    if not _dec:
        st.caption(t("dec_empty"))
    for r in _dec:
        st.markdown(f'<div class="bl-rec"><span class="bl-pill bl-{r["level"]}">{t("h_" + r["level"]) if ("h_" + r["level"]) in i18n.EN else r["level"].upper()}</span> &nbsp; {i18n.render_decision(lang(), r, S("currency", ""))}</div>',
                    unsafe_allow_html=True)
    if _dec:
        st.caption(t("dec_note"))
    for sec in tpl.template(kind)["sections"]:
        if sec == "monthly":
            m = tpl.monthly(df)
            if not m.empty:
                trend_fig(m, "revenue", t("tpl_monthly"), "tpl_monthly")
        elif sec == "top" and s["group_field"] and not s["top"].empty:
            field = s["group_field"]
            head = t(f"f_{field}") if f"f_{field}" in i18n.EN else str(field)
            st.subheader(t("tpl_top", field=head))
            d = pd.DataFrame({t("tpl_group"): s["top"]["group"],
                              t("tpl_amount"): [M(v) for v in s["top"]["amount"]],
                              t("tpl_share"): [P(v * 100) for v in s["top"]["share"]]})
            tbl(d)
    st.caption(t("tpl_generic_note"))


def reconcile_panel(expanded: bool = True):
    """Totals before cleaning, after cleaning and in the analysis, with every removed row counted under a reason."""
    orig = S("frame_orig")
    if orig is None:
        return
    cleaned = S("clean_frame")
    analysed = frame()
    after = cleaned if cleaned is not None else orig
    left_out = 0
    if analysed is not None and not S("fx_on"):
        left_out = max(len(after) - len(analysed), 0)
    r = reconcile.build(orig, cleaned, analysed, S("clean_log") or [], currency_left_out=left_out)
    with st.expander(t("rec_title"), expanded=expanded):
        st.caption(t("rec_intro"))
        if not r["cleaned"]:
            st.caption(t("rec_not_cleaned"))

        def cell(v):
            return M(v) if v is not None else t("rec_nocost")
        b, a, n = r["before"], r["after"], r["analysed"]
        rows = [(t("rec_rows"), f"{b['rows']:,}", f"{a['rows']:,}", f"{n['rows']:,}")]
        for key in ("revenue", "cost", "net"):
            rows.append((t("rec_" + key), cell(b[key]), cell(a[key]), cell(n[key])))
        st.dataframe(pd.DataFrame(rows, columns=[t("rec_what"), t("rec_before"), t("rec_after"), t("rec_analysed")]),
                     width="stretch", hide_index=True)
        gone = [(t("rec_r_" + k), f"{c:,}") for k, c in r["removed"]]
        if left_out:
            gone.append((t("rec_r_currency"), f"{left_out:,}"))
        if gone:
            st.markdown("**" + t("rec_removed") + "**")
            st.dataframe(pd.DataFrame(gone, columns=[t("rec_reason"), t("rec_n")]), width="stretch", hide_index=True)
        else:
            st.caption(t("rec_nothing"))
        if r["changed"]:
            st.markdown("**" + t("rec_changed") + "**")
            st.dataframe(pd.DataFrame([(t("rec_c_" + k), f"{c:,}") for k, c in r["changed"]], columns=[t("rec_reason"), t("rec_n")]),
                         width="stretch", hide_index=True)
        if n["cancelled"]:
            st.caption(t("rec_cancelled", n=f"{n['cancelled']:,}"))
        removed_total = sum(c for _, c in r["removed"])
        if r["ok"]:
            st.success(t("rec_ok", a=f"{b['rows']:,}", b=f"{removed_total + left_out:,}", c=f"{n['rows']:,}"))
        else:
            st.error(t("rec_bad"))


def channel_card(df):
    """Where the money comes from, when the file carries a channel column."""
    ch = channels.channel_table(df)
    if ch.empty:
        return
    st.markdown("---")
    st.subheader(t("ch_title"))
    st.caption(t("ch_hint"))
    _cov = channels.coverage(df, "channel")
    if not np.isnan(_cov) and _cov < 99.5:
        st.caption(t("ch_partial", share=P(_cov)))
    _mcov = channels.margin_coverage(df, "channel")
    if not np.isnan(_mcov) and _mcov < 99.5:
        st.caption(t("ch_margin_basis", share=P(_mcov)))
    c1, c2 = st.columns([3, 2])
    with c1:
        tbl(ch, money=("revenue", "profit", "aov"), pct=("margin_pct", "share"))
    with c2:
        chart(charts.donut(ch, "name", "revenue", t("ch_title"), dark(), rtl()), "ch_donut")


def salesperson_card(df):
    """Who brings the money, when the file carries a salesperson column."""
    sp = channels.salesperson_table(df)
    if sp.empty:
        return
    st.markdown("---")
    st.subheader(t("sp_title"))
    st.caption(t("sp_hint"))
    _cov = channels.coverage(df, "salesperson")
    if not np.isnan(_cov) and _cov < 99.5:
        st.caption(t("sp_partial", share=P(_cov)))
    _mcov = channels.margin_coverage(df, "salesperson")
    if not np.isnan(_mcov) and _mcov < 99.5:
        st.caption(t("sp_margin_basis", share=P(_mcov)))
    tbl(sp, money=("revenue", "profit", "aov"), pct=("margin_pct", "share"))
    chart(charts.bars(sp, "name", "revenue", t("sp_title"), dark(), rtl(), top=10), "sp_bars")


def breakeven_card(df):
    """How much has to be sold to cover the fixed cost, at the margin this file actually earned."""
    st.markdown("---")
    st.subheader(t("be_title"))
    st.caption(t("be_hint"))
    cur = targets.fixed_cost()
    _lo, _hi = (df["date"].min(), df["date"].max()) if "date" in df and df["date"].notna().any() else (None, None)
    if _lo is not None:
        st.caption(t("be_window", period=f"{_lo:%d/%m/%Y} - {_hi:%d/%m/%Y}"))
    st.session_state["be_period_now"] = (_lo, _hi)

    def _save_fixed_cost():
        # saved from the widget's own change, so a stale session value can never overwrite a newer one
        targets.set_fixed_cost(float(st.session_state.get("be_fixed_in") or 0.0),
                               period=st.session_state.get("be_period_now"))

    val = st.number_input(t("be_fixed"), value=float(cur), min_value=0.0, step=1000.0, format="%.2f",
                          key="be_fixed_in", on_change=_save_fixed_cost)
    _stored = targets.fixed_cost_period()
    if _stored and _lo is not None and (abs((_stored[0] - _lo).days) > 1 or abs((_stored[1] - _hi).days) > 1):
        st.caption(t("be_period", period=f"{_stored[0]:%d/%m/%Y} - {_stored[1]:%d/%m/%Y}"))
    res = breakeven.analyse(df, val)
    if not res["has_cost"]:
        st.caption(t("be_no_cost"))
        return
    if not val:
        st.caption(t("be_none"))
        return
    if res["no_margin"]:
        st.caption(t("be_no_margin"))
        return
    if not np.isnan(res["coverage_pct"]) and res["coverage_pct"] < 99.5:
        st.caption(t("be_coverage", share=P(res["coverage_pct"])))
    cols = st.columns(3)
    with cols[0]:
        kpi_card(t("be_need"), M(res["break_even_revenue"]), None,
                 t("be_margin_sub", margin=P(res["margin_pct"])), "money")
    with cols[1]:
        kpi_card(t("be_actual"), M(res["actual_revenue"]), None, "", "money")
    with cols[2]:
        kpi_card(t("be_gap"), M(res["gap"]), None, t("be_covered") if res["covered"] else t("be_not_covered"), "money")


def clv_card(df):
    """What a customer is worth over the next year, from the file's own buying rhythm."""
    table = clv.clv_table(df)
    if table.empty:
        return
    s = clv.summary(table)
    st.markdown("---")
    st.subheader(t("clv_title"))
    st.caption(t("clv_hint"))
    if s["has_estimate"]:
        cols = st.columns(3)
        with cols[0]:
            kpi_card(t("clv_mean"), M(s["mean_clv"]), None, t("clv_basis", n=s["with_estimate"], total=s["customers"]), "money")
        with cols[1]:
            kpi_card(t("clv_median"), M(s["median_clv"]), None, t("clv_basis", n=s["with_estimate"], total=s["customers"]), "money")
        with cols[2]:
            kpi_card(t("clv_top"), P(s["top10_share"]), None, "", "chart")
    else:
        st.caption(t("clv_need_two"))
    st.caption(t("clv_note"))
    _no_est = int(table["clv_12m"].isna().sum())
    if _no_est:
        st.caption(t("clv_no_estimate", n=_no_est))
    st.subheader(t("clv_table"))
    st.caption(t("clv_shown", n=min(len(table), 15), total=len(table)))
    tbl(table.head(15), money=("revenue", "avg_order", "clv_12m"))


def _fmt_kpi(key: str, v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "-"
    if key == "margin":
        return P(v)
    if key in ("revenue", "profit", "aov"):
        return M(v)
    return f"{v:,.0f}"


def targets_card(df, k=None):
    """The numbers the user is aiming for, and where the current period stands against them."""
    st.markdown("---")
    st.subheader(t("tg_title"))
    st.caption(t("tg_hint"))
    tg = targets.kpi_targets()
    labels = {"revenue": "k_revenue", "profit": "k_profit", "margin": "k_margin", "orders": "k_orders", "aov": "k_aov"}
    cols = st.columns(len(targets.KPI_KEYS))
    vals = {}
    for col, key in zip(cols, targets.KPI_KEYS):
        with col:
            vals[key] = st.number_input(t(labels[key]), value=float(tg.get(key, 0.0)), min_value=0.0,
                                        step=1.0, format=("%.0f" if key == "orders" else "%.2f"), key=f"tg_{key}")
    if st.button(t("tg_save"), key="tg_save_btn"):
        targets.set_kpi_targets({x: v for x, v in vals.items() if v > 0})
        tg = targets.kpi_targets()        # compare against what was just saved, not the values read before it
        st.success(t("tg_saved"))
    rows = targets.compare_kpis(k if k is not None else mt.kpis(df), tg)
    if not rows:
        st.caption(t("tg_none"))
        return
    view = pd.DataFrame([{"": t(labels[r["key"]]),
                          t("tg_actual"): _fmt_kpi(r["key"], r["actual"]),
                          t("tg_target"): _fmt_kpi(r["key"], r["target"]),
                          t("tg_gap"): _fmt_kpi(r["key"], r["gap"]),
                          t("tg_status"): t("tg_met") if r["met"] else t("tg_missed")} for r in rows])
    if rtl():
        view = view[list(reversed(list(view.columns)))]
    st.dataframe(view, hide_index=True, width="stretch")


def budget_card(df):
    """Planned revenue per month against what the file actually shows, month by month."""
    st.markdown("---")
    st.subheader(t("bd_title"))
    st.caption(t("bd_hint"))
    saved = targets.budget()
    months = []
    if "month" in df and df["month"].notna().any():
        months = sorted({pd.Timestamp(m).strftime("%Y-%m") for m in pd.to_datetime(df["month"]).dropna().unique()})[-6:]
    months = sorted(set(months) | set(saved))
    if not months:
        st.caption(t("bd_none"))
        return
    cols = st.columns(min(len(months), 6))
    vals = {}
    for i, m in enumerate(months):
        with cols[i % len(cols)]:
            vals[m] = st.number_input(m, value=float(saved.get(m, 0.0)), min_value=0.0, step=1000.0,
                                      format="%.0f", key=f"bd_{m}")
    if st.button(t("bd_save"), key="bd_save_btn"):
        targets.set_budget({m: v for m, v in vals.items() if v > 0})
        saved = targets.budget()          # the table below compares against the new budget, not the old one
        st.success(t("bd_saved"))
    cmp = targets.compare_months(df, saved)
    if cmp.empty:
        st.caption(t("bd_none"))
        return
    view = pd.DataFrame({
        t("bd_month"): [i18n.month_label(pd.Timestamp(m), lang()) for m in cmp["month"]],
        t("bd_actual"): [M(v) for v in cmp["actual"]],
        t("bd_budget"): ["-" if pd.isna(v) else M(v) for v in cmp["budget"]],
        t("bd_variance"): ["-" if pd.isna(v) else M(v) for v in cmp["variance"]],
        t("tg_status"): ["-" if pd.isna(v) else (t("bd_over") if o else t("bd_under")) for v, o in zip(cmp["variance"], cmp["over"])],
    })
    if rtl():
        view = view[list(reversed(list(view.columns)))]
    st.dataframe(view, hide_index=True, width="stretch")


def discounts_card(df):
    """What the discounts cost and what they did to the margin. Only shown when the file has the column."""
    if df is None or df.empty or "discount" not in df:
        return
    s = discounts.summary(df)
    if not s.get("rows"):
        return
    st.markdown("---")
    st.subheader(t("dc_title"))
    st.caption(t("dc_hint"))
    c = st.columns(4)
    with c[0]:
        kpi_card(t("dc_total"), M(s["total"]), None, t("dc_of_sales") + ": " + P(s["of_sales"]), "money")
    with c[1]:
        kpi_card(t("dc_rows"), f"{s['rows']:,}", None, t("c_share") + ": " + P(s["share_rows"]), "rows")
    with c[2]:
        kpi_card(t("dc_margin_disc"), P(s["margin_disc"]), None, t("dc_margin_plain") + ": " + P(s["margin_plain"]), "margin")
    with c[3]:
        kpi_card(t("dc_margin_gap"), P(s["margin_gap"]), None, "", "margin")
    st.subheader(t("dc_top"))
    tbl(discounts.by_product(df), money=("discount", "revenue", "profit"), pct=("share", "margin"))
    risk = discounts.rows_at_risk(df)
    if not risk.empty:
        st.subheader(t("dc_risk"))
        tbl(risk, money=("revenue", "discount", "profit"), pct=("discount_share",))


def page_overview():
    page_title(t("overview_title"), PAGE_ICONS.get("overview_title", "chart"))
    if not need_data():
        return
    currency_notice()
    reconcile_panel(expanded=True)
    _k, _conf = _kind()
    if _k != "sales" and _conf >= 0.5:
        template_overview(_k, frame(), S("raw"))
        return
    df, f, prev = filter_bar(frame())
    if df.empty:
        return
    k = mt.kpis(df)
    pk = mt.kpis(prev) if prev is not None else None
    deltas = mt.kpi_deltas(k, pk)
    growth = deltas.get("revenue", float("nan"))
    growth_note = t("vs_prev")
    if np.isnan(growth):
        # no earlier window inside the data: fall back to the last two complete months
        mts = mt.time_series(df, "MS", "revenue")
        if len(mts) >= 3:
            growth = mt.growth(float(mts["revenue"].iloc[-2]), float(mts["revenue"].iloc[-3])) if (df["date"].max() - mts["period"].iloc[-1]).days < 27 \
                else mt.growth(float(mts["revenue"].iloc[-1]), float(mts["revenue"].iloc[-2]))
            growth_note = t("growth_month_note")
    all_k = {"revenue": (t("k_revenue"), M(k["revenue"]), deltas.get("revenue")),
             "profit": (t("k_profit"), M(k["profit"]) if not np.isnan(k["profit"]) else "-", deltas.get("profit")),
             "orders": (t("k_orders"), f"{k['orders']:,}", deltas.get("orders")),
             "aov": (t("k_aov"), M(k["aov"]), deltas.get("aov")),
             "margin": (t("k_margin"), P(k["margin"]), None),
             "customers": (t("k_customers"), f"{k['customers']:,}" if k["customers"] is not None else "-", deltas.get("customers")),
             "cancel": (t("k_cancel"), P(k["cancel_rate"]), None),
             "growth": (t("k_growth"), P(growth) if not np.isnan(growth) else t("growth_na"), None if np.isnan(growth) else growth)}
    notes = insights.chart_notes(df)
    with st.container(border=True):
        hero_line(df)
        quality_line(df)
        health_card(df)
        status_card(df, prev)
        st.subheader(t("dec_title"))
        st.caption(t("dec_sub"))
        _dec = decisions.rank(df, S("raw"), 5)
        if not _dec:
            st.caption(t("dec_empty"))
        for r in _dec:
            _dk = r.get("kind", "exposure")
            _tag = f'<span class="bl-pill bl-info" style="margin-inline-end:6px">{t("dk_" + _dk)}</span>'
            _note = f' <span class="bl-muted">{t("dk_past_note")}</span>' if _dk == "past" else ""
            st.markdown(f'<div class="bl-rec"><span class="bl-pill bl-{r["level"]}">{t("h_" + r["level"]) if ("h_" + r["level"]) in i18n.EN else r["level"].upper()}</span> &nbsp; {_tag}{i18n.render_decision(lang(), r, S("currency", ""))}{_note}</div>',
                        unsafe_allow_html=True)
        if _dec:
            st.caption(t("dec_note"))
    _asof = trust.as_of(df)
    if _asof is not None:
        st.caption(t("as_of_line", d=f"{_asof:%d/%m/%Y}"))
    main_keys = [x for x in ("revenue", "profit", "orders", "growth") if x in all_k]
    cols = st.columns(len(main_keys))
    for col, key in zip(cols, main_keys):
        lbl, val, dl = all_k[key]
        with col:
            kpi_card(lbl, val, dl, (growth_note if key == "growth" else t("vs_prev")) if dl is not None else "",
                     KPI_ICONS.get(key, ""))
    with st.expander(t("more_kpis")):
        rest = [x for x in all_k if x not in main_keys]
        for i in range(0, len(rest), 4):
            cols = st.columns(4)
            for col, key in zip(cols, rest[i:i + 4]):
                lbl, val, dl = all_k[key]
                with col:
                    kpi_card(lbl, val, dl, t("vs_prev") if dl is not None else "", KPI_ICONS.get(key, ""))
    if np.isnan(k["profit"]):
        st.caption(t("profit_na"))
    st.caption(t("growth_note"))
    freq = mt.pick_freq(df)
    ts = mt.time_series(df, freq, "revenue", trim=True)
    pts = mt.time_series(prev, freq, "revenue", trim=True) if prev is not None else None
    c1, c2 = st.columns([3, 2])
    with c1:
        trend_fig(ts, "revenue", t("chart_revenue_trend"), "ov_rev", compare=pts, cmp_label=t("prev_period"))
        note(notes, "trend")
    with c2:
        tp = mt.by_dimension(df, "product")
        if not tp.empty:
            chart(charts.bars(tp, "product", "revenue", t("chart_top_products"), dark(), rtl(), top=8), "ov_top")
            note(notes, "top_product")
    c3, c4, c5 = st.columns(3)
    with c3:
        ct = mt.by_dimension(df, "city")
        if not ct.empty:
            ct["city"] = ct["city"].map(lambda v: i18n.city_label(v, lang()))
            chart(charts.bars(ct, "city", "revenue", t("chart_by_city"), dark(), rtl(), top=8), "ov_city")
    with c4:
        pm = mt.by_dimension(df, "payment")
        if not pm.empty:
            chart(charts.donut(pm, "payment", "revenue", t("chart_by_payment"), dark(), rtl()), "ov_pay")
    with c5:
        cg = mt.by_dimension(df, "category")
        if not cg.empty:
            chart(charts.donut(cg, "category", "revenue", t("chart_by_category"), dark(), rtl()), "ov_cat")
    if not np.isnan(k["profit"]):
        trend_fig(mt.time_series(df, freq, "profit", trim=True), "profit", t("chart_profit_trend"), "ov_profit")
    targets_card(df, k)



def page_sales():
    page_title(t("sales_title"), PAGE_ICONS.get("sales_title", "chart"))
    if not need_data() or not _sales_only():
        return
    df, f, prev = filter_bar(frame(), "sf", compare=False)
    if df.empty:
        return
    freq = mt.pick_freq(df)
    ts = mt.time_series(df, freq, "revenue", trim=True)
    o = _orders_series(df, freq)
    full = mt.time_series(df, freq, "revenue", trim=False)
    o = o[o["period"].isin(ts["period"])]            # same periods as the revenue chart, no fake drop at the end
    if "date" in df and df["date"].notna().any():
        end = df["date"].max()
        st.caption(t("data_through", d=_iso(i18n.month_label(end, lang()) if freq == "MS" else end.strftime("%d/%m/%Y")))
                   + (" " + t("data_trimmed") if len(full) > len(ts) else ""))
    c1, c2 = st.columns(2)
    with c1:
        trend_fig(ts, "revenue", t("chart_revenue_trend"), "s_rev")
    with c2:
        trend_fig(o, "orders", t("chart_orders_trend"), "s_ord")
    c3, c4 = st.columns(2)
    with c3:
        m = ts.merge(o, on="period")
        m["aov"] = m["revenue"] / m["orders"].replace(0, np.nan)
        trend_fig(m.fillna(0), "aov", t("chart_aov_trend"), "s_aov")
    with c4:
        wd = mt.weekday_pattern(df)
        if not wd.empty:
            chart(charts.weekday_fig(wd, t("weekdays").split(","), t("chart_weekday"), dark(), rtl()), "s_wd")
    if peak.has_time(df):
        st.subheader(t("peak_title"))
        ph = peak.by_hour(df)
        chart(charts.bars(ph, "hour", "revenue", t("peak_chart"), dark(), rtl(), horizontal=False, top=24), "s_peak")
        s = peak.summary(df)
        if s is not None:
            st.caption(t("peak_caption", hour=f"{s['peak_hour']:02d}:00", share=P(s["peak_share"] * 100),
                         quiet=f"{s['quiet_hour']:02d}:00"))
        best = peak.best_slot(df)
        if best is not None:
            days = t("weekdays").split(",")
            st.caption(t("peak_best", day=days[best["weekday"]], hour=f"{best['hour']:02d}:00"))
        dpf = peak.dayparts_frame(df)
        if not dpf.empty:
            tbl(pd.DataFrame({t("peak_dayparts"): [t(k) for k in dpf["dp"]],
                              t("peak_share_col"): [P(v * 100) for v in dpf["share"]]}))
    else:
        st.caption(t("peak_none"))
    if "city" in df and "month" in df:
        heat = df[~df["cancelled"]].groupby(["city", "month"])["revenue"].sum().reset_index()
        heat["month"] = heat["month"].dt.strftime("%Y-%m")
        heat["city"] = heat["city"].map(lambda v: i18n.city_label(v, lang()))
        chart(charts.heatmap(heat, "month", "city", "revenue", t("city_month_heat"), dark(), rtl()), "s_heat")
    c5, c6 = st.columns(2)
    for col, dim, key in ((c5, "payment", "cancel_by_payment"), (c6, "city", "cancel_by_city")):
        cb = mt.cancellation_by(df, dim)
        if not cb.empty:
            with col:
                chart(charts.bars(cb.rename(columns={"rate": "rate"}), dim, "rate", t(key), dark(), rtl(), color=theme.ACCENT), f"s_{dim}_c")
    st.subheader(t("compare_two"))
    if "date" in df:
        lo, hi = frame()["date"].min().date(), frame()["date"].max().date()
        mid = lo + (hi - lo) / 2
        ca, cb_ = st.columns(2)
        ra = ca.date_input(t("period_a"), value=(lo, mid), min_value=lo, max_value=hi, key="cmp_a")
        rb = cb_.date_input(t("period_b"), value=(mid, hi), min_value=lo, max_value=hi, key="cmp_b")
        if len(ra) == 2 and len(rb) == 2:
            ka = mt.kpis(apply_filters(frame(), Filters(start=pd.Timestamp(ra[0]), end=pd.Timestamp(ra[1]))))
            kb = mt.kpis(apply_filters(frame(), Filters(start=pd.Timestamp(rb[0]), end=pd.Timestamp(rb[1]))))
            rows = []
            for key, lbl, fm in (("revenue", "k_revenue", M), ("profit", "k_profit", M), ("orders", "k_orders", lambda v: f"{v:,}"), ("aov", "k_aov", M)):
                rows.append({"": t(lbl), t("period_a"): fm(ka[key]) if not pd.isna(ka[key]) else "-", t("period_b"): fm(kb[key]) if not pd.isna(kb[key]) else "-",
                             t("change"): i18n.fmt_delta(mt.growth(kb[key], ka[key]))})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.subheader(t("auto_chart"))
    st.caption(t("auto_chart_help"))
    cols = [c for c in df.columns if c not in ("month", "cancelled")]
    a1, a2 = st.columns(2)
    xcol = a1.selectbox(t("x_axis"), cols, index=cols.index("date") if "date" in cols else 0, key="ac_x")
    num = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
    ycol = a2.selectbox(t("y_axis"), [None] + num, index=(num.index("revenue") + 1) if "revenue" in num else 0, key="ac_y")
    chart(charts.auto_chart(df, xcol, ycol, f"{xcol} / {ycol}" if ycol else str(xcol), dark(), rtl()), "s_auto")
    budget_card(frame())
    channel_card(frame())
    salesperson_card(frame())
    breakeven_card(frame())


def page_products():
    page_title(t("products_title"), PAGE_ICONS.get("products_title", "chart"))
    if not need_data() or not _sales_only():
        return
    df, f, _ = filter_bar(frame(), "pf", compare=False)
    if df.empty:
        return
    pt = prod.product_table(df)
    if pt.empty:
        st.info(t("needs_data"))
        return
    d, r = dark(), rtl()
    has_profit = "profit" in pt
    c1, c2 = st.columns(2)
    with c1:
        clicked = chart(charts.bars(pt, "product", "revenue", t("top_by_revenue"), d, r, top=10), "p_rev", select=True)
        clicked_name = (clicked.get("y") if clicked and isinstance(clicked.get("y"), str) else clicked.get("x") if clicked else None)
    with c2:
        if has_profit:
            chart(charts.profit_bars(pt.sort_values("profit", ascending=False), "product", "profit", t("top_by_profit"), d, r, top=10), "p_prof")
    if has_profit:
        _tot = float(df["revenue"].sum()) if "revenue" in df else 0.0
        for _i, (_, lr) in enumerate(prod.losing_money(pt).head(3).iterrows()):
            _lv = decisions.severity("loss", abs(float(lr["profit"])), _tot, allow_red=_i == 0)
            _c = {"risk": theme.BAD, "warn": theme.WARN, "info": theme.INFO}[_lv]
            _tint = {"risk": "rgba(163,58,50,.08)", "warn": "rgba(180,84,31,.08)", "info": "rgba(46,110,142,.08)"}[_lv]
            st.markdown(f'''<div class="bl-rec" style="border-inline-start:3px solid {_c};background:{_tint}">
              <b style="color:{_c}">{t("alert_loss", name=lr["product"])}</b><br>{t("alert_loss_sub", loss=M(abs(lr["profit"])))}</div>''', unsafe_allow_html=True)
    pa = health.product_actions(df)
    if not pa.empty:
        st.subheader(t("action_title"))
        st.caption(t("action_sub"))
        cols = [(t("c_product"), list(pa["product"])),
                (t("col_problem"), ["{} ({})".format(t("prob_" + r), P(v) if r != "losing_money" else M(v)) for r, v in zip(pa["reason"], pa["value"])]),
                (t("col_action"), [t(x) for x in pa["action"]])]
        if rtl():
            cols = cols[::-1]
        view = pd.DataFrame(dict(cols))
        st.dataframe(view, hide_index=True, width="stretch", height=min(80 + 36 * len(view), 420))
    ap = affinity.pairs(df, min_orders=3, limit=10)
    st.subheader(t("aff_title"))
    st.caption(t("aff_sub"))
    if ap.empty:
        st.caption(t("aff_none"))
    else:
        av = pd.DataFrame({t("aff_a"): ap["a"], t("aff_b"): ap["b"],
                           t("aff_orders"): ap["orders"].map(lambda v: f"{int(v):,}"),
                           t("aff_support"): ap["support"].map(lambda v: f"{float(v) * 100:.1f}%"),
                           t("aff_lift"): ap["lift"].map(
                               lambda v: "—" if v is None or pd.isna(v) else f"{float(v):.1f}×")})
        st.dataframe(av, hide_index=True, width="stretch", height=min(80 + 36 * len(av), 420))
        st.caption(t("aff_note"))
        st.caption(t("aff_min", n=3))
    if has_profit:
        c3, c4 = st.columns(2)
        with c3:
            st.subheader("▼ " + t("losing_money"))
            tbl(prod.losing_money(pt)[["product", "revenue", "profit", "margin_pct"]], money=("revenue", "profit"))
        with c4:
            st.subheader(t("low_margin"))
            lm = prod.low_margin(pt)
            tbl(lm[lm["profit"] >= 0][["product", "revenue", "profit", "margin_pct"]] if not lm.empty else lm, money=("revenue", "profit"))
        chart(charts.scatter_margin(pt.dropna(subset=["margin_pct"]), t("price_vs_cost") + " (" + t("c_margin") + ")", d, r), "p_scatter")
    st.subheader(t("declining"))
    st.caption(t("decl_note"))
    tbl(prod.declining(df), money=("before", "recent"))
    st.subheader(t("weakest"))
    tbl(pt.sort_values("revenue").head(8)[[c for c in ("product", "revenue", "profit", "orders", "margin_pct") if c in pt]], money=("revenue", "profit"))
    st.subheader(t("abc"))
    st.caption(t("abc_note"))
    abc = prod.abc_classes(pt)
    tbl(abc[["product", "revenue", "cum_share", "abc"]].rename(columns={"cum_share": "margin_pct"}), money=("revenue",), height=300)
    if "category" in df:
        st.subheader(t("cat_title"))
        cg = mt.by_dimension(df, "category")
        cc1, cc2 = st.columns([2, 3])
        with cc1:
            chart(charts.donut(cg, "category", "revenue", t("chart_by_category"), d, r), "p_cat")
        with cc2:
            tbl(cg, money=("revenue", "profit"))
    st.subheader(t("compare_products"))
    pick = st.multiselect(t("compare_pick"), pt["product"].tolist(), max_selections=2, key="cmp_prod",
                          placeholder=t("choose_options"))
    if len(pick) == 2:
        tbl(pt[pt["product"].isin(pick)], money=("revenue", "profit", "avg_price", "avg_unit_cost"))
    st.subheader(t("price_vs_cost"))
    if "avg_price" in pt and "avg_unit_cost" in pt:
        tbl(pt[["product", "avg_price", "avg_unit_cost", "margin_pct"]].head(15), money=("avg_price", "avg_unit_cost"))
    product_panel(df, pt["product"].tolist(), clicked_name)
    discounts_card(df)


def page_customers():
    page_title(t("customers_title"), PAGE_ICONS.get("customers_title", "chart"))
    if not need_data() or not _sales_only():
        return
    df, f, _ = filter_bar(frame(), "cf", compare=False)
    if df.empty:
        return
    d, r = dark(), rtl()
    ct = cust.customer_table(df)
    if ct.empty:
        st.info(t("no_customer_col"))
    else:
        rs = cust.repeat_summary(ct)
        cols = st.columns(5)
        with cols[0]:
            kpi_card(t("cust_total"), f"{rs['customers']:,}", ic="users")
        with cols[1]:
            kpi_card(t("cust_repeat"), f"{rs['repeat']:,}", ic="users")
        with cols[2]:
            kpi_card(t("cust_repeat_rate"), P(rs["repeat_rate"]), ic="percent")
        with cols[3]:
            kpi_card(t("cust_avg"), M(rs["avg_spend"]), ic="money")
        with cols[4]:
            kpi_card(t("cust_top10"), P(rs["top10_share"]), ic="percent")
        c1, c2 = st.columns(2)
        with c1:
            st.subheader(t("cust_top"))
            tbl(ct.head(10)[["customer", "orders", "revenue", "avg_order"]], money=("revenue", "avg_order"))
        with c2:
            nr = cust.new_vs_returning(df)
            if not nr.empty:
                fig = charts.go.Figure()
                fig.add_bar(x=nr["month"], y=nr["new"], name=t("new"), marker_color=theme.BRAND)
                fig.add_bar(x=nr["month"], y=nr["returning"], name=t("returning"), marker_color=theme.ACCENT)
                fig.update_layout(barmode="stack", title=t("cust_new_ret"))
                fig.update_xaxes(tickvals=list(nr["month"]),
                                 ticktext=[i18n.month_label(m, lang(), True) for m in nr["month"]],
                                 tickangle=0, automargin=True)
                _f = charts._style(fig, d, 340, r)
                _f.update_layout(margin=dict(l=10, r=10, t=44, b=44))
                chart(_f, "c_newret")
        note(insights.chart_notes(df), "customers")
        rt = retention.retention_rate(df)
        st.subheader(t("ret_title"))
        st.caption(t("ret_sub"))
        if rt["m1"] is None and rt["m3"] is None:
            st.caption(t("ret_none"))
        else:
            rc = st.columns(3)
            with rc[0]:
                kpi_card(t("ret_m1"), P(rt["m1"]) if rt["m1"] is not None else "—", ic="percent")
            with rc[1]:
                kpi_card(t("ret_m3"), P(rt["m3"]) if rt["m3"] is not None else "—", ic="percent")
            with rc[2]:
                kpi_card(t("ret_cohorts"), f"{rt['cohorts']:,}", ic="users")
        coh = retention.cohort_table(df, months=6)
        if not coh.empty:
            st.subheader(t("coh_title"))
            st.caption(t("coh_sub"))
            view = pd.DataFrame({t("coh_cohort"): coh["cohort"],
                                 t("coh_size"): coh["customers"].map(lambda v: f"{int(v):,}")})
            for _k in range(0, 7):
                _col = f"m{_k}"
                if _col in coh:
                    view[t("coh_m", n=_k)] = coh[_col].map(
                        lambda v: "—" if v is None or pd.isna(v) else f"{float(v) * 100:.0f}%")
            st.dataframe(view, hide_index=True, width="stretch", height=min(80 + 36 * len(view), 420))
        if "last_order" in ct:
            today = df["date"].max()
            lap = ct[(today - ct["last_order"]).dt.days >= 90].head(10).copy()
            if not lap.empty:
                lap["days_since"] = (today - lap["last_order"]).dt.days
                st.subheader(t("lapsed_title"))
                st.caption(t("lapsed_sub", days=90))
                tbl(lap[["customer", "orders", "revenue", "last_order", "days_since"]], money=("revenue",))
                st.caption(t("lapsed_msg_title"))
                st.code(t("lapsed_msg"), language=None)
        seg = cust.value_segments(ct)
        sc = seg["segment"].value_counts().reset_index()
        sc.columns = ["segment", "count"]
        sc["segment"] = sc["segment"].map(lambda s: t(f"seg_{s}"))
        c3, c4 = st.columns(2)
        with c3:
            chart(charts.donut(sc, "segment", "count", t("cust_segments"), d, r), "c_seg")
        rf = cust.rfm(df)
        with c4:
            if not rf.empty:
                rc = rf["segment"].value_counts().reset_index()
                rc.columns = ["segment", "count"]
                rc["segment"] = rc["segment"].map(lambda s: t(f"rfm_{s}"))
                chart(charts.bars(rc, "segment", "count", t("rfm_title"), d, r), "c_rfm")
        st.caption(t("rfm_help"))
        if not rf.empty:
            show = rf.head(50).copy()
            show["segment"] = show["segment"].map(lambda s: t(f"rfm_{s}"))
            tbl(show[["customer", "recency", "frequency", "monetary", "R", "F", "M", "segment"]], money=("monetary",), height=300)
    st.subheader(t("geo_title"))
    cg = cust.city_table(df)
    if cg.empty:
        st.info(t("no_city_col"))
    else:
        g1, g2 = st.columns([3, 2])
        with g1:
            cgc = cg.copy()
            cgc["city"] = cgc["city"].map(lambda v: i18n.city_label(v, lang()))
            chart(charts.bars(cgc, "city", "revenue", t("chart_by_city"), d, r, top=12), "c_city")
        with g2:
            tbl(cg, money=("revenue", "profit"))
    clv_card(df)


def page_insights():
    page_title(t("nav_insights"), PAGE_ICONS.get("nav_insights", "chart"))
    if not need_data():
        return
    df, f, _ = filter_bar(frame(), "if", compare=False)
    if df.empty:
        return
    bridge_section(df)
    st.subheader(t("stall_title"))
    if st.button(t("stall_btn"), key="stall_check"):
        st.toast(t("stall_done"))
    stl = prod.stalled(df)
    if stl.empty:
        st.caption(t("stall_none"))
    else:
        for _, r in stl.head(8).iterrows():
            st.write(t("stall_line", name="\u2068" + str(r["product"]) + "\u2069",
                       month=_iso(i18n.month_label(r["last_month"].to_timestamp(), lang())),
                       rev=_iso(M(r["avg_rev"]))))
    st.subheader(t("anomalies"))
    items = anom.detect_all(df)
    if not items:
        st.success(t("no_anomalies"))
    for a in items[:12]:
        title, why = i18n.render_anomaly(lang(), a, S("currency", ""))
        when = a.when.strftime("%Y-%m-%d") if a.when is not None else ""
        sev = {"high": "risk", "medium": "warn", "low": "info"}[a.severity]
        impact = f" &nbsp; <span class='bl-muted'>{t('impact')}: {M(a.impact)}</span>" if abs(a.impact) > 0 else ""
        st.markdown(f'<div class="bl-rec"><span class="bl-pill bl-{sev}">{t("sev_" + a.severity)}</span> &nbsp; <b>{title}</b> &nbsp; {when}'
                    f'<div class="bl-muted" style="margin-top:4px">{why}{impact}</div></div>', unsafe_allow_html=True)
    st.subheader(t("forecast_title"))
    res = fc.forecast_revenue(df)
    if res is None:
        st.info(t("fc_not_enough", n=12))
        return
    if res.forecast.empty:
        st.info(t("fc_not_enough", n={"D": 28, "W": 10, "MS": 8}[res.freq]))
        return
    h = st.slider(t("fc_horizon"), 2, {"D": 90, "W": 26, "MS": 12}[res.freq], {"D": 30, "W": 8, "MS": 3}[res.freq], key="fc_h")
    res = fc.forecast_revenue(df, horizon=h, freq=res.freq) or res
    chart(charts.forecast_fig(res.history, res.forecast, t("forecast_title"), {"actual": t("fc_actual"), "forecast": t("fc_forecast"), "range": t("fc_range")}, dark(), rtl()), "fc_fig")
    nxt = res.forecast.iloc[0]
    st.success(t("fc_plain", mid=_iso(M(nxt["forecast"])), lo=_iso(M(nxt["lower"])), hi=_iso(M(nxt["upper"]))))
    st.markdown(t("fc_total", n=len(res.forecast), unit=t(f"fc_freq_{res.freq}"), mid=M(res.forecast["forecast"].sum()), lo=M(res.forecast["lower"].sum()),
                  hi=M(res.forecast["upper"].sum())))
    if res.mape is not None:
        st.caption(t("fc_accuracy", mape=res.mape))
    st.caption(t("fc_trend", pct=res.trend_pct))
    if res.warning == "low_accuracy":
        st.warning(t("fc_low_accuracy"))
    elif res.warning == "short_history":
        st.caption(t("fc_short"))
    st.caption(t("fc_method"))
    _note = i18n.season_note(lang(), res.season)
    if _note:
        st.caption(_note)
    if res.season and res.season.get("used"):
        st.caption(t("fc_season_dates"))
    # what we predicted, next to what the file later showed: a forecast nobody scores earns no trust
    try:
        ledger.record(res.freq, list(res.forecast["period"]), list(res.forecast["forecast"]), res.method)
        _sc = ledger.evaluate(res.history)
    except Exception:
        _sc = {"n": 0, "mae": None, "wape": None, "rows": []}
    st.subheader(t("fa_title"))
    st.caption(t("fa_sub"))
    if not _sc["rows"]:
        st.caption(t("fa_none"))
    else:
        st.caption(t("fa_sum", n=_sc["n"], mae=M(_sc["mae"]),
                     wape=f"{_sc['wape']:.1f}%" if _sc["wape"] is not None else "—"))
        _fa = pd.DataFrame({t("fa_period"): [r["period"] for r in _sc["rows"]],
                            t("fa_pred"): [M(r["predicted"]) for r in _sc["rows"]],
                            t("fa_actual"): [M(r["actual"]) for r in _sc["rows"]],
                            t("fa_err"): ["—" if r["err_pct"] is None else f"{r['err_pct']:.1f}%" for r in _sc["rows"]]})
        st.dataframe(_fa, hide_index=True, width="stretch")


def _answer_block(ans: asst.Answer, text: str, key: str):
    st.markdown(text)
    if ans.table is not None and not ans.table.empty:
        tb = ans.table.copy()
        if ans.key == "review":
            tb["reason"] = tb["reason"].map(lambda r: t("reason_" + r))
        if ans.key == "anomalies":
            tb["kind"] = tb["kind"].map(lambda k: t("an_" + k))
            tb["severity"] = tb["severity"].map(lambda k: t("sev_" + k))
        if ans.key == "why_drop":
            tb["dimension"] = tb["dimension"].map(lambda k: t(f"ent_{k}"))
        if ans.key == "why_drop":
            tb = tb.rename(columns={"change": "impact"})
        tbl(tb.rename(columns={"dimension": "kind"}), money=("revenue", "profit", "value", "expected", "impact", "before", "recent", "forecast", "lower", "upper")
            if ans.key not in ("review",) else ("profit",))
        if ans.chart and ans.chart[0] == "bar" and ans.chart[1] in ans.table and ans.chart[2] in ans.table:
            chart(charts.bars(ans.table, ans.chart[1], ans.chart[2], "", dark(), rtl(), horizontal=ans.chart[1] != "month", top=10), f"{key}_chart")
    if ans.evidence:
        with st.expander(t("evidence")):
            for e in ans.evidence:
                st.caption(e)


def page_assistant():
    page_title(t("assistant_title"), PAGE_ICONS.get("assistant_title", "chart"))
    st.caption(t("assistant_intro"))
    if not need_data():
        return
    df = frame()
    st.markdown(f"**{t('examples')}**")
    cols = st.columns(4)
    pending = None
    for i in range(1, 9):
        if cols[(i - 1) % 4].button(t(f"ex{i}"), key=f"ex{i}", width="stretch"):
            pending = t(f"ex{i}")
    typed = st.chat_input(t("ask_placeholder"))
    question = typed or pending
    if question:
        ans = asst.ask(question, df)
        text = i18n.render_answer(lang(), ans, S("currency", ""))
        if S("llm_on") and S("llm_consent") and S("llm_key") and ans.ok:
            try:
                text = llm.rewrite(S("llm_url"), S("llm_model"), S("llm_key"), question, text, asst.facts_for_llm(df), lang())
            except Exception as e:  # network or provider error: fall back to the local answer
                st.warning(t("llm_error", err=str(e)[:120]))
        st.session_state["chat"].append({"q": question, "ans": ans, "text": text})
    for i, m in enumerate(S("chat", [])):
        with st.chat_message("user"):
            st.write(m["q"])
        with st.chat_message("assistant"):
            _answer_block(m["ans"], m["text"], f"chat{i}")


def bridge_section(df):
    st.subheader(t("br_title"))
    b = bridge.bridge(df)
    if not b:
        st.caption(t("br_none"))
        return
    pct = b["total"] / b["prev_rev"] * 100 if b["prev_rev"] else 0
    st.write(t("br_sub", prev=i18n.month_label(b["prev"], lang()), cur=i18n.month_label(b["cur"], lang()),
               total=_iso(M(b["total"])), pct=_iso(P(pct))))
    fig = charts.bridge_waterfall([t("br_volume"), t("br_price"), t("br_new"), t("br_lost")],
                                  [b["volume"], b["price"], b["new"], b["lost"]], b["prev_rev"], b["cur_rev"],
                                  _iso(i18n.month_label(b["prev"], lang())), _iso(i18n.month_label(b["cur"], lang())),
                                  "", M, dark=dark(), rtl=rtl())
    chart(fig, "br_deltas")
    st.caption(t("br_axis_cut"))
    st.caption(t("br_ends", prev=_iso(M(b["prev_rev"])), cur=_iso(M(b["cur_rev"]))))
    if b["top_down"] and abs(b["top_down"][0][1]) > abs(b["total"]):
        st.caption(t("br_offset", big=_iso(M(abs(b["top_down"][0][1]))), net=_iso(M(abs(b["total"])))))
    if abs(b.get("check", 0.0)) <= max(1.0, abs(b["total"]) * 0.001):
        st.caption(t("br_check", total=_iso(M(abs(b["total"])))))
    else:
        st.caption(t("br_check_diff", diff=_iso(M(abs(b.get("check", 0.0))))))
    c1, c2 = st.columns(2)
    with c1:
        st.caption(t("br_up"))
        for n, v in b["top_up"]:
            st.write(f"\u2068{n}\u2069: {_iso(M(v))}")
    with c2:
        st.caption(t("br_down"))
        for n, v in b["top_down"]:
            st.write(f"\u2068{n}\u2069: {_iso(M(v))}")
    if "cust_new" in b:
        st.caption(t("br_cust", new=_iso(M(b["cust_new"])), lost=_iso(M(abs(b["cust_lost"])))))


def scenario_section(df):
    st.subheader(t("sc_title"))
    st.caption(t("sc_sub"))
    c = st.columns(4)
    pr = c[0].slider(t("sc_price"), -20, 20, 0, key="sc_p")
    vo = c[1].slider(t("sc_vol"), -30, 30, 0, key="sc_v")
    co = c[2].slider(t("sc_cost"), -20, 20, 0, key="sc_c")
    fx = c[3].slider(t("sc_fixed"), -30, 30, 0, key="sc_f")
    r = bridge.scenario(df, pr, vo, co, fx, 0.0)
    st.write(t("sc_text", a=_iso(M(r["profit"])), b=_iso(M(r["new_profit"])), d=_iso(M(r["new_profit"] - r["profit"]))))
    st.caption(t("sc_note"))


def tracker_section(cur):
    st.subheader(t("tk_title"))
    st.caption(t("tk_sub"))
    base = st.session_state.get("tracker", pd.DataFrame({"decision": pd.Series(dtype="string"), "owner": pd.Series(dtype="string"), "deadline": pd.Series(dtype="datetime64[ns]"),
                                                         "expected_gain": pd.Series(dtype="float"), "actual_gain": pd.Series(dtype="float"), "status": pd.Series(dtype="string")}))
    if base.empty and not S("tracker_open"):
        st.caption(t("tk_empty"))
        if st.button(t("tk_add"), type="primary"):
            st.session_state["tracker_open"] = True
            st.rerun()
        return
    ed = st.data_editor(base, num_rows="dynamic", width="stretch", key="tracker_ed", column_config={
        "decision": st.column_config.TextColumn(t("tk_decision")), "owner": st.column_config.TextColumn(t("tk_owner")),
        "deadline": st.column_config.DateColumn(t("tk_deadline")), "expected_gain": st.column_config.NumberColumn(t("tk_expected")),
        "actual_gain": st.column_config.NumberColumn(t("tk_actual")),
        "status": st.column_config.SelectboxColumn(t("tk_status"), options=[t("tk_open"), t("tk_done"), "open", "done"])})
    st.session_state["tracker"] = ed
    sm = bridge.tracker_summary(ed.replace({t("tk_done"): "done"}))
    if sm["n"] == 0:
        st.caption(t("tk_empty"))
        return
    st.write(t("tk_summary", n=_iso(sm["n"]), done=_iso(sm["done"]), late=_iso(sm["late"]), exp=_iso(M(sm["expected"])), act=_iso(M(sm["actual"]))))
    st.download_button(t("tk_dl"), ed.to_csv(index=False).encode("utf-8-sig"), "decisions.csv", "text/csv")


def _trust_panel(df, raw):
    """Plain-language answer to "can I trust these numbers?"."""
    items = trust.checks(df, raw)
    sc = trust.score(items)
    lvl = "trust_high" if sc >= 85 else ("trust_medium" if sc >= 65 else "trust_low")
    st.subheader(t("trust_title"))
    st.caption(t("trust_sub"))
    color = "bl-up" if sc >= 85 else ("bl-flat" if sc >= 65 else "bl-down")
    st.markdown(f'<span class="{color}" style="font-size:1.6rem;font-weight:700">{sc}/100</span> &nbsp; {t("trust_score")}: {t(lvl)}', unsafe_allow_html=True)
    rows = []
    for it in items:
        val = it["value"]
        if it["key"] in ("trust_coverage", "trust_fresh"):
            val = f"{val} {t('trust_days')}"
        rows.append({t("c_name"): t(it["key"]), t("c_value"): val, t("trust_state"): t("trust_" + it["level"])})
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def hero_line(df):
    b = bridge.bridge(df)
    if not b or not b["prev_rev"]:
        return
    pct = b["total"] / b["prev_rev"] * 100
    key = "hero_up" if pct > 1 else ("hero_down" if pct < -1 else "hero_flat")
    try:
        period = i18n.month_label(pd.Period(str(b["cur"])).start_time, lang())
    except Exception:
        period = str(b["cur"])
    try:
        prev_label = i18n.month_label(pd.Period(str(b["prev"])).start_time, lang())
    except Exception:
        prev_label = str(b.get("prev", ""))
    parts = [t(key, pct=_iso(f"{abs(pct):.1f}%"), cur=_iso(period), prev=_iso(prev_label))]
    side = b["top_down"] if pct < 0 else b["top_up"]
    name = str(side[0][0]).strip() if side else ""
    if name and name.lower() not in ("nan", "none", "<na>", "nat"):
        big = abs(side[0][1]) > abs(b["total"]) * 1.05
        k = ("hero_cause_part" if pct < 0 else "hero_cause_up_part") if big else "hero_cause"
        parts.append(t(k, name="\u2068" + name + "\u2069", v=_iso(M(abs(side[0][1])))))
    else:
        # no single product explains the move: name another group that did, then the biggest step of the change,
        # so the reason slot is never left blank
        alt = bridge.alt_dim(df, b)
        steps = [(k, v) for k, v in (("br_volume", b["volume"]), ("br_price", b["price"]), ("br_new", b["new"]), ("br_lost", b["lost"])) if abs(v) > 0]
        if alt:
            parts.append(t("hero_cause", name="\u2068" + alt[1] + "\u2069", v=_iso(M(abs(alt[2])))))
        elif steps:
            k, v = max(steps, key=lambda kv: abs(kv[1]))
            parts.append(t("hero_cause", name="\u2068" + t(k) + "\u2069", v=_iso(M(abs(v)))))
    t_ = prod.product_table(df)
    if not t_.empty and "profit" in t_:
        n = len(prod.losing_money(t_))
        if n:
            parts.append(t("hero_loss", n=_iso(n)))
    st.markdown(f'<div class="bl-card" style="font-size:1.15rem;font-weight:700">{" ".join(parts)}</div>', unsafe_allow_html=True)


def debt_section(cur):
    st.subheader(t("debt_title"))
    st.caption(t("debt_sub"))
    base = st.session_state.get("debts", pd.DataFrame({"customer": pd.Series(dtype="string"), "amount": pd.Series(dtype="float"), "due": pd.Series(dtype="datetime64[ns]")}))
    ed = st.data_editor(base, num_rows="dynamic", width="stretch", key="debt_ed", column_config={
        "customer": st.column_config.TextColumn(t("debt_cust")), "amount": st.column_config.NumberColumn(t("debt_amt"), min_value=0.0),
        "due": st.column_config.DateColumn(t("debt_due"))})
    st.session_state["debts"] = ed
    d = debt.aging(ed)
    if d.empty:
        st.caption(t("debt_none"))
        return
    sm = debt.summary(d)
    st.write(t("debt_total", total=_iso(M(sm["total"])), n=_iso(sm["count"]), over=_iso(M(sm["overdue"]))))
    st.bar_chart(pd.DataFrame({"x": [t("bk_" + b) for b in debt.BUCKETS], "v": [sm["by_bucket"][b] for b in debt.BUCKETS]}).set_index("x"))
    who = st.selectbox(t("debt_pick"), [f'{r.customer} ({r.amount:,.0f})' for r in d.itertuples()])
    r = d.iloc[[f'{x.customer} ({x.amount:,.0f})' for x in d.itertuples()].index(who)]
    st.caption(t("debt_msg"))
    st.code(debt.reminder(str(r["customer"]), float(r["amount"]), int(r["days_late"]), lang(), cur), language=None, wrap_lines=True)


def page_shop():
    """Follow-through for any company: the month's target, the cash outlook, the decisions in flight and what is owed."""
    page_title(t("shop_title"), PAGE_ICONS.get("shop_title", "chart"))
    st.caption(t("shop_intro"))
    if not need_data():
        return
    df = frame()
    cur = S("currency", "")
    live = df[~df["cancelled"]] if "cancelled" in df else df

    st.subheader(t("goal_title"))
    mrev = float(live[live["date"].dt.to_period("M") == live["date"].max().to_period("M")]["revenue"].sum())
    target = st.number_input(t("goal_input"), min_value=0.0, value=float(round(mrev * 1.1, -3)) or 1000.0, step=1000.0, format="%.0f")
    st.caption(t("goal_fmt", v=_iso(M(target))) + " · " + _iso(f"{target:,.0f}"))
    g = shop.goal_progress(df, target)
    bar(g["pct"], label=f'{g["pct"]:.0f}%')
    if g["days_left"] == 0:
        st.write(t("goal_done", got=_iso(M(g["got"])), pct=_iso(f'{g["pct"]:.0f}')))
    else:
        st.write(t("goal_text", got=_iso(M(g["got"])), pct=_iso(f'{g["pct"]:.0f}'), pace=_iso(M(g["pace"])), left=_iso(g["days_left"]), need=_iso(M(g["need_per_day"]))))

    st.subheader(t("cash_title"))
    fixed = st.number_input(t("cash_fixed"), min_value=0.0, value=0.0, step=1000.0)
    if fixed <= 0:
        st.warning(t("cash_need_fixed"))
    else:
        c = shop.cash_outlook(df, fixed)
        st.write(t("cash_text", exp=_iso(M(c["expected"])), lo=_iso(M(c["low"])), hi=_iso(M(c["high"]))))
        st.caption(t("cash_note"))

    tracker_section(cur)                  # decisions taken, owner and deadline, expected against actual
    debt_section(cur)                     # what is owed to the company

    if "customer_id" in df and live["customer_id"].notna().any():
        st.subheader(t("due_title"))
        ex = shop.expected_today(df)
        if ex.empty:
            st.caption(t("due_none"))
        else:
            st.caption(t("due_sub"))
            tbl(ex)

    scenario_section(df)                  # what-if on price, volume, cost

    prods = sorted(live["product"].dropna().unique()) if "product" in df else []
    if prods:
        st.subheader(t("sim_title"))
        sp = st.selectbox(t("sim_product"), prods)
        ch = st.slider(t("sim_change"), -30, 30, 5)
        sm = shop.price_sim(df, sp, ch)
        st.write(t("sim_text", vol=_iso(f'{sm["vol_pct"]:+.0f}'), rev=_iso(M(sm["new_rev"] - sm["rev"])),
                  prof=_iso(M(sm["new_profit"] - sm["profit"])) if sm["profit"] == sm["profit"] else "-"))
        st.caption(t("sim_note"))

        st.subheader(t("stock_title"))
        sk = shop.stock_tools(df)
        sk["flag"] = sk["flag"].map(lambda x: t("flag_" + x))
        tbl(sk[["product", "sold_recent", "days_since_sale", "flag", "reorder_7d"]].head(15), money=())
        st.caption(t("stock_note"))

    st.subheader(t("days_title"))
    bd = shop.best_days(df, lang())
    st.bar_chart(bd.set_index("day"))

    st.subheader(t("wa_title"))
    st.caption(t("wa_sub"))
    st.code(shop.daily_summary(df, lang(), cur), language=None, wrap_lines=True)


def page_reports():
    ui_pages.reports_page(_ui_ctx())


def _db_source_form() -> None:
    """Connect a real database: test it, pick a table, see the rows, map the columns, save it as a source."""
    d = dbconnect
    c1, c2 = st.columns([2, 1])
    dialect = c1.selectbox(t("db_kind"), list(d.DIALECTS), format_func=lambda k: d.LABEL[k], key="db_dialect")
    parts: dict = {"dialect": dialect}
    pwd = ""
    if dialect == "sqlite":
        parts["path"] = st.text_input(t("db_file"), key="db_file", placeholder="C:\\Users\\you\\Documents\\shop.db")
    else:
        parts["port"] = c2.number_input(t("db_port"), min_value=0, max_value=65535,
                                        value=d.DEFAULT_PORTS[dialect], key="db_port")
        parts["host"] = st.text_input(t("db_host"), key="db_host", placeholder="db.example.com")
        c3, c4 = st.columns(2)
        parts["database"] = c3.text_input(t("db_name"), key="db_name")
        parts["user"] = c4.text_input(t("db_user"), key="db_user")
        if dialect == "mssql":
            _drv = d.odbc_drivers()
            st.caption(t("db_odbc_found", drivers=", ".join(_drv) if _drv else "-"))
        pwd = st.text_input(t("db_pass"), type="password", key="db_pass", help=t("db_pass_help"))
    if st.button(t("db_test"), key="db_test"):
        url = ""
        try:
            url = d.url_from(parts, pwd)
        except ValueError:
            st.session_state["db_ok"] = False
            st.error(t("src_err_bad_db"))
        if url:
            ok, err = d.test(url)
            st.session_state["db_ok"] = ok
            (st.success if ok else st.error)(t("db_test_ok") if ok else t("src_err_" + err))
    if not st.session_state.get("db_ok"):
        st.caption(t("db_safe_help"))
        return
    url = d.url_from(parts, pwd)
    tables, terr = d.list_tables(url)
    table, mapping = "", {}
    if tables:
        table = st.selectbox(t("db_table"), tables, key="db_table")
        dfp, perr = d.preview(url, table)
        if dfp is None:
            st.error(t("src_err_" + (perr or "read_error")))
        else:
            st.caption(t("db_preview", n=len(dfp)))
            st.dataframe(dfp, width="stretch", hide_index=True)
            cols = [str(c) for c in dfp.columns]
            sug = d.suggest_mapping(cols)
            st.markdown("**" + t("db_cols") + "**")
            boxes = st.columns(3)
            for i, role in enumerate(("date", "revenue", "cost", "customer", "product")):
                opts = [""] + cols
                cur = sug.get(role) or ""
                pick = boxes[i % 3].selectbox(t("db_col_" + role), opts,
                                              index=opts.index(cur) if cur in opts else 0, key=f"dbmap_{role}")
                if pick:
                    mapping[role] = pick
    else:
        st.warning(t("src_err_" + (terr or "no_tables")))
    query = ""
    with st.expander(t("db_advanced")):
        st.caption(t("db_sql_help"))
        query = st.text_area(t("db_sql"), key="db_sql", height=110,
                             placeholder="SELECT * FROM sales WHERE order_date >= '2026-01-01'")
    label = st.text_input(t("src_label"), key="db_label")
    if st.button(t("src_save"), key="db_save", type="primary"):
        try:
            rec = sources.add_db(parts, table, query.strip() or None, label, mapping,
                                 needs_password=bool(pwd))
        except ValueError as e:
            st.error(t("src_err_" + str(e)))
            return
        kept = True if dialect == "sqlite" else d.save_password(rec["secret"], pwd)
        log("source_add", f"db · {rec['label']}")
        df2, err2 = sources.read_source(rec)          # read it now, so the user sees the result of the save
        if df2 is not None:
            set_dataset(df2, [rec["label"]], rec.get("mapping") or None)
            st.session_state["_src_loaded"] = f"{len(df2):,}"
        else:
            st.session_state["_src_error"] = err2 or "read_error"
        if not kept:
            st.warning(t("db_no_keyring"))
        st.rerun()


def _web_db_upload() -> None:
    """Online build: a real database server is out of reach from the hosted app, so take the file itself."""
    st.subheader(t("db_upload_title"))
    st.caption(t("db_upload_help"))
    up = st.file_uploader(t("db_upload_pick"), type=["db", "sqlite", "sqlite3", "dump"], key="db_up")
    if up is None:
        return
    folder = paths.data_dir() / "db_uploads"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / paths.safe_name(up.name or "upload.db")
    target.write_bytes(up.getvalue())
    url = "sqlite:///" + str(target)
    tables, err = dbconnect.list_tables(url)
    if not tables:
        st.error(t("src_err_" + (err or "no_tables")))
        return
    table = st.selectbox(t("db_table"), tables, key="db_up_table")
    df, perr = dbconnect.preview(url, table)
    if df is None:
        st.error(t("src_err_" + (perr or "read_error")))
        return
    st.caption(t("db_preview", n=len(df)))
    st.dataframe(df, width="stretch", hide_index=True)
    if st.button(t("src_save"), key="db_up_save", type="primary"):
        # the preview is ten rows; what the user came for is the whole table, under the row cap
        whole, werr = dbconnect.run_query(url, dbconnect.table_query(url, table))
        if whole is None:
            st.error(t("src_err_" + (werr or "read_error")))
            return
        set_dataset(whole, [Path(up.name).stem], dbconnect.suggest_mapping([str(c) for c in whole.columns]) or None)
        st.session_state["_src_loaded"] = f"{len(whole):,}"
        log("source_read", f"db upload · {len(df):,}")
        st.rerun()


def page_sources():
    if webmode.is_web():
        page_title(t("nav_sources"), PAGE_ICONS.get("nav_sources", "chart"))
        st.info(t("web_local_only"))
        if require("upload"):
            _web_db_upload()
        return
    page_title(t("src_title"), PAGE_ICONS.get("src_title", "chart"))
    st.caption(t("src_intro"))
    if not require("upload"):        # reading a source loads data, so it needs the same right as an upload
        return
    rows = sources.list_sources()
    if rows:
        st.subheader(t("src_saved"))
        for rec in rows:
            c1, c2, c3, c4 = st.columns([4, 2, 1, 1], vertical_alignment="center")
            with c1:
                st.write(f"**{rec.get('label') or rec.get('path')}**")
                st.caption(t("src_kind_" + rec["kind"]) + " · " + _iso(rec.get("path", "")))
            with c2:
                if rec.get("last_read"):
                    st.caption(t("src_last", when=rec["last_read"], rows=f"{rec.get('last_rows') or 0:,}"))
                else:
                    st.caption(t("src_never"))
            if c3.button(t("src_read"), key=f"rd_{rec['id']}", type="primary", width="stretch"):
                got, df, err = sources.refresh(rec["id"])
                if df is not None:
                    set_dataset(df, [rec.get("label") or Path(rec["path"]).name], rec.get("mapping") or None)
                    st.session_state["_src_loaded"] = f"{len(df):,}"
                    log("source_read", f"{rec.get('label') or rec.get('path')} · {len(df):,}")
                    st.rerun()
                else:
                    st.session_state["_src_error"] = err or "read_error"
            if c4.button(t("src_delete"), key=f"del_src_{rec['id']}", width="stretch"):
                log("source_remove", rec.get("label") or rec.get("path", ""))
                sources.remove(rec["id"])
                st.rerun()
            w1, w2, w3 = st.columns([4, 4, 2], vertical_alignment="center")
            on = w1.checkbox(t("wk_on"), value=bool(rec.get("weekly")), key=f"wk_{rec['id']}")
            if on != bool(rec.get("weekly")):
                imports.set_weekly(rec["id"], on)
                log("weekly_on" if on else "weekly_off", rec.get("label") or rec.get("path", ""))
                st.rerun()
            if rec.get("last_import"):
                chg = rec.get("last_import_rows")
                w2.caption(t("wk_last", when=rec["last_import"], rows=f"{chg or 0:,}", chg="")
                           + ((" · " + t("wk_next", date=imports.next_due(rec))) if rec.get("weekly") else ""))
            else:
                w2.caption(t("wk_never"))
            if rec.get("last_import_file") and w3.button(t("wk_load"), key=f"wkl_{rec['id']}", width="stretch"):
                got = imports.load_copy(rec)
                if got is None:
                    st.session_state["_src_error"] = "read_error"
                else:
                    set_dataset(got, [rec.get("label") or Path(rec["path"]).name], None)
                    st.session_state["_src_loaded"] = f"{len(got):,}"
                    log("weekly_load", f"{rec.get('label') or rec.get('path')} · {len(got):,}")
                    st.rerun()
    else:
        st.caption(t("src_none_loaded") if S("raw") is not None else t("src_none"))
    if S("_src_loaded"):
        st.success(t("src_loaded", rows=S("_src_loaded")))
        st.session_state["_src_loaded"] = None
    if S("_src_error"):
        st.error(t("src_err_" + S("_src_error")))
        st.session_state["_src_error"] = None
    if rows:
        st.subheader(t("wk_title"))
        st.caption(t("wk_intro"))
        _tk = st.checkbox(t("wk_task"), value=imports.task_enabled(), key="wk_task_box")
        st.caption(t("wk_task_note"))
        if _tk != imports.task_enabled() and st.session_state.get("_wk_task_last") != _tk:
            st.session_state["_wk_task_last"] = _tk
            _res = imports.set_task(_tk)
            (st.success if _res == "ok" else st.warning)(t("wk_task_ok" if _res == "ok" else "wk_task_" + _res))
        if st.button(t("wk_now"), key="wk_now"):
            _ran = imports.run_due(trigger="manual")
            if _ran:
                st.success(t("wk_ran", n=len(_ran)))
            else:
                st.info(t("wk_none_due"))
        _lg = imports.read_log(20)
        st.markdown("**" + t("wk_log") + "**")
        if _lg:
            def _note(n):
                return t("src_err_" + n) if n and ("src_err_" + n) in i18n.STRINGS.get(lang(), {}) else (n or "")
            st.dataframe(pd.DataFrame([{t("wk_c_when"): e.get("when"), t("wk_c_source"): e.get("source"),
                                        t("wk_c_how"): t("wk_how_" + str(e.get("trigger", "manual"))) if ("wk_how_" + str(e.get("trigger"))) in i18n.STRINGS.get(lang(), {}) else e.get("trigger"),
                                        t("wk_c_status"): t("wk_ok") if e.get("status") == "ok" else t("wk_err"),
                                        t("wk_c_rows"): f"{e['rows']:,}" if isinstance(e.get("rows"), int) else "-",
                                        t("wk_c_change"): f"{e['change']:+,}" if isinstance(e.get("change"), int) else "-",
                                        t("wk_c_note"): _note(e.get("note"))} for e in _lg]),
                         width="stretch", hide_index=True)
        else:
            st.caption(t("wk_log_empty"))
    st.subheader(t("src_add"))
    kind = st.selectbox(t("src_kind"), list(sources.KINDS), format_func=lambda k: t("src_kind_" + k))
    st.caption(t("src_need_" + kind))
    if kind == "db":
        _db_source_form()
        return
    _picked = ""
    if kind == "file":
        _up = st.file_uploader(t("src_pick"), type=["csv", "xlsx", "tsv", "txt", "json", "xml", "parquet"], key="src_pick_file")
        if _up is not None:
            _inbox = paths.data_dir() / "inbox"
            _inbox.mkdir(parents=True, exist_ok=True)
            _dest = _inbox / paths.safe_name(_up.name)
            _dest.write_bytes(_up.getbuffer())
            _picked = str(_dest.resolve())
            st.caption(t("src_picked", name=_up.name))
    with st.form("add_source"):
        _ph = {"file": "\u2066C:\\Users\\you\\Downloads\\sales.csv\u2069",
               "folder": "\u2066C:\\Users\\you\\Documents\\exports\u2069",
               "sqlite": "\u2066C:\\Users\\you\\Documents\\shop.db\u2069"}.get(kind, "")
        path = st.text_input(t("src_path_" + kind), value=_picked, placeholder=_ph)
        if kind in ("sqlite", "sql"):
            query = st.text_input(t("src_query"), help=t("src_query_help" if kind == "sqlite" else "src_query_help_sql"))
        elif kind == "shopify":
            query = st.text_input(t("src_query_shopify"))
        else:
            query = ""
        label = st.text_input(t("src_label"))
        if st.form_submit_button(t("src_save"), type="primary"):
            try:
                rec = sources.add(kind, path, query or None, label)
                log("source_add", f"{rec['kind']} · {rec['label']}")
                st.success(t("src_added"))
                st.rerun()
            except ValueError as e:
                st.error(t("src_err_" + str(e)))
    with st.expander(t("src_adv")):
        for k in sources.KINDS:
            st.markdown(f"- **{t('src_kind_' + k)}**: {t('src_need_' + k)}")
        st.caption(t("src_cloud"))
    st.subheader(t("sched_title"))
    st.write(t("sched_what"))
    st.code("python scripts\\refresh.py --user default --out data\\reports --lang ar", language="bat")
    for _step in str(t("sched_steps")).splitlines():
        if _step.strip():
            st.markdown("- " + _step.strip())
    st.caption(t("sched_out"))


def _dash_frame(df: pd.DataFrame, w: dict) -> pd.DataFrame:
    """The one small table a widget draws: grouped by its dimension, measured by its value."""
    dim, val = w["dim"], w["val"]
    if w["kind"] == "trend" and "date" in df.columns:
        s = df.set_index("date")[val].resample("MS").sum().reset_index()
        return s.rename(columns={"date": "period", val: val})
    g = df.groupby(dim, dropna=False)[val].sum().reset_index()
    return g.sort_values(val, ascending=False).head(int(w.get("top", 10)))


def page_dashboards():
    page_title(t("dash_title"), PAGE_ICONS.get("dash_title", "chart"))
    st.caption(t("dash_sub"))
    if not need_data() or not _sales_only():
        return
    df, f, _ = filter_bar(frame(), "dw", compare=False)
    if df.empty:
        return
    d, r = dark(), rtl()
    user = project_user()
    widgets = dash.load(user)
    roles = autodash.guess(df)
    if not widgets:  # a file just arrived: build the ready-made dashboard without asking for anything
        widgets = autodash.build(df, roles)
        dash.save(user, widgets)
        st.caption(t("auto_note"))
    with st.expander(t("auto_roles"), expanded=False):
        st.caption(t("auto_pick"))
        rc = st.columns(4)
        allcols = [""] + list(df.columns)

        def _role(label, key, val):
            i = allcols.index(val) if val in allcols else 0
            return rc[key].selectbox(label, allcols, index=i, key=f"auto_{label}")

        r_date = _role(t("auto_role_date"), 0, roles.get("date") or "")
        r_rev = _role(t("auto_role_revenue"), 1, roles.get("revenue") or "")
        r_prod = _role(t("auto_role_product"), 2, roles.get("product") or "")
        r_city = _role(t("auto_role_city"), 3, roles.get("city") or "")
        if st.button(t("auto_rebuild"), key="auto_rebuild"):
            widgets = autodash.build(df, {"date": r_date or None, "revenue": r_rev or None,
                                          "product": r_prod or None, "city": r_city or None,
                                          "profit": roles.get("profit")})
            dash.save(user, widgets)
            st.rerun()
    dims = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c]) and c != "date"]
    nums = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if not dims or not nums:
        st.info(t("needs_data"))
        return
    with st.form("dash_add", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns([2, 2, 2, 1])
        kind = c1.selectbox(t("dash_kind"), list(dash.KINDS), format_func=lambda k: t("dash_k_" + k), key="dw_kind")
        dim = c2.selectbox(t("dash_dim"), dims, index=dims.index("product") if "product" in dims else 0,
                           format_func=col_label, key="dw_dim")
        val = c3.selectbox(t("dash_val"), nums, index=nums.index("revenue") if "revenue" in nums else 0,
                           format_func=col_label, key="dw_val")
        top = c4.number_input(t("dash_top"), 3, 30, 10, key="dw_top")
        if st.form_submit_button(t("dash_add"), width="stretch"):
            if len(widgets) >= dash.MAX_WIDGETS:
                st.warning(t("dash_full"))
            else:
                widgets.append({"kind": kind, "dim": dim, "val": val, "top": int(top), "title": ""})
                dash.save(user, widgets)
                st.rerun()
    if not widgets:
        st.info(t("dash_empty"))
        return
    st.caption(t("dash_saved"))
    for i, w in enumerate(list(widgets)):
        head, kill = st.columns([9, 1], vertical_alignment="center")
        head.markdown(f"**{t('dash_k_' + w['kind'])} — {col_label(w['dim'])} / {col_label(w['val'])}**")
        if kill.button(t("dash_del"), key=f"dw_del_{i}", width="stretch"):
            widgets.pop(i)
            dash.save(user, widgets)
            st.rerun()
        try:
            if w["kind"] == "kpi":
                kpi_card(col_label(w["val"]), M(df[w["val"]].sum()))
            elif w["kind"] == "table":
                tbl(_dash_frame(df, w), money=(w["val"],))
            elif w["kind"] == "donut":
                chart(charts.donut(_dash_frame(df, w), w["dim"], w["val"], "", d, r), f"dw_c_{i}")
            elif w["kind"] == "trend":
                tdf = _dash_frame(df, w)
                labels = [i18n.month_label(x, lang()) for x in tdf["period"]] if "period" in tdf else None
                chart(charts.trend(tdf, w["val"], "", d, r, labels=labels), f"dw_c_{i}")
            else:
                chart(charts.bars(_dash_frame(df, w), w["dim"], w["val"], "", d, r, top=int(w.get("top", 10))), f"dw_c_{i}")
        except Exception as exc:  # a saved widget must never take the page down
            st.caption(str(exc)[:80])


def backup_panel():
    """Keep a copy of everything Waznoun saved, and put it back on a new machine."""
    with st.expander(t("bk_title")):
        info = backup.summary()
        st.caption(t("bk_what", n=f"{info['files']:,}", size=f"{info['bytes'] / 1024 / 1024:.1f}"))
        st.download_button(t("bk_export"), data=backup.export_bytes(),
                           file_name=f"waznoun-backup-{time.strftime('%Y%m%d-%H%M')}.zip",
                           mime="application/zip", width="stretch")
        up = st.file_uploader(t("bk_import"), type=["zip"], key="bk_upload")
        if up is not None:
            res = backup.restore_bytes(up.getvalue())
            if res["error"] == "not_a_backup":
                st.error(t("bk_bad"))
            elif res["error"] == "newer_format":
                st.error(t("bk_newer_app"))
            else:
                st.success(t("bk_done", n=f"{len(res['restored']):,}", when=res["made_at"] or "-"))
                if res["skipped_newer"]:
                    st.warning(t("bk_skipped", names=", ".join(res["skipped_newer"][:6])))
                if res["restored"]:
                    audit.record("restore_backup", project_user(), f"{len(res['restored'])}")


def page_settings():
    page_title(t("settings_title"), PAGE_ICONS.get("settings_title", "chart"))
    c1, c2, c3 = st.columns(3)
    c1.caption(t("dark_where"))
    c2.text_input(t("currency"), key="currency", help=t("currency_help"))
    c3.markdown(f"{t('version')}: `{__version__}`")
    backup_panel()
    st.subheader(t("llm_title"))
    st.caption(t("llm_help"))
    st.toggle(t("llm_polish"), key="llm_on")
    if S("llm_on"):
        st.text_input(t("llm_url"), key="llm_url", value=S("llm_url", "https://api.openai.com/v1"))
        st.text_input(t("llm_model"), key="llm_model", value=S("llm_model", ""))
        st.text_input(t("llm_key"), key="llm_key", type="password")
        st.checkbox(t("llm_enable"), key="llm_consent")
    else:
        st.caption(t("llm_off"))
    st.subheader(t("privacy_title"))
    st.write(t("privacy_text", mb=loader.MAX_BYTES // (1024 * 1024), rows=f"{loader.MAX_ROWS:,}"))
    _fb = feedback.load()
    if _fb.get("stars"):
        st.subheader(t("rate_saved_title"))
        st.caption(t("rate_saved", stars=_fb["stars"]))
        if _fb.get("note"):
            st.caption(t("rate_saved_note", note=_fb["note"]))
        st.caption(t("rate_local"))
    st.subheader(t("saved_title"))
    if webmode.is_web():
        st.caption(t("web_no_save"))
        st.caption(t("web_privacy_line"))
    else:
        st.caption(t("src_hint"))
        st.button(t("src_title"), on_click=go, args=("sources",))
        meta = store.info(project_user())
        if not meta or meta.get("corrupt"):
            st.caption(t("saved_none"))
        else:
            st.caption(t("saved_note"))
            s1, s2, s3 = st.columns([3, 3, 1], vertical_alignment="center")
            s1.write(t("saved_rows", rows=f"{meta.get('rows', 0):,}", when=meta.get("saved_at", "-")))
            s2.caption(t("saved_local"))
            if s3.button(t("saved_delete"), key="del_project"):
                store.delete_project(project_user())
                log("saved_delete")
                st.rerun()
    if S("_save_error"):
        st.caption(t("saved_err", err=S("_save_error")))
    if st.button(t("clear_data")):
        for k in ("raw", "mapping", "frame_orig", "clean_frame", "rep_pdf", "rep_xlsx", "rep_csv", "upload_sig", "llm_key"):
            st.session_state[k] = None
        st.session_state["chat"] = []
        store.delete_project(project_user())
        log("clear_session")
        st.cache_data.clear()
        st.success(t("cleared"))
    if allowed("users") and not webmode.is_web():
        users_panel()
        st.subheader(t("audit_title"))
        st.caption(t("audit_note"))
        rows = audit.events(40)
        merged = []                              # identical events in a row become one line with a count
        for r in rows:
            if merged and all(merged[-1][0].get(k) == r.get(k) for k in ("user", "action", "detail")):
                merged[-1][1] += 1
            else:
                merged.append([r, 1])
        rows = []
        for r, n in merged[:15]:
            r = dict(r)
            if n > 1:
                r["detail"] = (str(r.get("detail", "")) + f" ×{n}").strip()
            rows.append(r)
        if rows:
            table = pd.DataFrame([{t("audit_time"): r.get("ts", ""), t("audit_user"): r.get("user", ""),
                                   t("audit_action"): _act_label(r.get("action")),
                                   t("audit_detail"): r.get("detail", "")} for r in rows])
            st.dataframe(table, width="stretch", hide_index=True)
            e1, e2 = st.columns([1, 1])
            e1.download_button(t("audit_download"), audit.as_csv(), "waznoun_audit.csv", "text/csv", width="stretch")
            if e2.button(t("audit_clear"), width="stretch"):
                audit.clear()
                st.rerun()
        else:
            st.caption(t("audit_none"))
    st.caption(t("about"))


def _compare_ctx() -> ui_compare.CompareCtx:
    """What the compare page needs from here."""
    return ui_compare.CompareCtx(st=st, t=t, page_title=page_title, need_data=need_data, frame=frame,
                                 compare=compare, M=M, P=P, iso=_iso, page_icons=PAGE_ICONS)


def page_compare():
    ui_compare.compare_page(_compare_ctx())


PAGE_FUNCS = {"home": page_home, "data": page_data, "upload": page_upload, "preview": page_preview, "cleaning": page_cleaning, "overview": page_overview,
              "sales": page_sales, "products": page_products, "customers": page_customers, "insights": page_insights,
              "compare": page_compare,
              "assistant": page_assistant, "shop": page_shop, "reports": page_reports, "sources": page_sources, "privacy": page_privacy,
              "dashboards": page_dashboards, "settings": page_settings}
NAV_KEYS = {"home": "nav_home", "data": "nav_data", "upload": "nav_upload", "preview": "nav_preview", "cleaning": "nav_cleaning", "overview": "nav_overview",
            "sales": "nav_sales", "products": "nav_products", "customers": "nav_customers", "insights": "nav_insights",
            "compare": "nav_compare",
            "assistant": "nav_assistant", "shop": "nav_shop", "reports": "nav_reports", "sources": "nav_sources",
            "settings": "nav_settings", "privacy": "nav_privacy", "dashboards": "nav_dashboards"}


def nav_groups() -> list[tuple[str, list[str]]]:
    """A short sidebar: one data entry, and only the analysis pages this file can actually support."""
    kind, conf = _kind()
    analyze = ["overview"]
    if kind == "sales" or conf < 0.5:
        analyze += ["sales", "products", "customers"]
    analyze += ["insights", "compare", "dashboards"]
    # sources stays visible online too: the hosted build cannot open a connection to a server,
    # but it can take an uploaded SQLite file, and that is the only database route it has.
    more = ["sources", "settings", "privacy"]
    return [("start", ["home", "data"]), ("analyze", analyze), ("act", ["shop", "assistant", "reports"]),
            ("more", more)]
NAV_ICONS = {p: "" for p in ("home", "data", "upload", "preview", "cleaning", "overview", "sales", "products",
                              "customers", "insights", "dashboards", "shop", "assistant", "reports", "sources",
                              "settings", "privacy")}


def _pick(g):
    v = st.session_state.get(f"nav_{g}")
    if v:
        st.session_state["nav_radio"] = v


def _brand_theme(is_dark: bool) -> None:
    """Point Streamlit's own theme at the brand tokens, so widgets, tables and charts agree.

    The page CSS is ours; this covers the parts Streamlit paints itself (data tables, inputs,
    popovers), which otherwise stay Streamlit's white or navy in the middle of a brand page.
    """
    if is_dark:
        opts = {"primaryColor": theme.DARK_BRAND, "backgroundColor": "#0B1A15",
                "secondaryBackgroundColor": "#12261E", "textColor": "#F2EEE2"}
    else:
        opts = {"primaryColor": theme.BRAND, "backgroundColor": theme.PAPER,
                "secondaryBackgroundColor": theme.CARD, "textColor": theme.INK}
    for k, v in opts.items():
        try:
            st._config.set_option(f"theme.{k}", v)
        except Exception:
            pass          # a theme that cannot be set at runtime must never break a page


def main():
    init_state()
    _brand_theme(dark())
    if not S("_open_counted"):
        # one anonymous count per device, once ever, in the background: nothing happens if it fails
        st.session_state["_open_counted"] = True
        opens.record_device(__version__)
    data_folder_banner()
    if not webmode.is_web() and not S("_wk_checked"):
        st.session_state["_wk_checked"] = True          # once per session: an import that came due while the app was closed
        try:
            _late = imports.run_due(trigger="app")
        except Exception:
            _late = []
        if _late:
            st.toast(t("wk_caught", n=len(_late)))
    st.session_state["_cur_notice_shown"] = False   # one currency notice per run, whatever tabs render
    st.session_state["_blank_cur_shown"] = False
    if not webmode.is_web() and not current_user() and accounts.has_users():
        auth_gate()
        return
    with st.sidebar:
        st.markdown('<div class="wz-logo"><img src="app/static/waznoun-lockup-white.svg" alt="Waznoun"></div>',
                    unsafe_allow_html=True)
        if frame() is not None:
            st.caption(_iso(f"{', '.join(S('file_names', []))} · {len(frame_all()):,} {t('rows')}"))
        codes = list(i18n.LANG_NAMES)
        choice = st.selectbox("lang", codes, format_func=lambda x: i18n.LANG_NAMES[x], label_visibility="collapsed",
                              index=codes.index(lang()) if lang() in codes else 0, key="lang_radio")
        st.session_state["lang"] = choice
        nav_to = st.session_state.pop("_nav_to", None)
        if nav_to in PAGES:
            st.session_state["nav_radio"] = nav_to
        if S("nav_radio") not in PAGES:
            st.session_state["nav_radio"] = S("page", "home")
        cur_lang = lang()
        cur = S("nav_radio")
        if cur in ("upload", "preview", "cleaning"):
            cur = "data"                      # those three live inside the data page now
        with st.container(key="navside"):     # hidden on a phone: the picker at the top takes over there
            for g, items in nav_groups():
                st.caption(i18n.tr(cur_lang, "grp_" + g))
                st.session_state[f"nav_{g}"] = cur if cur in items else None
                st.radio(g, items, index=None, format_func=lambda p: i18n.tr(cur_lang, NAV_KEYS[p]), key=f"nav_{g}",
                         label_visibility="collapsed", on_change=_pick, args=(g,))
        st.session_state["page"] = S("nav_radio")
        st.toggle(t("theme_dark"), key="dark")
        if accounts.has_users() and current_user():
            st.markdown("---")
            st.caption(f"{t('auth_who')}: **{current_user()}** · {t('role_' + (current_role() or 'viewer'))}")
            st.button(t("auth_signout"), on_click=_sign_out, width="stretch")
    st.markdown(theme.css(dark(), rtl(), i18n.tr(lang(), "menu_label"), t("up_drop"), t("up_browse"), t("up_limit")), unsafe_allow_html=True)
    if webmode.is_web():
        st.warning(t("web_banner"))
    mobile_nav()
    if S("page", "home") in ("home", "data"):
        restore_offer()
    if S("_restored"):
        st.success(t("restored_ok"))
        st.session_state["_restored"] = False
    PAGE_FUNCS[S("page", "home")]()


main()
