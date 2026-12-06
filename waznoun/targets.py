"""Targets and budgets the company sets itself, and the gap to what actually happened.

Two different questions, one file:

- A target is "this month we want 250,000 revenue and 40,000 profit". The overview shows the gap.
- A budget is "March: 230,000". It is compared month by month against the actual, so the manager sees
  which months ran over and which ran under.

Both are the user's own numbers, typed in. The app never guesses a target, and an empty target is not
zero: it means "no target set", and it is shown as such rather than as a miss.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import paths

FILE = "targets.json"
KPI_KEYS = ("revenue", "profit", "margin", "orders", "aov")


def _file() -> Path:
    return paths.data_dir() / FILE


def load() -> dict:
    """{"kpi": {...}, "budget": {...}} — anything unreadable reads as empty."""
    try:
        raw = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"kpi": {}, "budget": {}}
    if not isinstance(raw, dict):
        return {"kpi": {}, "budget": {}}
    raw.setdefault("kpi", {})
    raw.setdefault("budget", {})
    return raw


def _write(data: dict) -> Path:
    target = paths.ensure(paths.data_dir()) / FILE
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(target)
    return target


def _clean_targets(values: dict) -> dict[str, float]:
    out = {}
    for key, v in (values or {}).items():
        if key not in KPI_KEYS:
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(f):        # NaN, inf and -inf are not targets
            continue
        out[key] = f
    return out


def set_kpi_targets(values: dict) -> Path:
    """Replace the KPI targets. A key left out (or blank in the page) is removed, not set to zero."""
    data = load()
    data["kpi"] = _clean_targets(values)
    return _write(data)


def kpi_targets() -> dict[str, float]:
    return _clean_targets(load().get("kpi"))


def set_budget(values: dict) -> Path:
    """Monthly budget: {"2025-03": 230000, ...}. Keys are YYYY-MM; anything else is ignored."""
    clean = {}
    for k, v in (values or {}).items():
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(f):
            continue
        month = str(k)[:7]
        if len(month) != 7 or month[4] != "-":
            continue
        try:
            pd.Timestamp(month + "-01")     # a month that does not exist is not a month
        except (ValueError, TypeError):
            continue
        clean[month] = f
    data = load()
    data["budget"] = clean
    return _write(data)


def budget() -> dict[str, float]:
    return {str(k): float(v) for k, v in (load().get("budget") or {}).items()}


def compare_kpis(actual: dict, targets: dict) -> list[dict]:
    """One row per KPI that has a target: what happened, what was wanted, the gap and whether it was met.

    A KPI with no target, or with no actual (no cost column, so no profit), is left out rather than
    shown as a miss: a missing number is not a failure.
    """
    rows = []
    for key in KPI_KEYS:
        t = (targets or {}).get(key)
        if t is None:
            continue
        a = (actual or {}).get(key)
        if a is None or (isinstance(a, float) and np.isnan(a)):
            continue
        gap = float(a) - float(t)
        pct = (gap / float(t) * 100) if float(t) else np.nan
        rows.append({"key": key, "actual": float(a), "target": float(t), "gap": gap, "gap_pct": pct,
                     "met": gap >= 0, "higher_is_better": True})
    return rows


def compare_months(df: pd.DataFrame, months: dict | None = None) -> pd.DataFrame:
    """Actual revenue per month against the budget for that month, with the variance and its size.

    Columns: month, actual, budget, variance, variance_pct, over. Months with a budget but no data in the
    file are kept: a month with no sales is exactly the month a manager needs to see.
    """
    cols = ["month", "actual", "budget", "variance", "variance_pct", "over"]
    months = budget() if months is None else months
    if df is None or df.empty or "month" not in df:
        return pd.DataFrame(columns=cols)
    live = df[~df["cancelled"]] if "cancelled" in df else df
    actual = live.groupby("month")["revenue"].sum()
    actual.index = pd.to_datetime(list(actual.index))
    from_budget = [pd.Timestamp(str(k)[:7] + "-01") for k in months]
    idx = sorted(set(from_budget) | set(actual.index))
    rows = []
    for m in idx:
        a = float(actual.loc[m]) if m in actual.index else 0.0
        b = float(months.get(m.strftime("%Y-%m"), np.nan))
        var = a - b if not np.isnan(b) else np.nan
        pct = (var / b * 100) if (b and not np.isnan(b)) else np.nan
        rows.append({"month": m, "actual": a, "budget": b, "variance": var, "variance_pct": pct,
                     "over": bool(not np.isnan(b) and var > 0)})
    out = pd.DataFrame(rows, columns=cols)
    return out.sort_values("month").reset_index(drop=True)


def set_fixed_cost(value: float, period: tuple | None = None) -> Path:
    """The fixed cost of the period, for the break-even figure. Zero means "not typed yet".

    The period it was typed for is kept with it: the same rent does not apply to a week and to a year, and
    the page says which window the number belongs to instead of quietly reusing it everywhere.
    """
    data = load()
    try:
        f = float(value)
    except (TypeError, ValueError):
        f = 0.0
    data["fixed_cost"] = f if math.isfinite(f) and f > 0 else 0.0
    if period and len(period) == 2 and all(pd.notna(x) for x in period):
        data["fixed_cost_period"] = [pd.Timestamp(period[0]).strftime("%Y-%m-%d"),
                                     pd.Timestamp(period[1]).strftime("%Y-%m-%d")]
    return _write(data)


def fixed_cost() -> float:
    try:
        f = float(load().get("fixed_cost") or 0.0)
    except (TypeError, ValueError):
        return 0.0
    return f if math.isfinite(f) and f > 0 else 0.0


def fixed_cost_period() -> tuple | None:
    """The window the stored fixed cost was typed for, or None when it was never recorded."""
    raw = load().get("fixed_cost_period")
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        return None
    try:
        return (pd.Timestamp(raw[0]), pd.Timestamp(raw[1]))
    except (ValueError, TypeError):
        return None
