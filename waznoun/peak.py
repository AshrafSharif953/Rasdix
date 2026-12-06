"""Peak hours: when in the day the business actually makes its money."""
from __future__ import annotations

import pandas as pd

# (translation key, first hour, last hour) in local clock time
DAYPARTS = (("dp_morning", 5, 11), ("dp_afternoon", 12, 16), ("dp_evening", 17, 22), ("dp_night", 23, 4))


def has_time(df: pd.DataFrame | None) -> bool:
    """True when the file carried an order time we could read."""
    return df is not None and "hour" in df and df["hour"].notna().any()


def daypart_of(hour: int) -> str:
    h = int(hour) % 24
    if 5 <= h <= 11:
        return "dp_morning"
    if 12 <= h <= 16:
        return "dp_afternoon"
    if 17 <= h <= 22:
        return "dp_evening"
    return "dp_night"


def _sold(df: pd.DataFrame) -> pd.DataFrame:
    d = df[~df["cancelled"]] if "cancelled" in df else df
    return d[d["hour"].notna()] if "hour" in d else d.iloc[0:0]


def by_hour(df: pd.DataFrame) -> pd.DataFrame:
    """Every hour of the day, including the empty ones, with revenue, orders and share."""
    empty = pd.DataFrame({"hour": [], "revenue": [], "orders": [], "share": []})
    if not has_time(df):
        return empty
    d = _sold(df)
    if d.empty or "revenue" not in d:
        return empty
    g = d.groupby("hour").agg(revenue=("revenue", "sum"), orders=("revenue", "size")).reset_index()
    g["hour"] = g["hour"].astype(int)
    g = pd.DataFrame({"hour": range(24)}).merge(g, on="hour", how="left").fillna({"revenue": 0.0, "orders": 0.0})
    total = g["revenue"].sum()
    g["share"] = g["revenue"] / total if total else 0.0
    return g


def dayparts_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Revenue grouped into four named parts of the day."""
    g = by_hour(df)
    if g.empty:
        return pd.DataFrame({"dp": [], "revenue": [], "orders": [], "share": []})
    g = g.assign(dp=g["hour"].map(daypart_of))
    out = (g.groupby("dp").agg(revenue=("revenue", "sum"), orders=("orders", "sum"))
           .reindex([k for k, _, _ in DAYPARTS]).fillna(0.0).reset_index())
    total = out["revenue"].sum()
    out["share"] = out["revenue"] / total if total else 0.0
    return out


def summary(df: pd.DataFrame) -> dict | None:
    """Busiest and quietest hour. None when the file has no usable time."""
    g = by_hour(df)
    if g.empty or g["revenue"].sum() <= 0:
        return None
    peak = g.loc[g["revenue"].idxmax()]
    live = g[g["revenue"] > 0]
    quiet = live.loc[live["revenue"].idxmin()] if len(live) else peak
    return {"peak_hour": int(peak["hour"]), "peak_revenue": float(peak["revenue"]),
            "peak_share": float(peak["share"]), "quiet_hour": int(quiet["hour"]),
            "total": float(g["revenue"].sum())}


def best_slot(df: pd.DataFrame) -> dict | None:
    """The single busiest weekday + hour pair."""
    if not has_time(df) or "date" not in df or "revenue" not in df:
        return None
    d = _sold(df)
    d = d[d["date"].notna()]
    if d.empty:
        return None
    d = d.assign(weekday=d["date"].dt.day_of_week)
    g = d.groupby(["weekday", "hour"])["revenue"].sum()
    if g.empty or g.max() <= 0:
        return None
    wd, hr = g.idxmax()
    return {"weekday": int(wd), "hour": int(hr), "revenue": float(g.max())}
