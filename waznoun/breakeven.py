"""Break-even: how much a business has to sell before it covers what it costs to stay open.

The fixed cost is the one number the app cannot read from a sales file, so the user types it in. The
margin comes from the file itself: the profit the rows actually earned over the revenue they earned.
Nothing is assumed about costs the file does not carry, and a file with no cost column gets no
break-even figure rather than a made-up one.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _live(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["cancelled"]] if "cancelled" in df else df


def margin_pct(df: pd.DataFrame) -> float:
    """The profit margin the file actually earned, in percent, or NaN when there is no cost column."""
    if df is None or df.empty or "revenue" not in df.columns or "profit" not in df.columns:
        return float("nan")
    live = _live(df)
    live = live[live["profit"].notna()]
    revenue = float(live["revenue"].sum())
    if not revenue:
        return float("nan")
    return float(live["profit"].sum()) / revenue * 100


def break_even_revenue(fixed_costs: float, margin: float) -> float:
    """Revenue needed to cover the fixed cost at this margin. A margin at or below zero never breaks even."""
    if margin is None or np.isnan(margin) or margin <= 0:
        return float("nan")
    return float(fixed_costs) / (margin / 100.0)


def analyse(df: pd.DataFrame, fixed_costs: float) -> dict:
    """Everything the page shows: the margin, the revenue needed, the revenue earned, and the gap.

    Keys: fixed_costs, margin_pct, break_even_revenue, actual_revenue, gap, covered, has_cost.
    gap is positive when the period earned more than break-even.
    """
    live = _live(df) if df is not None and not df.empty else pd.DataFrame()
    actual = float(live["revenue"].sum()) if "revenue" in live.columns else float("nan")
    margin = margin_pct(df)
    need = break_even_revenue(fixed_costs, margin)
    gap = (actual - need) if (actual == actual and need == need) else float("nan")
    with_cost = float(live.loc[live["profit"].notna(), "revenue"].sum()) if "profit" in live.columns else 0.0
    coverage = (with_cost / actual * 100) if actual and actual == actual else float("nan")
    return {
        "fixed_costs": float(fixed_costs or 0.0),
        "margin_pct": margin,
        "break_even_revenue": need,
        "actual_revenue": actual,
        "gap": gap,
        "covered": bool(gap == gap and gap >= 0),
        "has_cost": bool(not np.isnan(margin)),
        "revenue_with_cost": with_cost,
        "coverage_pct": coverage,
        "no_margin": bool(not np.isnan(margin) and margin <= 0),
    }
