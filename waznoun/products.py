"""Product intelligence."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .metrics import by_dimension


def product_table(df: pd.DataFrame) -> pd.DataFrame:
    t = by_dimension(df, "product")
    if t.empty:
        return t
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "price" in live:
        t = t.merge(live.groupby("product")["price"].mean().rename("avg_price").reset_index(), on="product", how="left")
    if "cost" in live and "quantity" in live:
        unit = (live.groupby("product")["cost"].sum() / live.groupby("product")["quantity"].sum()).rename("avg_unit_cost")
        t = t.merge(unit.reset_index(), on="product", how="left")
    return t


def low_margin(t: pd.DataFrame, threshold: float = 10.0) -> pd.DataFrame:
    if t.empty or "margin_pct" not in t:
        return pd.DataFrame()
    return t[t["margin_pct"] < threshold].sort_values("margin_pct")


def losing_money(t: pd.DataFrame) -> pd.DataFrame:
    if t.empty or "profit" not in t:
        return pd.DataFrame()
    return t[t["profit"] < 0].sort_values("profit")


def declining(df: pd.DataFrame, min_drop_pct: float = 15.0) -> pd.DataFrame:
    """Compare the last third of the date range with the third before it."""
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "product" not in live or "date" not in live or live["date"].dropna().empty:
        return pd.DataFrame()
    lo, hi = live["date"].min(), live["date"].max()
    span = (hi - lo).days
    if span < 14:
        return pd.DataFrame()
    third = pd.Timedelta(days=span / 3)
    recent = live[live["date"] > hi - third].groupby("product")["revenue"].sum()
    before = live[(live["date"] > hi - 2 * third) & (live["date"] <= hi - third)].groupby("product")["revenue"].sum()
    comp = pd.concat([before.rename("before"), recent.rename("recent")], axis=1).fillna(0)
    comp = comp[comp["before"] > 0]
    comp["change_pct"] = (comp["recent"] - comp["before"]) / comp["before"] * 100
    out = comp[comp["change_pct"] <= -min_drop_pct].sort_values("change_pct")
    return out.reset_index()


def products_to_review(df: pd.DataFrame) -> pd.DataFrame:
    """Union of the problem lists with the reason for each product."""
    t = product_table(df)
    rows = []
    if t.empty:
        return pd.DataFrame(columns=["product", "reason"])
    for _, r in losing_money(t).iterrows():
        rows.append({"product": r["product"], "reason": "losing_money", "value": float(r["profit"])})
    for _, r in low_margin(t).iterrows():
        if r["profit"] >= 0:
            rows.append({"product": r["product"], "reason": "low_margin", "value": float(r["margin_pct"])})
    for _, r in declining(df).iterrows():
        rows.append({"product": r["product"], "reason": "declining", "value": float(r["change_pct"])})
    return pd.DataFrame(rows)


def compare(df: pd.DataFrame, dim: str, a: str, b: str) -> pd.DataFrame:
    t = by_dimension(df, dim)
    return t[t[dim].isin([a, b])] if not t.empty else t


def abc_classes(t: pd.DataFrame) -> pd.DataFrame:
    """Pareto classes by cumulative revenue share: A = first 80 percent, B = next 15, C = rest."""
    if t.empty:
        return t
    s = t.sort_values("revenue", ascending=False).copy()
    total = s["revenue"].sum()
    s["cum_share"] = s["revenue"].cumsum() / total * 100 if total else 0
    s["abc"] = np.where(s["cum_share"] - s["revenue"] / total * 100 < 80, "A",
                        np.where(s["cum_share"] - s["revenue"] / total * 100 < 95, "B", "C")) if total else "C"
    return s


def stalled(df: pd.DataFrame, months: int = 2) -> pd.DataFrame:
    """Products that used to sell and then stopped: nothing in the last N months, real revenue before that.

    Columns: product, last_month (Period), avg_rev (their monthly revenue before they stopped). Biggest first.
    """
    if df is None or df.empty or "product" not in df or "date" not in df:
        return pd.DataFrame()
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if live.empty:
        return pd.DataFrame()
    live = live.assign(_m=live["date"].dt.to_period("M"))
    ms = sorted(live["_m"].unique())
    if len(ms) < months + 2:
        return pd.DataFrame()
    recent, earlier = ms[-months:], ms[:-months]
    rec = live[live["_m"].isin(recent)].groupby("product")["revenue"].sum()
    old = live[live["_m"].isin(earlier)].groupby("product")["revenue"].sum()
    last = live[live["_m"].isin(earlier)].groupby("product")["_m"].max()
    rows = [{"product": p, "last_month": last[p], "avg_rev": float(old[p]) / len(earlier)}
            for p in old.index if float(old[p]) > 0 and float(rec.get(p, 0.0)) <= 0]
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("avg_rev", ascending=False).reset_index(drop=True)
