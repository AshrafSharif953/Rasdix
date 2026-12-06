"""Sales channel and salesperson performance: two columns a company export usually carries.

Both answer the same question with a different cut of the file ("which channel brings the money",
"which seller brings the money"), so they share one table builder. A file without the column simply
gets no table: nothing here is guessed, and no number is derived from a column that is not there.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COLS = ["name", "revenue", "profit", "margin_pct", "orders", "aov", "share"]


def _live(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["cancelled"]] if "cancelled" in df else df


def _table(df: pd.DataFrame, dim: str) -> pd.DataFrame:
    if df is None or df.empty or dim not in df.columns or "revenue" not in df.columns:
        return pd.DataFrame(columns=COLS)
    live = _live(df)
    live = live[live[dim].notna()]
    if live.empty:
        return pd.DataFrame(columns=COLS)
    g = live.groupby(dim)
    out = pd.DataFrame({"revenue": g["revenue"].sum()})
    if "order_id" in live.columns and live["order_id"].notna().any():
        # a row with no order id is still a sale: it counts as one order, not as none
        known = g["order_id"].nunique()
        missing = live[live["order_id"].isna()].groupby(dim).size()
        out["orders"] = known.add(missing, fill_value=0).astype(int)
    else:
        out["orders"] = g.size()
    out["aov"] = np.where(out["orders"] > 0, out["revenue"] / out["orders"], np.nan)
    if "profit" in live.columns and live["profit"].notna().any():
        out["profit"] = g["profit"].sum(min_count=1)     # an all-blank group has no profit, not zero profit
        # margin over the rows that actually have a cost: a row with no cost has no margin
        known = live[live["profit"].notna()].groupby(dim)["revenue"].sum().reindex(out.index)
        out["margin_pct"] = np.where(known > 0, out["profit"] / known * 100, np.nan)
    else:
        out["profit"] = np.nan
        out["margin_pct"] = np.nan
    total = float(out["revenue"].sum())
    out["share"] = (out["revenue"] / total * 100) if total else np.nan
    out = out.reset_index().rename(columns={dim: "name"})
    return out.sort_values("revenue", ascending=False).reset_index(drop=True)[COLS]


def channel_table(df: pd.DataFrame) -> pd.DataFrame:
    """Revenue, profit, margin, orders, average order and share, per sales channel."""
    return _table(df, "channel")


def salesperson_table(df: pd.DataFrame) -> pd.DataFrame:
    """Revenue, profit, margin, orders, average order and share, per salesperson."""
    return _table(df, "salesperson")


def margin_coverage(df: pd.DataFrame, dim: str) -> float:
    """The share of this dimension's revenue whose rows carry a cost, in percent.

    The margin in the table is profit over the revenue that has a cost, so it is not profit over the whole
    row's revenue. A manager checking the arithmetic needs to know that, or the three numbers look wrong.
    """
    if df is None or df.empty or dim not in df.columns or "revenue" not in df.columns or "profit" not in df.columns:
        return float("nan")
    live = _live(df)
    live = live[live[dim].notna()]
    total = float(live["revenue"].sum())
    if not total:
        return float("nan")
    return float(live.loc[live["profit"].notna(), "revenue"].sum()) / total * 100


def coverage(df: pd.DataFrame, dim: str) -> float:
    """The share of revenue, in percent, whose row actually carries this column.

    A table that leaves rows out must say so: a manager reading "online 40%" needs to know whether the
    missing 60% is another channel or nothing at all.
    """
    if df is None or df.empty or dim not in df.columns or "revenue" not in df.columns:
        return float("nan")
    live = _live(df)
    total = float(live["revenue"].sum())
    if not total:
        return float("nan")
    return float(live.loc[live[dim].notna(), "revenue"].sum()) / total * 100
