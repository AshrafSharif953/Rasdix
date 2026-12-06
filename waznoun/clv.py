"""What a customer is worth over time: the money they bring, how often, and the next twelve months.

The projection is deliberately plain: average order value times the rate the customer has been buying
at, extended over a horizon. It is an estimate, it says so on the page, and a customer with a single
order is projected from that one order only when the file covers enough time to say anything at all.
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
    out["orders"] = g["order_id"].nunique() if "order_id" in live.columns and live["order_id"].notna().any() else g.size()
    out["avg_order"] = np.where(out["orders"] > 0, out["revenue"] / out["orders"], np.nan)
    if "date" in live.columns and live["date"].notna().any():
        out["first"] = g["date"].min()
        out["last"] = g["date"].max()
        span_days = (out["last"] - out["first"]).dt.days.clip(lower=0)
        # a customer whose orders all landed on one day has not shown a buying rhythm yet
        out["months_active"] = (span_days / 30.44).where(span_days > 0, np.nan)
        out["orders_per_month"] = out["orders"] / out["months_active"]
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
    empty = {"customers": 0, "mean_clv": float("nan"), "median_clv": float("nan"),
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
    out["has_estimate"] = True
    return out
