"""The words a page puts on a column, a cleaning step or a number.

These used to live inside app.py, where every one of them read the session for the language. They take
the language (and the currency, for money) as an argument instead, so the wording can be tested without
a running page. app.py keeps one-line wrappers with the same names it always used.
"""
from __future__ import annotations

from . import i18n

COL_ALIAS = {"hour": "c_hour", "price": "c_price", "cost": "c_cost", "status": "c_status",
             "customer_id": "c_customer_id", "order_time": "c_order_time", "unit_price": "c_price",
             "unit_cost": "c_cost", "total": "c_revenue", "amount": "c_revenue",
             "order_id": "c_order_id", "id": "c_order_id"}

STEP_KEYS = {"trim_text": "fix_trim", "drop_duplicates": "fix_dups", "drop_missing_dates": "fix_dates",
             "drop_missing_revenue": "fix_norev", "fix_negative": "fix_neg_abs", "unify_names": "fix_names",
             "fill_missing_text": "fix_fill", "kept_returns": "fix_kept", "outlier": "out_title",
             "names": "names_step"}

_MARKS = ("\u2066", "\u2067", "\u2068", "\u2069")


def iso(x) -> str:
    """Wrap a run of Latin text so an Arabic line keeps it the right way round."""
    x = str(x)
    if any(c in x for c in _MARKS):
        return x
    return "\u2066" + x + "\u2069"


def money(v, currency: str, lang: str) -> str:
    return i18n.fmt_money(v, currency, lang)


def pct(v, lang: str) -> str:
    """Percentages need the interface language too, or the sign and the % swap places in Arabic."""
    return i18n.fmt_pct(v, lang=lang)


def col_label(col: str, lang: str) -> str:
    """A column name as the reader knows it, falling back to the file's own header."""
    key = COL_ALIAS.get(col, f"c_{col}")
    if key in i18n.EN:
        return i18n.tr(lang, key)
    return str(col).replace("_", " ")


def step_label(name: str, lang: str) -> str:
    key = STEP_KEYS.get(name)
    return i18n.tr(lang, key) if key else str(name)


def col_label_field(col: str, lang: str) -> str:
    key = "f_" + str(col)
    return i18n.tr(lang, key) if key in i18n.STRINGS.get(lang, {}) else str(col)


def change_rows(log: list, lang: str) -> list:
    """Turn the cleaning log into rows anyone can read: what was done, to which column, on how many rows."""
    rows = []
    for line in log or []:
        parts = str(line).split(":")
        name = parts[0]
        n = parts[-1] if parts[-1].isdigit() else ""
        col = parts[1] if len(parts) > 2 and not parts[1].isdigit() else ""
        act = parts[2] if name == "outlier" and len(parts) > 3 else ""
        label = i18n.tr(lang, "out_" + act) if act in ("clip", "median", "drop", "keep") else step_label(name, lang)
        rows.append({i18n.tr(lang, "changed_step"): label,
                     i18n.tr(lang, "out_col"): col_label_field(col, lang) if col else "-",
                     i18n.tr(lang, "changed_count"): f"{int(n):,}" if n else ""})
    return rows


def return_note(df, lang: str, col: str) -> str:
    """How many rows had their amount turned round because the status says returned, or an empty string.

    One function for both places that say it - the report line and the page - so both use the same rule
    and the same wording. The count itself follows the frame it is given, which is what each of them is
    looking at.
    """
    if df is None or col not in getattr(df, "columns", []):
        return ""
    n = int(df[col].fillna(False).sum())
    return i18n.tr(lang, "rep_return_fixed", n=f"{n:,}") if n else ""
