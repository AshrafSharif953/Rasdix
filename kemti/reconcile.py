"""Reconciliation: the totals before cleaning, after cleaning and in the analysis, side by side.

The point is that no row leaves the numbers silently. Every removed row is counted under one reason, and the
rows are added up: before - removed = after, and after - left out by the currency choice = in the analysis.
"""
from __future__ import annotations

import pandas as pd

DROP_KEYS = {"drop_duplicates": "dups", "drop_missing_dates": "dates", "drop_missing_revenue": "revenue"}
CHANGE_KEYS = {"fix_negative": "negatives", "unify_names": "names", "names": "names", "trim_text": "trim"}


def totals(df: pd.DataFrame | None) -> dict:
    """Rows, revenue, cost and net for the rows that count as sales (cancelled orders are rows, not revenue)."""
    if df is None:
        return {"rows": 0, "revenue": None, "cost": None, "net": None, "cancelled": 0}
    live = df[~df["cancelled"]] if "cancelled" in df else df

    def s(c):
        return float(live[c].sum()) if c in live and live[c].notna().any() else None
    return {"rows": int(len(df)), "revenue": s("revenue"), "cost": s("cost"), "net": s("profit"),
            "cancelled": int(len(df) - len(live))}


def _count(entry: str) -> int:
    last = entry.rsplit(":", 1)[-1]
    return int(last) if last.isdigit() else 0


def removal_reasons(before_rows: int, after_rows: int, log: list[str]) -> list[tuple[str, int]]:
    """Rows removed by cleaning, by reason. The reasons always add up to before - after: what the log does
    not name (a manual outlier drop, a dropped negative) goes under 'other' instead of vanishing."""
    removed = max(before_rows - after_rows, 0)
    named: dict[str, int] = {}
    for e in log or []:
        key = str(e).split(":", 1)[0]
        if key in DROP_KEYS:
            named[DROP_KEYS[key]] = named.get(DROP_KEYS[key], 0) + _count(str(e))
    out = [(k, n) for k, n in named.items() if n > 0]
    other = removed - sum(n for _, n in out)
    if other > 0:
        out.append(("other", other))
    elif other < 0:                      # the log counted more than the frame lost: trust the frame
        out = [("other", removed)] if removed else []
    return out


def changed_not_removed(log: list[str]) -> list[tuple[str, int]]:
    """Cleaning steps that changed values but kept the rows (negatives made positive, names unified)."""
    got: dict[str, int] = {}
    for e in log or []:
        key = str(e).split(":", 1)[0]
        if key in CHANGE_KEYS and _count(str(e)) > 0:
            got[CHANGE_KEYS[key]] = got.get(CHANGE_KEYS[key], 0) + _count(str(e))
    return sorted(got.items())


def build(orig: pd.DataFrame, cleaned: pd.DataFrame | None, analysed: pd.DataFrame | None, log: list[str],
          currency_left_out: int = 0) -> dict:
    """Everything the panel shows, and the two checks that the rows add up."""
    after = cleaned if cleaned is not None else orig
    t0, t1, t2 = totals(orig), totals(after), totals(analysed if analysed is not None else after)
    reasons = removal_reasons(t0["rows"], t1["rows"], log) if cleaned is not None else []
    ok = (t0["rows"] - sum(n for _, n in reasons) == t1["rows"]) and (t1["rows"] - currency_left_out == t2["rows"])
    return {"before": t0, "after": t1, "analysed": t2, "removed": reasons, "currency_left_out": int(currency_left_out),
            "changed": changed_not_removed(log) if cleaned is not None else [], "ok": bool(ok),
            "cleaned": cleaned is not None}
