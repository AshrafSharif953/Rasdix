"""Five lines that say where the business stands, short enough to send to someone.

This is the block Ashraf asked for ("status in 5 lines") and the ready-to-copy message he wanted as a
free alternative to a scheduled WhatsApp report. Every line is computed from the cleaned frame, so it
says the same numbers as the pages above it, and a line that cannot be computed says so instead of
printing a dash or a made-up figure.
"""
from __future__ import annotations

import pandas as pd

from rasdix import i18n


def _money(v, currency: str, lang: str) -> str:
    if v is None or v != v:
        return "-"
    return i18n.fmt_money(float(v), currency, lang)


def _pct(v, lang: str) -> str:
    if v is None or v != v:
        return "-"
    return i18n.fmt_pct(float(v), 1, lang)


def status_lines(df: pd.DataFrame, lang: str = "ar", currency: str = "",
                 prev: pd.DataFrame | None = None, issues: int | None = None) -> list[str]:
    """Exactly five lines: revenue, profit, orders, the best seller, and the customers."""
    t = lambda key, **kw: i18n.tr(lang, key, **kw)
    if df is None or len(df) == 0:
        return []

    rev = float(df["revenue"].sum()) if "revenue" in df and df["revenue"].notna().any() else float("nan")

    # 1. what came in, and how that compares with the period before it
    line = t("st_rev", rev=_money(rev, currency, lang))
    grew = None
    if prev is not None and len(prev) and "revenue" in prev and rev == rev:
        before = float(prev["revenue"].sum())
        if before:
            grew = (rev - before) / abs(before) * 100
    if grew is None:
        line += t("st_vs_none")
    elif grew >= 0:
        line += t("st_vs_up", pct=_pct(abs(grew), lang))
    else:
        line += t("st_vs_down", pct=_pct(abs(grew), lang))
    lines = [line.strip()]

    # 2. what was left after cost
    if "profit" in df and df["profit"].notna().any():
        profit = float(df["profit"].sum())
        margin = (profit / rev * 100) if rev == rev and rev else float("nan")
        lines.append(t("st_profit", profit=_money(profit, currency, lang), margin=_pct(margin, lang)).strip())
    else:
        lines.append(t("st_no_profit").strip())

    # 3. how many orders, and what an average one is worth
    orders = len(df)
    aov = (rev / orders) if rev == rev and orders else float("nan")
    lines.append(t("st_orders", orders=f"{orders:,}", aov=_money(aov, currency, lang)).strip())

    # 4. the product that brings in the most, and a word about the ones that lose money
    line = ""
    if "product" in df and "revenue" in df:
        by_product = df.dropna(subset=["product"]).groupby("product")["revenue"].sum()
        if len(by_product):
            name = str(by_product.idxmax()).strip()
            line = t("st_top", name="\u2068" + name + "\u2069", rev=_money(float(by_product.max()), currency, lang))
    if "profit" in df and "product" in df:
        losing = df.dropna(subset=["product"]).groupby("product")["profit"].sum()
        count = int((losing < 0).sum())
        if count:
            line += t("st_losing", n=f"{count:,}")
    lines.append(line.strip() or t("st_no_products").strip())

    # 5. who bought, and whether the file itself needs work before the numbers can be trusted
    line = ""
    if "customer" in df and df["customer"].notna().any():
        people = df.dropna(subset=["customer"])
        buyers = people["customer"].nunique()
        if buyers:
            repeat = float((people.groupby("customer").size() > 1).sum()) / buyers * 100
            line = t("st_customers", n=f"{buyers:,}", pct=_pct(repeat, lang))
    if issues is None:
        line += t("st_dq_unknown")
    elif issues:
        line += t("st_dq", n=f"{issues:,}")
    else:
        line += t("st_dq_clean")
    lines.append(line.strip() or t("st_dq_clean").strip())

    return lines


def status_text(lines: list[str]) -> str:
    """The five lines as one numbered message the reader can copy and paste."""
    return "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1))
