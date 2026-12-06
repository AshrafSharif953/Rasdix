"""Anomaly detection with plain-language reasons. Statistical methods only, no black boxes."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Anomaly:
    kind: str            # translation key
    when: pd.Timestamp | None
    subject: str
    value: float
    expected: float
    score: float         # robust z-score or ratio
    impact: float        # revenue difference vs expected (signed)
    severity: str        # high / medium / low


def _robust_z(x: pd.Series) -> pd.Series:
    med = x.median()
    mad = (x - med).abs().median()
    scale = 1.4826 * mad if mad > 0 else x.std(ddof=0)
    if not scale or np.isnan(scale):
        return pd.Series(0.0, index=x.index)
    return (x - med) / scale


def _sev(z: float) -> str:
    z = abs(z)
    return "high" if z >= 5 else ("medium" if z >= 3.5 else "low")


def daily_revenue_anomalies(df: pd.DataFrame, z_cut: float = 3.0) -> list[Anomaly]:
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "date" not in live or live.empty:
        return []
    d = live.set_index("date")["revenue"].resample("D").sum()
    if len(d) < 14:
        return []
    # compare against the same weekday's local level to avoid flagging normal weekly seasonality
    dow = d.groupby(d.index.day_of_week).transform("median")
    ratio = (d / dow.replace(0, np.nan)).fillna(1.0)
    base = ratio.rolling(28, center=True, min_periods=7).median().fillna(1.0)
    resid = ratio - base
    z = _robust_z(resid)
    out = []
    for ts, zv in z.items():
        if abs(zv) >= z_cut:
            exp = float(dow[ts] * base[ts])
            val = float(d[ts])
            kind = "sales_spike" if zv > 0 else "sales_drop"
            out.append(Anomaly(kind, ts, "revenue", val, exp, float(zv), val - exp, _sev(zv)))
    # multi-day runs: a 5-day stretch that is low (or high) together matters even if no single day crosses the cut
    z5 = _robust_z(resid.rolling(5).mean())
    last_end = None
    for ts, zv in z5.items():
        if abs(zv) >= z_cut + 0.5 and (last_end is None or (ts - last_end).days > 5):
            win = d[ts - pd.Timedelta(days=4): ts]
            exp = float((dow * base)[win.index].sum())
            val = float(win.sum())
            if any(abs((o.when - win.index[0]).days) <= 6 for o in out if o.when is not None and o.kind in ("sales_drop", "sales_spike")):
                last_end = ts
                continue
            out.append(Anomaly("sales_drop" if zv < 0 else "sales_spike", win.index[0], "revenue_5d", val, exp, float(zv), val - exp, _sev(zv)))
            last_end = ts
    return out


def cancellation_anomalies(df: pd.DataFrame, z_cut: float = 3.0) -> list[Anomaly]:
    if "cancelled" not in df or "date" not in df or "status" not in df:
        return []
    w = df.set_index("date")["cancelled"].resample("W").agg(["mean", "count"])
    w = w[w["count"] >= 10]
    if len(w) < 6:
        return []
    z = _robust_z(w["mean"])
    out = []
    for ts, zv in z.items():
        if zv >= z_cut and w.loc[ts, "mean"] > 0.05:
            med = float(w["mean"].median())
            out.append(Anomaly("cancel_spike", ts, "cancel_rate", float(w.loc[ts, "mean"] * 100), med * 100, float(zv), 0.0, _sev(zv)))
    return out


def order_value_outliers(df: pd.DataFrame, k: float = 3.0, limit: int = 10) -> list[Anomaly]:
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "revenue" not in live or len(live) < 30:
        return []
    key = "order_id" if "order_id" in live and live["order_id"].notna().any() else None
    ov = live.groupby(key)["revenue"].sum() if key else live["revenue"]
    q1, q3 = ov.quantile(0.25), ov.quantile(0.75)
    iqr = q3 - q1
    hi = q3 + k * iqr
    out = []
    big = ov[ov > hi].sort_values(ascending=False).head(limit)
    med = float(ov.median())
    for idx, v in big.items():
        when = None
        if key and "date" in live:
            when = live.loc[live[key] == idx, "date"].min()
        z = float((v - med) / (iqr if iqr else 1))
        out.append(Anomaly("big_order", when, str(idx) if key else f"row {idx}", float(v), med, z, float(v - med), _sev(z / 2)))
    return out


def price_shift_anomalies(df: pd.DataFrame, pct: float = 25.0, limit: int = 10) -> list[Anomaly]:
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "product" not in live or "price" not in live or "date" not in live:
        return []
    out = []
    for p, g in live.groupby("product"):
        if len(g) < 10:
            continue
        g = g.sort_values("date")
        half = len(g) // 2
        a, b = g["price"].iloc[:half].median(), g["price"].iloc[half:].median()
        if a and not np.isnan(a) and not np.isnan(b):
            ch = (b - a) / a * 100
            if abs(ch) >= pct:
                units = float(g["quantity"].iloc[half:].sum()) if "quantity" in g else float(len(g) - half)
                out.append(Anomaly("price_shift", g["date"].iloc[half], str(p), float(b), float(a), float(ch), float((b - a) * units), "medium"))
    out.sort(key=lambda x: -abs(x.score))
    return out[:limit]


def segment_changes(df: pd.DataFrame, dim: str = "city", drop_pct: float = 30.0) -> list[Anomaly]:
    """A city/category whose last-month revenue fell sharply vs its own average of previous months."""
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if dim not in live or "month" not in live:
        return []
    m = live.groupby([dim, "month"])["revenue"].sum().unstack(fill_value=0)
    if m.shape[1] < 4:
        return []
    last = m.columns[-1]
    # skip a partial last month
    if (live["date"].max() - last).days < 20:
        last = m.columns[-2]
    prev = m.loc[:, m.columns < last]
    out = []
    for key, row in m.iterrows():
        base = prev.loc[key].tail(6).mean()
        if base > 0:
            ch = (row[last] - base) / base * 100
            if ch <= -drop_pct:
                out.append(Anomaly("segment_drop", last, f"{dim}:{key}", float(row[last]), float(base), float(ch), float(row[last] - base), "medium"))
    return sorted(out, key=lambda a: a.impact)[:8]


def detect_all(df: pd.DataFrame) -> list[Anomaly]:
    res = daily_revenue_anomalies(df) + cancellation_anomalies(df) + order_value_outliers(df) + price_shift_anomalies(df)
    res += segment_changes(df, "city") + segment_changes(df, "category")
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(res, key=lambda a: (order[a.severity], -abs(a.impact)))
