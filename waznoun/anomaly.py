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


def margin_erosion(df: pd.DataFrame, min_points: float = 3.0, window: int = 3) -> list[Anomaly]:
    """Margin % sliding month after month while revenue holds: the one nobody notices.

    A revenue drop is visible on the chart. A margin that falls three points a month while revenue stays
    flat looks fine on the revenue line and quietly costs money. Compared over whole months, only when
    there are enough of them, and only when revenue itself did not fall (a fall in both is the revenue
    detector's job, and reporting it twice would bury the reason).
    """
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if live.empty or "month" not in live or "profit" not in live or "revenue" not in live:
        return []
    if not live["profit"].notna().any():
        return []
    g = live.groupby("month").agg(revenue=("revenue", "sum"), profit=("profit", "sum"))
    g = g[g["revenue"] > 0]
    if len(g) < window * 2:
        return []
    # a partial last month is not a month: it would read as a collapse in both revenue and margin
    last_month = g.index[-1]
    if "date" in live and (live["date"].max() - last_month).days < 20 and len(g) > 2:
        g = g.iloc[:-1]
    if len(g) < window * 2:
        return []
    g["margin"] = g["profit"] / g["revenue"] * 100
    recent = g.tail(window)
    before = g.iloc[-2 * window:-window]
    m_now = float(recent["margin"].mean())
    m_before = float(before["margin"].mean())
    drop = m_before - m_now
    if drop < min_points:
        return []
    rev_now = float(recent["revenue"].mean())
    rev_before = float(before["revenue"].mean())
    if rev_before > 0 and rev_now < rev_before * 0.95:
        return []                      # revenue fell too: that is a revenue story, not a margin story
    lost = (drop / 100) * float(recent["revenue"].sum())
    sev = "high" if drop >= 8 else ("medium" if drop >= 5 else "low")
    return [Anomaly("margin_erosion", recent.index[-1], "profit", m_now, m_before, drop, -lost, sev)]


def discount_outliers(df: pd.DataFrame, z_cut: float = 3.5, min_share: float = 10.0) -> list[Anomaly]:
    """Days where the share of the sale given away jumped well above its usual level.

    A discount column makes this visible: the revenue line can look healthy on a day when a fifth of it
    was given away. Measured as the discount share of the day's sales, against the typical day, so a day
    that simply sold more does not raise a flag on its own.
    """
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if live.empty or "discount" not in live or "revenue" not in live or "date" not in live:
        return []
    d = live[(live["revenue"] > 0) & live["date"].notna()]
    if d.empty:
        return []
    known = d[d["discount"].notna()]          # a blank discount is unknown, not zero
    if known.empty:
        return []
    day = d.assign(_day=d["date"].dt.normalize())      # a date with a time of day is still one day
    known = known.assign(_day=known["date"].dt.normalize())
    day_total = day.groupby("_day")["revenue"].sum()
    daily = known.groupby("_day").agg(discount=("discount", "sum"), revenue=("revenue", "sum"))
    # only days where most of the sale carries a known discount: otherwise the share is a guess
    daily = daily[daily["revenue"] >= 0.5 * day_total.reindex(daily.index)]
    daily = daily[daily["revenue"] > 0]
    if len(daily) < 10:
        return []
    daily["share"] = daily["discount"].fillna(0) / daily["revenue"] * 100
    z = _robust_z(daily["share"])
    usual = float(daily["share"].median())
    out = []
    for day_key, row in daily[(z >= z_cut) & (daily["share"] >= min_share)
                              & ((daily["share"] - usual) >= 5.0)].iterrows():   # a real jump, not a wobble
        extra = (float(row["share"]) - usual) / 100 * float(row["revenue"])
        out.append(Anomaly("discount_outlier", day_key, "", float(row["share"]), usual, float(z.loc[day_key]), -extra,
                           "high" if float(z.loc[day_key]) >= 6 else "medium"))
    return out


def detect_all(df: pd.DataFrame) -> list[Anomaly]:
    res = daily_revenue_anomalies(df) + cancellation_anomalies(df) + order_value_outliers(df) + price_shift_anomalies(df)
    res += segment_changes(df, "city") + segment_changes(df, "category")
    res += margin_erosion(df)
    res += discount_outliers(df)
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(res, key=lambda a: (order[a.severity], -abs(a.impact)))
