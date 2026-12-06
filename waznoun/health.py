"""Business health score (0-100) from a few plain signals. Transparent: every point is explained."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import metrics as mt
from . import products as prod


def _band(v: float, bad: float, good: float) -> float:
    """0..1, linear between bad and good (works in both directions)."""
    if v is None or np.isnan(v):
        return float("nan")
    return float(min(1.0, max(0.0, (v - bad) / (good - bad))))


def health_score(df: pd.DataFrame) -> dict:
    """Return {score, level, parts:[{key, points, max, value}]}. Signals that cannot be computed are skipped and the rest are rescaled."""
    k = mt.kpis(df)
    parts: list[dict] = []

    def add(key, frac, mx, value):
        if frac is not None and not np.isnan(frac):
            parts.append({"key": key, "points": round(frac * mx, 1), "max": mx, "value": value})

    add("h_margin", _band(k["margin"], 0, 30), 30, k["margin"])
    ts = mt.time_series(df, "MS", "revenue", trim=True)
    if len(ts) >= 3:
        last, prev = float(ts["revenue"].iloc[-1]), float(ts["revenue"].iloc[-2])  # last two complete months
        add("h_growth", _band(mt.growth(last, prev), -15, 10), 25, mt.growth(last, prev))
    cr = k["cancel_rate"]
    add("h_cancel", _band(-cr if not np.isnan(cr) else cr, -15, -2), 15, cr)
    t = prod.product_table(df)
    if not t.empty and "profit" in t:
        share = len(prod.losing_money(t)) / max(len(t), 1) * 100
        add("h_losing", _band(-share, -30, 0), 15, share)
    live = df[~df["cancelled"]] if "cancelled" in df else df
    if "customer" in live and "order_id" in live and live["customer"].notna().any():
        per = live.groupby("customer")["order_id"].nunique()
        rep = float((per > 1).mean() * 100)
        add("h_repeat", _band(rep, 10, 60), 15, rep)
    if not parts:
        return {"score": None, "level": "na", "parts": []}
    mx = sum(p["max"] for p in parts)
    score = round(sum(p["points"] for p in parts) / mx * 100)
    level = "good" if score >= 75 else ("warn" if score >= 50 else "risk")
    capped = False
    if level == "good":
        g = [p for p in parts if p["key"] == "h_growth"]
        lose = [p for p in parts if p["key"] == "h_losing"]
        if (g and g[0]["value"] is not None and g[0]["value"] < 0) or (lose and lose[0]["value"] and lose[0]["value"] > 0):
            level, capped = "warn", True      # falling revenue or a product losing money: never labelled plain "good"
    return {"score": int(score), "level": level, "parts": parts, "capped": capped}


ACTIONS = {"losing_money": "act_losing", "low_margin": "act_thin", "declining": "act_declining"}


def product_actions(df: pd.DataFrame) -> pd.DataFrame:
    """Product | problem key | action key | value. One row per problem, worst first."""
    r = prod.products_to_review(df)
    if r.empty:
        return r
    r = r.copy()
    r["action"] = r["reason"].map(ACTIONS)
    order = {"losing_money": 0, "low_margin": 1, "declining": 2}
    return r.assign(_o=r["reason"].map(order)).sort_values(["_o"]).drop(columns="_o").reset_index(drop=True)
