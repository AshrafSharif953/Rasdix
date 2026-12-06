"""Retention: how many customers come back, month by month.

Two plain questions, answered from the dates in the file and nothing else:

  * the retention rate - of the customers who bought in a month, how many bought again the month
    after, and how many came back within three months;
  * the cohort table - the same question laid out as a grid, so a month that keeps its customers can
    be compared with one that loses them.

Only months the file actually covers are counted. A cohort from the last month in the file has no
"next month" yet, so it shows no rate instead of a zero, and the average is taken over the cohorts that
could be measured.
"""
from __future__ import annotations

import pandas as pd

COLS = ["cohort", "customers"] + [f"m{i}" for i in range(7)]


def _live(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["cancelled"]] if "cancelled" in df else df


def _orders(df: pd.DataFrame) -> pd.DataFrame | None:
    """One row per customer per month they bought in, with the month they first bought in."""
    if df is None or df.empty or "customer" not in df.columns or "date" not in df.columns:
        return None
    live = _live(df)
    d = live[live["customer"].notna() & live["date"].notna()].copy()
    if d.empty:
        return None
    d["month"] = d["date"].dt.to_period("M")
    first = d.groupby("customer")["month"].min().rename("cohort")
    d = d.join(first, on="customer")
    d["offset"] = (d["month"] - d["cohort"]).apply(lambda p: int(p.n))
    return d


def cohort_table(df: pd.DataFrame, months: int = 6) -> pd.DataFrame:
    """One row per first-purchase month: its size, then the share still buying k months later.

    A cell is None when the file does not reach that month yet, so a young cohort is not reported as
    churned. The month-0 cell is 1.0 by definition: they all bought in the month they joined.
    """
    cols = ["cohort", "customers"] + [f"m{i}" for i in range(months + 1)]
    d = _orders(df)
    if d is None:
        return pd.DataFrame(columns=cols)
    last_month = d["month"].max()
    rows = []
    for cohort, grp in d.groupby("cohort", sort=True):
        size = int(grp["customer"].nunique())
        row = {"cohort": str(cohort), "customers": size}
        for k in range(months + 1):
            if cohort + k > last_month:          # the file has not reached that month yet
                row[f"m{k}"] = None
            elif k == 0:
                row[f"m{k}"] = 1.0
            else:
                seen = int(grp.loc[grp["offset"] == k, "customer"].nunique())
                row[f"m{k}"] = (seen / size) if size else None
        rows.append(row)
    out = pd.DataFrame(rows, columns=cols)
    return out.sort_values("cohort").reset_index(drop=True)


def retention_rate(df: pd.DataFrame) -> dict:
    """The headline numbers: share back next month, share back within three, best and worst cohort."""
    empty = {"cohorts": 0, "customers": 0, "m1": None, "m3": None, "best": None, "worst": None}
    t = cohort_table(df, months=3)
    if t.empty:
        return empty
    m1 = t["m1"].dropna()
    m3 = t["m3"].dropna()
    res = {"cohorts": int(len(t)), "customers": int(t["customers"].sum()),
           "m1": float(m1.mean()) if len(m1) else None,
           "m3": float(m3.mean()) if len(m3) else None,
           "best": None, "worst": None}
    if len(m1):
        res["best"] = (str(t.loc[m1.idxmax(), "cohort"]), float(m1.max()))
        res["worst"] = (str(t.loc[m1.idxmin(), "cohort"]), float(m1.min()))
    return res
