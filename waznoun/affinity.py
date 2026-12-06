"""Which products sell together: pairs that share an order more often than chance would give.

Lift is the whole point: it compares how often two products actually appear in the same order with how
often they would if the two were unrelated. 1.0 means "no link", above 1 means they pull each other,
below 1 means they almost never meet. A pair needs a minimum number of shared orders before it is
reported, because two coincidences are not a pattern.

One order is one basket. The basket is the order id when the file has one, the customer and the day
when it does not, and a single row otherwise - which means a file with neither can produce no pairs, and
this module says so instead of inventing them.
"""
from __future__ import annotations

from collections import Counter
from itertools import combinations

import pandas as pd

COLS = ["a", "b", "orders", "support", "lift"]


def _live(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["cancelled"]] if "cancelled" in df else df


def _baskets(df: pd.DataFrame) -> pd.DataFrame | None:
    """One row per (basket, product): which products were sold in the same order."""
    if df is None or df.empty or "product" not in df.columns:
        return None
    live = _live(df)
    live = live[live["product"].notna()]
    if live.empty:
        return None
    if "order_id" in live.columns and live["order_id"].notna().any():
        key = live["order_id"].astype(str)
        usable = live["order_id"].notna()
        live, key = live[usable], key[usable]
    elif {"customer", "date"} <= set(live.columns) and live["date"].notna().any():
        key = live["customer"].astype(str) + "|" + live["date"].astype(str)
        usable = live["date"].notna()
        live, key = live[usable], key[usable]
    else:
        return None
    out = pd.DataFrame({"key": list(key), "product": list(live["product"])})
    return out.drop_duplicates()


def pairs(df: pd.DataFrame, min_orders: int = 3, limit: int = 20) -> pd.DataFrame:
    """Product pairs that share orders, with the lift that says whether the link is real."""
    b = _baskets(df)
    if b is None or b.empty:
        return pd.DataFrame(columns=COLS)
    total = int(b["key"].nunique())
    if total == 0:
        return pd.DataFrame(columns=COLS)
    per_product = b.groupby("product")["key"].nunique()
    shared: Counter = Counter()
    for _, grp in b.groupby("key"):
        items = sorted(set(grp["product"]))
        if len(items) < 2:
            continue
        shared.update(combinations(items, 2))
    rows = []
    for (a, c), n in shared.items():
        if n < min_orders:
            continue
        pa = per_product[a] / total
        pc = per_product[c] / total
        lift = (n / total) / (pa * pc) if pa > 0 and pc > 0 else None
        rows.append({"a": a, "b": c, "orders": int(n), "support": n / total, "lift": lift})
    if not rows:
        return pd.DataFrame(columns=COLS)
    out = pd.DataFrame(rows, columns=COLS)
    return out.sort_values(["lift", "orders"], ascending=[False, False]).head(limit).reset_index(drop=True)


def summary(table: pd.DataFrame) -> dict:
    """A few plain numbers about the pairs: how many, how many beat chance, and the strongest one."""
    if table is None or table.empty:
        return {"pairs": 0, "above_chance": 0, "best": None}
    above = table[table["lift"].notna() & (table["lift"] > 1)]
    best = None
    if not above.empty:
        row = above.iloc[0]
        best = {"a": row["a"], "b": row["b"], "lift": float(row["lift"]), "orders": int(row["orders"])}
    return {"pairs": int(len(table)), "above_chance": int(len(above)), "best": best}
