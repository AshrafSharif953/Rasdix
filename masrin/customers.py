"""Customer intelligence: value, repeat behaviour, RFM and geography."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .metrics import by_dimension


def _live(df):
    return df[~df["cancelled"]] if "cancelled" in df else df


def customer_table(df: pd.DataFrame) -> pd.DataFrame:
    live = _live(df)
    if "customer" not in live or live["customer"].dropna().empty:
        return pd.DataFrame()
    g = live.groupby("customer")
    t = g.agg(revenue=("revenue", "sum"))
    t["orders"] = g["order_id"].nunique() if "order_id" in live and live["order_id"].notna().any() else g.size()
    if "profit" in live and live["profit"].notna().any():
        t["profit"] = g["profit"].sum()
    if "date" in live:
        t["first_order"] = g["date"].min()
        t["last_order"] = g["date"].max()
    t["avg_order"] = t["revenue"] / t["orders"]
    return t.sort_values("revenue", ascending=False).reset_index()


def repeat_summary(t: pd.DataFrame) -> dict:
    if t.empty:
        return {}
    repeat = int((t["orders"] > 1).sum())
    return {
        "customers": len(t),
        "repeat": repeat,
        "one_time": len(t) - repeat,
        "repeat_rate": repeat / len(t) * 100,
        "avg_spend": float(t["revenue"].mean()),
        "median_spend": float(t["revenue"].median()),
        "top10_share": float(t["revenue"].head(10).sum() / t["revenue"].sum() * 100) if t["revenue"].sum() else float("nan"),
    }


def new_vs_returning(df: pd.DataFrame) -> pd.DataFrame:
    live = _live(df)
    if "customer" not in live or "date" not in live:
        return pd.DataFrame()
    first = live.groupby("customer")["date"].min().dt.to_period("M").dt.to_timestamp().rename("first_month")
    x = live.merge(first, on="customer")
    x["type"] = np.where(x["month"] == x["first_month"], "new", "returning")
    g = x.groupby(["month", "type"])["customer"].nunique().unstack(fill_value=0)
    for c in ("new", "returning"):
        if c not in g:
            g[c] = 0
    return g[["new", "returning"]].reset_index()


def value_segments(t: pd.DataFrame) -> pd.DataFrame:
    """High / Medium / Low by revenue terciles (ties handled by rank)."""
    if t.empty:
        return t
    s = t.copy()
    r = s["revenue"].rank(method="first", pct=True)
    s["segment"] = np.where(r > 2 / 3, "high", np.where(r > 1 / 3, "medium", "low"))
    return s


def rfm(df: pd.DataFrame, today: pd.Timestamp | None = None) -> pd.DataFrame:
    live = _live(df)
    if "customer" not in live or "date" not in live or live["customer"].dropna().empty:
        return pd.DataFrame()
    today = today or (live["date"].max() + pd.Timedelta(days=1))
    g = live.groupby("customer")
    t = pd.DataFrame({
        "recency": (today - g["date"].max()).dt.days,
        "frequency": g["order_id"].nunique() if "order_id" in live and live["order_id"].notna().any() else g.size(),
        "monetary": g["revenue"].sum(),
    })

    t = t.dropna(subset=["recency", "monetary"])      # a customer with no valid date cannot be scored
    if t.empty:
        return pd.DataFrame()

    def score(s: pd.Series, ascending: bool) -> pd.Series:
        r = s.rank(method="first", ascending=ascending, pct=True)
        return np.ceil(r * 5).clip(1, 5).astype(int)

    t["R"] = score(t["recency"], False)   # recent buyers get high R
    t["F"] = score(t["frequency"], True)
    t["M"] = score(t["monetary"], True)
    t["segment"] = t.apply(_rfm_label, axis=1)
    return t.reset_index().sort_values("monetary", ascending=False)


def _rfm_label(r) -> str:
    R, F, M = r["R"], r["F"], r["M"]
    if R >= 4 and F >= 4 and M >= 4:
        return "champions"
    if F >= 4 and R >= 3:
        return "loyal"
    if R >= 4 and F <= 2:
        return "new"
    if R <= 2 and (F >= 3 or M >= 4):
        return "at_risk"
    if R <= 2:
        return "lost"
    return "potential"


def city_table(df: pd.DataFrame) -> pd.DataFrame:
    t = by_dimension(df, "city")
    if t.empty:
        return t
    live = _live(df)
    if "customer" in live and live["customer"].notna().any():
        t = t.merge(live.groupby("city")["customer"].nunique().rename("customers").reset_index(), on="city", how="left")
    return t
