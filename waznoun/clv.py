"""What a customer is worth over time: the money they bring, how often, and the next twelve months.

The projection is deliberately plain: average order value times the rate the customer has been buying
at, extended over a horizon. The rate counts the gaps actually seen (two orders are one interval), over
the window from the customer's first order to the end of the file, so a customer who stopped buying is not
projected as if they were still buying. A single order shows no rhythm, so it gets no estimate at all.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COLS = ["customer", "orders", "revenue", "avg_order", "first", "last", "months_active",
        "orders_per_month", "clv_12m"]


def _live(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["cancelled"]] if "cancelled" in df else df


def clv_table(df: pd.DataFrame, horizon_months: int = 12) -> pd.DataFrame:
    """One row per customer: what they spent, how often they came back, and the next-12-month estimate."""
    if df is None or df.empty or "customer" not in df.columns or "revenue" not in df.columns:
        return pd.DataFrame(columns=COLS)
    live = _live(df)
    live = live[live["customer"].notna() & live["revenue"].notna()]
    if live.empty:
        return pd.DataFrame(columns=COLS)
    g = live.groupby("customer")
    out = pd.DataFrame({"revenue": g["revenue"].sum()})
    if "order_id" in live.columns and live["order_id"].notna().any():
        known = g["order_id"].nunique()                                  # a row with no id is still an order
        missing = live[live["order_id"].isna()].groupby("customer").size()
        out["orders"] = known.add(missing, fill_value=0).astype(int)
    else:
        out["orders"] = g.size()
    out["avg_order"] = np.where(out["orders"] > 0, out["revenue"] / out["orders"], np.nan)
    if "date" in live.columns and live["date"].notna().any():
        out["first"] = g["date"].min()
        out["last"] = g["date"].max()
        # the window we actually watched: from their first order to the end of the file, so a customer
        # who stopped buying a year ago is not projected as if they were still buying
        file_end = live["date"].max()
        seen_days = (file_end - out["first"]).dt.days.clip(lower=0)
        out["months_active"] = (seen_days / 30.44).where(seen_days > 0, np.nan)
        # two orders are one interval between them, not two: the rate counts the gaps it saw
        intervals = (out["orders"] - 1).where(out["orders"] >= 2, np.nan)
        out["orders_per_month"] = intervals / out["months_active"]
        out["clv_12m"] = out["avg_order"] * out["orders_per_month"] * horizon_months
    else:
        out["first"] = pd.NaT
        out["last"] = pd.NaT
        out["months_active"] = np.nan
        out["orders_per_month"] = np.nan
        out["clv_12m"] = np.nan
    out = out.reset_index()
    return out.sort_values("revenue", ascending=False).reset_index(drop=True)[COLS]


def summary(table: pd.DataFrame) -> dict:
    """The few numbers worth a card: how many customers, the typical value, and how top-heavy the base is.

    Keys: customers, mean_clv, median_clv, top10_share, has_estimate.
    """
    empty = {"customers": 0, "with_estimate": 0, "mean_clv": float("nan"), "median_clv": float("nan"),
             "top10_share": float("nan"), "has_estimate": False}
    if table is None or table.empty:
        return empty
    est = table[table["clv_12m"].notna()] if "clv_12m" in table.columns else pd.DataFrame()
    out = dict(empty)
    out["customers"] = int(len(table))
    if est.empty:
        return out
    values = est["clv_12m"].astype(float)
    out["mean_clv"] = float(values.mean())
    out["median_clv"] = float(values.median())
    top = max(int(np.ceil(len(values) * 0.1)), 1)
    total = float(values.sum())
    out["top10_share"] = float(values.nlargest(top).sum() / total * 100) if total else float("nan")
    out["with_estimate"] = int(len(est))     # the average covers these customers, not all of them
    out["has_estimate"] = True
    return out
