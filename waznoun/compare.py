"""Compare two periods on the same cases: the same customers, the same products and the same weekdays.

A plain period-over-period table answers "did the total move". It does not answer the question a shop owner
actually asks after a change: did the same customers and the same products get better, or did the friction just
move somewhere else. This module keeps the population fixed between the two periods and reports the movement
inside it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import metrics as mt

WEEKDAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _live(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["cancelled"]] if "cancelled" in df else df


def _window(df: pd.DataFrame, start, end) -> pd.DataFrame:
    if "date" not in df:
        return df.iloc[0:0]
    d = df["date"]
    return df[(d >= pd.Timestamp(start)) & (d <= pd.Timestamp(end))]


def _pct(cur: float, prev: float) -> float:
    if prev is None or cur is None:
        return float("nan")
    if isinstance(prev, float) and np.isnan(prev) or isinstance(cur, float) and np.isnan(cur):
        return float("nan")
    if prev == 0:
        return float("nan")
    return (cur - prev) / abs(prev) * 100


def _delta_row(name: str, a: float, b: float) -> dict:
    return {"name": name, "a": a, "b": b, "delta": (b - a) if (a is not None and b is not None) else float("nan"),
            "pct": _pct(b, a)}


def _by(df: pd.DataFrame, col: str, value: str) -> pd.Series:
    if col not in df or value not in df:
        return pd.Series(dtype="float64")
    return _live(df).groupby(col)[value].sum()


def _shared_table(dfa: pd.DataFrame, dfb: pd.DataFrame, col: str, value: str = "revenue", limit: int = 5) -> dict:
    """Revenue of the cases that exist in both periods, plus the ones that only exist in one of them."""
    sa, sb = _by(dfa, col, value), _by(dfb, col, value)
    if sa.empty and sb.empty:
        return {"shared": pd.DataFrame(), "only_a": pd.Series(dtype="float64"), "only_b": pd.Series(dtype="float64")}
    both = sa.index.intersection(sb.index)
    shared = pd.DataFrame({"a": sa.reindex(both), "b": sb.reindex(both)}).fillna(0.0)
    shared["delta"] = shared["b"] - shared["a"]
    shared["pct"] = [_pct(y, x) for x, y in zip(shared["a"], shared["b"])]
    shared = shared.sort_values("delta")
    only_a = sa[~sa.index.isin(both)]
    only_b = sb[~sb.index.isin(both)]
    return {
        "shared": shared,
        "only_a": only_a,
        "only_b": only_b,
        "worst": shared.head(limit),
        "best": shared.tail(limit).iloc[::-1],
        "n_shared": int(len(both)),
        "rev_a_shared": float(shared["a"].sum()) if len(shared) else 0.0,
        "rev_b_shared": float(shared["b"].sum()) if len(shared) else 0.0,
    }


def _weekdays(dfa: pd.DataFrame, dfb: pd.DataFrame, value: str = "revenue") -> pd.DataFrame:
    """Average per day of the week, so an unequal number of Mondays in the two windows cannot distort it."""
    out = []
    for key in WEEKDAY_KEYS:
        rows = []
        for df in (dfa, dfb):
            if "date" not in df or value not in df:
                rows.append((float("nan"), 0))
                continue
            live = _live(df)
            days = live["date"].dt.dayofweek
            idx = WEEKDAY_KEYS.index(key)
            sel = live[days == idx]
            n_days = sel["date"].dt.normalize().nunique()
            rows.append((float(sel[value].sum()) / n_days if n_days else float("nan"), n_days))
        (a, na), (b, nb) = rows
        out.append({"key": key, "a": a, "b": b, "days_a": na, "days_b": nb, "delta": (b - a) if not (np.isnan(a) or np.isnan(b)) else float("nan"),
                    "pct": _pct(b, a)})
    return pd.DataFrame(out)


def compare_periods(df: pd.DataFrame, a_start, a_end, b_start, b_end, value: str = "revenue") -> dict:
    """Compare period A (the baseline) with period B (after the change) on a fixed population.

    Every number here is computed on the same frame, so the totals, the customers, the products and the weekdays
    all come from one file and one cleaning state.
    """
    a_start, a_end = pd.Timestamp(a_start), pd.Timestamp(a_end)
    b_start, b_end = pd.Timestamp(b_start), pd.Timestamp(b_end)
    if a_end < a_start or b_end < b_start:
        raise ValueError("period end is before its start")
    dfa, dfb = _window(df, a_start, a_end), _window(df, b_start, b_end)

    ka, kb = mt.kpis(dfa) if len(dfa) else {}, mt.kpis(dfb) if len(dfb) else {}
    overall = {k: _delta_row(k, ka.get(k), kb.get(k)) for k in ("revenue", "profit", "orders", "aov", "margin", "customers")}

    cust = _shared_table(dfa, dfb, "customer", value)
    prod = _shared_table(dfa, dfb, "product", value)
    days = _weekdays(dfa, dfb, value)

    # where the change came from: the customers both periods share, the ones that stopped, the ones that started
    rev_a, rev_b = ka.get("revenue", float("nan")), kb.get("revenue", float("nan"))
    shared_delta = (cust["rev_b_shared"] - cust["rev_a_shared"]) if cust.get("shared") is not None else float("nan")
    lost = float(cust["only_a"].sum()) if len(cust.get("only_a", [])) else 0.0
    gained = float(cust["only_b"].sum()) if len(cust.get("only_b", [])) else 0.0
    bridge = {
        "same_customers": shared_delta,
        "lost_customers": -lost,
        "new_customers": gained,
        "total": (rev_b - rev_a) if not (np.isnan(rev_a) or np.isnan(rev_b)) else float("nan"),
    }

    # does the friction sit somewhere else now? compare the weekday shape and the spread between customers
    wd_a = days["a"].dropna()
    wd_b = days["b"].dropna()
    share_a = (wd_a / wd_a.sum() * 100) if len(wd_a) and wd_a.sum() else pd.Series(dtype="float64")
    share_b = (wd_b / wd_b.sum() * 100) if len(wd_b) and wd_b.sum() else pd.Series(dtype="float64")
    moved = float(np.abs(share_a.values - share_b.values).sum() / 2) if len(share_a) == len(share_b) and len(share_a) else float("nan")

    return {
        "a": {"start": a_start, "end": a_end, "rows": int(len(dfa)), "kpis": ka},
        "b": {"start": b_start, "end": b_end, "rows": int(len(dfb)), "kpis": kb},
        "overall": overall,
        "customers": cust,
        "products": prod,
        "weekdays": days,
        "bridge": bridge,
        "weekday_shift": moved,
        "value": value,
    }


def headline(res: dict) -> dict:
    """The one line worth showing first: did the same cases improve, and by how much."""
    b = res["bridge"]
    same = b["same_customers"]
    total = b["total"]
    if total is None or (isinstance(total, float) and np.isnan(total)):
        verdict = "unknown"
    elif abs(same) > abs(total) * 0.6:
        verdict = "same_cases"      # the movement is inside the customers we kept
    else:
        verdict = "mix"             # it comes from customers arriving or leaving
    return {"verdict": verdict, "same_customers_delta": same, "total_delta": total,
            "same_pct": _pct(res["customers"].get("rev_b_shared"), res["customers"].get("rev_a_shared"))}
