"""Core KPIs, trends and growth."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _sum(df, c):
    return float(df[c].sum()) if c in df else float("nan")


def kpis(df: pd.DataFrame) -> dict:
    """KPIs for a frame. Cancelled orders are excluded from revenue/profit and counted for the cancellation rate."""
    out: dict = {}
    live = df[~df["cancelled"]] if "cancelled" in df else df
    out["revenue"] = _sum(live, "revenue") if "revenue" in live else float("nan")
    out["profit"] = _sum(live, "profit") if "profit" in live and live["profit"].notna().any() else float("nan")
    if "order_id" in live and live["order_id"].notna().any():
        out["orders"] = int(live["order_id"].nunique())
        all_orders = int(df["order_id"].nunique())
        canc = int(df.loc[df["cancelled"], "order_id"].nunique()) if "cancelled" in df else 0
    else:
        out["orders"] = int(len(live))
        all_orders = int(len(df))
        canc = int(df["cancelled"].sum()) if "cancelled" in df else 0
    out["aov"] = out["revenue"] / out["orders"] if out["orders"] else float("nan")
    out["margin"] = out["profit"] / out["revenue"] * 100 if out["revenue"] and not np.isnan(out["profit"]) else float("nan")
    out["customers"] = int(live["customer"].nunique()) if "customer" in live and live["customer"].notna().any() else None
    out["cancel_rate"] = canc / all_orders * 100 if all_orders and "status" in df else float("nan")
    out["units"] = float(live["quantity"].sum()) if "quantity" in live else float("nan")
    return out


def growth(cur: float, prev: float) -> float:
    if prev is None or np.isnan(prev) or prev == 0 or cur is None or np.isnan(cur):
        return float("nan")
    return (cur - prev) / abs(prev) * 100


def kpi_deltas(cur: dict, prev: dict | None) -> dict:
    if not prev:
        return {}
    return {k: growth(cur.get(k), prev.get(k)) for k in ("revenue", "profit", "orders", "aov", "customers")
            if cur.get(k) is not None and prev.get(k) is not None}


def time_series(df: pd.DataFrame, freq: str = "D", value: str = "revenue", trim: bool = False) -> pd.DataFrame:
    """Resampled totals. trim=True drops a trailing period the data does not fully cover, so charts do not show a fake crash."""
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "date" not in live or value not in live or live.empty:
        return pd.DataFrame(columns=["period", value])
    s = live.set_index("date")[value].resample(freq).sum()
    out = s.rename(value).reset_index().rename(columns={"date": "period"})
    if trim and len(out) >= 4 and freq != "D":
        last = out["period"].iloc[-1]
        end = last if freq.startswith("W") else last + pd.offsets.MonthBegin(1) - pd.Timedelta(days=1)
        if live["date"].max().normalize() < end.normalize():
            out = out.iloc[:-1]
    return out


def pick_freq(df: pd.DataFrame) -> str:
    if "date" not in df or df["date"].dropna().empty:
        return "D"
    span = (df["date"].max() - df["date"].min()).days
    return "D" if span <= 62 else ("W" if span <= 400 else "MS")


def by_dimension(df: pd.DataFrame, dim: str) -> pd.DataFrame:
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if dim not in live or "revenue" not in live:
        return pd.DataFrame()
    agg = {"revenue": "sum"}
    if "profit" in live and live["profit"].notna().any():
        agg["profit"] = "sum"
    if "quantity" in live:
        agg["quantity"] = "sum"
    g = live.groupby(dim, dropna=True).agg(agg)
    g["orders"] = live.groupby(dim)["order_id"].nunique() if "order_id" in live and live["order_id"].notna().any() else live.groupby(dim).size()
    if "profit" in g:
        g["margin_pct"] = np.where(g["revenue"] != 0, g["profit"] / g["revenue"] * 100, np.nan)
    return g.sort_values("revenue", ascending=False).reset_index()


def weekday_pattern(df: pd.DataFrame) -> pd.DataFrame:
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "date" not in live or live.empty:
        return pd.DataFrame()
    d = live.assign(weekday=live["date"].dt.day_of_week).groupby("weekday")["revenue"].sum().reindex(range(7), fill_value=0)
    return d.reset_index()


def cancellation_by(df: pd.DataFrame, dim: str) -> pd.DataFrame:
    if "cancelled" not in df or dim not in df:
        return pd.DataFrame()
    g = df.groupby(dim)["cancelled"].agg(["sum", "count"])
    g["rate"] = g["sum"] / g["count"] * 100
    return g.sort_values("rate", ascending=False).reset_index()
