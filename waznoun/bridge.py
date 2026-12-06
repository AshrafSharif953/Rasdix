"""Variance bridge: why did revenue change between two months? Splits the change into volume, price, new products,
dropped products, and shows who gained or lost the most. Rule based, all numbers come from the file."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import metrics as mt


def _live(df):
    return df[~df["cancelled"]] if "cancelled" in df else df


def bridge(df: pd.DataFrame) -> dict | None:
    """Return {prev, cur, start, end, volume, price, new, lost, total, top_up, top_down, cust_new, cust_lost} or None."""
    live = _live(df)
    if "product" not in live or live.empty:
        return None
    m = live["date"].dt.to_period("M")
    # last complete month = the one before the final (possibly partial) month, unless the final month is complete
    last = m.max()
    last_day = live["date"].max()
    complete = last_day.day == last_day.days_in_month
    cur_p = last if complete else last - 1
    prev_p = cur_p - 1
    cur, prev = live[m == cur_p], live[m == prev_p]
    if cur.empty or prev.empty:
        return None
    qty = "quantity" if "quantity" in live and live["quantity"].notna().any() else None

    def agg(d):
        g = d.groupby("product").agg(rev=("revenue", "sum"), q=(qty, "sum") if qty else ("revenue", "size"))
        g["p"] = g["rev"] / g["q"].replace(0, np.nan)
        return g

    a, b = agg(prev), agg(cur)
    # suffix by hand: DataFrame.join only learned `suffixes` in pandas 3, and this has to run on both
    j = a.add_suffix("0").join(b.add_suffix("1"), how="outer").fillna({"rev0": 0, "q0": 0, "rev1": 0, "q1": 0})
    both = j[(j["q0"] > 0) & (j["q1"] > 0)]
    volume = float(((both["q1"] - both["q0"]) * both["p0"]).sum())
    price = float(((both["p1"] - both["p0"]) * both["q1"]).sum())
    new = float(j.loc[j["q0"] == 0, "rev1"].sum())
    lost = -float(j.loc[j["q1"] == 0, "rev0"].sum())
    total = float(cur["revenue"].sum() - prev["revenue"].sum())
    j["delta"] = j["rev1"] - j["rev0"]
    ups = j.sort_values("delta", ascending=False).head(3)
    downs = j.sort_values("delta").head(3)
    out = {"prev": str(prev_p), "cur": str(cur_p), "prev_rev": float(prev["revenue"].sum()), "cur_rev": float(cur["revenue"].sum()),
           "volume": volume, "price": price, "new": new, "lost": lost, "total": total,
           # the four steps must add up to the change exactly; anything left over is a bug, so we surface it
           "check": float(total - (volume + price + new + lost)),
           "top_up": [(k, float(v)) for k, v in ups["delta"].items() if v > 0],
           "top_down": [(k, float(v)) for k, v in downs["delta"].items() if v < 0]}
    if "customer" in live and live["customer"].notna().any():
        c0, c1 = set(prev["customer"].dropna()), set(cur["customer"].dropna())
        out["cust_new"] = float(cur[cur["customer"].isin(c1 - c0)]["revenue"].sum())
        out["cust_lost"] = -float(prev[prev["customer"].isin(c0 - c1)]["revenue"].sum())
    return out


def alt_dim(df: pd.DataFrame, b: dict | None) -> tuple[str, str, float] | None:
    """When no single product explains the move, name the group that did: (dimension, name, amount)."""
    if not b or "month" not in df or df.empty:
        return None
    live = _live(df)
    months = live["month"].dt.to_period("M").astype(str)
    prev, cur = live[months == b["prev"]], live[months == b["cur"]]
    if prev.empty or cur.empty:
        return None
    for dim in ("category", "city", "payment"):
        if dim not in live or live[dim].dropna().empty:
            continue
        a = prev.groupby(dim)["revenue"].sum()
        c = cur.groupby(dim)["revenue"].sum()
        idx = a.index.union(c.index)
        d = (c.reindex(idx, fill_value=0) - a.reindex(idx, fill_value=0))
        d = d[d.abs() > 0]
        if d.empty:
            continue
        name = str(d.abs().idxmax()).strip()
        if not name or name.lower() in ("nan", "none", "<na>"):
            continue
        return dim, name, float(d[name])
    return None


def scenario(df: pd.DataFrame, price_pct: float = 0, volume_pct: float = 0, cost_pct: float = 0, fixed_pct: float = 0, fixed_costs: float = 0.0) -> dict:
    """What-if on the last 30 days: monthly revenue, cost and profit after the changes."""
    live = _live(df)
    end = live["date"].max()
    last = live[live["date"] > end - pd.Timedelta(days=30)]
    rev = float(last["revenue"].sum())
    if "profit" in last and last["profit"].notna().any():
        cost = rev - float(last["profit"].sum())
    elif "cost" in last and last["cost"].notna().any():
        cost = float(last["cost"].sum())
    else:
        cost = 0.0
    new_rev = rev * (1 + price_pct / 100) * (1 + volume_pct / 100)
    new_cost = cost * (1 + volume_pct / 100) * (1 + cost_pct / 100)
    fixed_new = fixed_costs * (1 + fixed_pct / 100)
    return {"rev": rev, "cost": cost, "profit": rev - cost - fixed_costs, "new_rev": new_rev, "new_cost": new_cost,
            "new_profit": new_rev - new_cost - fixed_new}


TRACK_COLS = ["decision", "owner", "deadline", "expected_gain", "actual_gain", "status"]


def tracker_summary(t: pd.DataFrame) -> dict:
    if t is None or t.empty:
        return {"n": 0, "done": 0, "expected": 0.0, "actual": 0.0, "late": 0}
    d = t.copy()
    d["deadline"] = pd.to_datetime(d["deadline"], errors="coerce")
    done = d["status"].astype("string").str.lower().isin(["done", "تم", "منفذ"])
    late = (~done) & (d["deadline"] < pd.Timestamp.today().normalize())
    return {"n": int(len(d)), "done": int(done.sum()), "late": int(late.sum()),
            "expected": float(pd.to_numeric(d["expected_gain"], errors="coerce").fillna(0).sum()),
            "actual": float(pd.to_numeric(d["actual_gain"], errors="coerce").fillna(0).sum())}
