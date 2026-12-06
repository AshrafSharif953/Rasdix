"""Five lines that say where the business stands, short enough to send to someone.

This is the block Ashraf asked for ("status in 5 lines") and the ready-to-copy message he wanted as a
free alternative to a scheduled WhatsApp report. Every figure comes from `metrics.kpis`, the same
function the KPI cards use, so the block cannot disagree with the page above it: cancelled orders stay
out of revenue, and an order with several line items is still one order. A line that cannot be
computed says so instead of printing a dash or a made-up figure.
"""
from __future__ import annotations

import pandas as pd

from waznoun import i18n
from waznoun import metrics as mt


def _money(v, currency: str, lang: str) -> str:
    if v is None or v != v:
        return "-"
    return i18n.fmt_money(float(v), currency, lang)


def _pct(v, lang: str) -> str:
    if v is None or v != v:
        return "-"
    return i18n.fmt_pct(float(v), 1, lang)


def _repeat_share(df: pd.DataFrame) -> float:
    """The share of customers who ordered more than once. Counts orders, not rows: one order with
    three line items is still one purchase."""
    if "customer" not in df or df["customer"].isna().all():
        return float("nan")
    live = df[~df["cancelled"]] if "cancelled" in df else df
    live = live.dropna(subset=["customer"])
    if live.empty:
        return float("nan")
    if "order_id" in live and live["order_id"].notna().any():
        per_customer = live.groupby("customer")["order_id"].nunique()
    else:
        per_customer = live.groupby("customer").size()
    buyers = len(per_customer)
    if not buyers:
        return float("nan")
    return float((per_customer > 1).sum()) / buyers * 100


def status_lines(df: pd.DataFrame, lang: str = "ar", currency: str = "",
                 prev: pd.DataFrame | None = None, issues: int | None = None) -> list[str]:
    """Exactly five lines: revenue, profit, orders, the best seller, and the customers."""
    t = lambda key, **kw: i18n.tr(lang, key, **kw)
    if df is None or len(df) == 0:
        return []
    k = mt.kpis(df)
    rev = k.get("revenue", float("nan"))

    # 1. what came in, and how that compares with the period before it
    if rev != rev:
        line = t("st_no_revenue")
    else:
        line = t("st_rev", rev=_money(rev, currency, lang))
        before = None
        if prev is not None and len(prev):
            before = mt.kpis(prev).get("revenue", float("nan"))
        if before is None or before != before:
            line += t("st_vs_none")
        elif before > 0:
            grew = (rev - before) / abs(before) * 100
            if abs(grew) < 0.05:
                line += t("st_vs_flat")
            elif grew > 0:
                line += t("st_vs_up", pct=_pct(grew, lang))
            else:
                line += t("st_vs_down", pct=_pct(abs(grew), lang))
        elif rev > 0:
            line += t("st_vs_zero")       # a period with no revenue at all cannot be a percentage
        else:
            line += t("st_vs_none")
    lines = [line.strip()]

    # 2. what was left after cost
    profit = k.get("profit", float("nan"))
    if profit != profit:
        lines.append(t("st_no_profit").strip())
    else:
        lines.append(t("st_profit", profit=_money(profit, currency, lang),
                       margin=_pct(k.get("margin", float("nan")), lang)).strip())

    # 3. how many orders, and what an average one is worth
    orders = k.get("orders", 0)
    lines.append(t("st_orders", orders=f"{int(orders):,}", aov=_money(k.get("aov", float("nan")), currency, lang)).strip())

    # 4. the product that brings in the most, and a word about the ones that lose money
    by_product = mt.by_dimension(df, "product")
    line = ""
    if len(by_product):
        name = str(by_product["product"].iloc[0]).strip()
        if name and name.lower() not in ("nan", "none", "<na>"):
            line = t("st_top", name="\u2068" + name + "\u2069", rev=_money(float(by_product["revenue"].iloc[0]), currency, lang))
        if "profit" in by_product:
            losing = int((by_product["profit"] < 0).sum())
            if losing:
                line += t("st_losing", n=f"{losing:,}")
    lines.append(line.strip() or t("st_no_products").strip())

    # 5. who bought, and whether the file itself needs work before the numbers can be trusted
    line = ""
    buyers = k.get("customers")
    if buyers:
        line = t("st_customers", n=f"{int(buyers):,}", pct=_pct(_repeat_share(df), lang))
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
