"""What the discounts cost: how much was given away, on what, and what the margin did on those rows.

The one thing this module refuses to do is subtract the discount from revenue. Some exports write revenue
before the discount and some after, and the two look identical in the file. Subtracting twice understates
every number in the app, so the discount is reported as its own figure, next to the sales it sits on, and
the comparison that does not need the assumption is used instead: the margin on discounted rows against the
margin on rows with no discount.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _live(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["cancelled"]] if "cancelled" in df else df


def summary(df: pd.DataFrame) -> dict:
    """The discount picture for the whole period.

    Keys:
      rows          rows that carry a discount above zero
      share_rows    that as a share of all rows, %
      total         the money given away
      of_sales      that as a share of the revenue it sits on, %
      margin_disc   profit / revenue on discounted rows, %
      margin_plain  profit / revenue on rows with no discount, %
      margin_gap    margin_plain - margin_disc, in points (positive means discounts sell worse)
      has_percent   True when the file gave a discount percentage rather than an amount
    """
    empty = {"rows": 0, "share_rows": float("nan"), "total": float("nan"), "of_sales": float("nan"),
             "margin_disc": float("nan"), "margin_plain": float("nan"), "margin_gap": float("nan"),
             "has_percent": False}
    if df is None or df.empty or "discount" not in df:
        return empty
    live = _live(df)
    if live.empty:
        return empty
    disc = live["discount"].fillna(0.0)
    hit = disc > 0
    total = float(disc[hit].sum())
    rev = float(live.loc[hit, "revenue"].sum()) if "revenue" in live else float("nan")   # the sales the discount sits on
    out = dict(empty)
    out["rows"] = int(hit.sum())
    out["share_rows"] = float(hit.mean() * 100) if len(live) else float("nan")
    out["total"] = total
    out["of_sales"] = (total / rev * 100) if rev and not np.isnan(rev) else float("nan")
    out["has_percent"] = "discount_pct" in live.columns
    if "profit" in live and "revenue" in live:
        def margin(part):
            part = part[part["profit"].notna()]     # no cost means no margin, not a zero margin
            r = float(part["revenue"].sum())
            p = float(part["profit"].sum())
            return (p / r * 100) if r else float("nan")
        out["margin_disc"] = margin(live[hit])
        out["margin_plain"] = margin(live[~hit])
        if not np.isnan(out["margin_disc"]) and not np.isnan(out["margin_plain"]):
            out["margin_gap"] = out["margin_plain"] - out["margin_disc"]
    return out


def by_product(df: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    """Products ranked by the money given away on them. Columns: product, discount, revenue, share, profit, margin."""
    cols = ["product", "discount", "revenue", "share", "profit", "margin"]
    if df is None or df.empty or "discount" not in df or "product" not in df:
        return pd.DataFrame(columns=cols)
    live = _live(df)
    live = live[live["discount"].fillna(0) > 0]
    if live.empty:
        return pd.DataFrame(columns=cols)
    g = live.groupby("product")
    t = pd.DataFrame({
        "discount": g["discount"].sum(),
        "revenue": g["revenue"].sum() if "revenue" in live else np.nan,
    })
    if "profit" in live and live["profit"].notna().any():
        t["profit"] = g["profit"].sum()
        t["margin"] = np.where(t["revenue"] > 0, t["profit"] / t["revenue"] * 100, np.nan)
    else:
        t["profit"] = np.nan
        t["margin"] = np.nan
    total = float(t["discount"].sum())
    t["share"] = (t["discount"] / total * 100) if total else np.nan
    t = t.reset_index()
    return t.sort_values("discount", ascending=False).head(limit).reset_index(drop=True)


def rows_at_risk(df: pd.DataFrame, min_share: float = 20.0, limit: int = 20) -> pd.DataFrame:
    """Rows where a discount above `min_share`% of the sale still left no profit: the ones to look at.

    Columns: product, customer, date, revenue, discount, discount_share, profit.
    """
    cols = ["product", "customer", "date", "revenue", "discount", "discount_share", "profit"]
    if df is None or df.empty or "discount" not in df or "revenue" not in df:
        return pd.DataFrame(columns=cols)
    live = _live(df).copy()
    live = live[live["revenue"] > 0]
    live["discount_share"] = live["discount"].fillna(0) / live["revenue"] * 100
    pick = live[live["discount_share"] >= min_share]
    if "profit" not in pick.columns or not pick["profit"].notna().any():
        # no profit column (or no value in it): we cannot say a discount left no profit, so we say nothing
        return pd.DataFrame(columns=cols)
    pick = pick[pick["profit"].notna() & (pick["profit"] <= 0)]   # an unknown profit is not a loss
    out = pick[[c for c in cols if c in pick.columns]].copy()
    for c in cols:
        if c not in out.columns:
            out[c] = np.nan
    return out.sort_values("discount", ascending=False).head(limit).reset_index(drop=True)[cols]
