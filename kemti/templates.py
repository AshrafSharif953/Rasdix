"""Templates for files that are not sales: invoices and payments, inventory, payroll, projects.

Every number comes from the file itself. The template decides which figures are worth showing and in what order,
so a company that uploads an expenses file gets a sensible page instead of an empty sales dashboard.
"""
from __future__ import annotations

import pandas as pd

# kind -> (kpi keys in display order, section keys in display order)
TEMPLATES: dict[str, dict] = {
    "sales": {"kpis": ("money", "records", "avg", "change"), "sections": ("monthly", "top")},
    "invoices": {"kpis": ("money", "records", "avg", "change"), "sections": ("monthly", "top")},
    "inventory": {"kpis": ("money", "records", "avg", "change"), "sections": ("top", "monthly")},
    "payroll": {"kpis": ("money", "records", "avg", "change"), "sections": ("top", "monthly")},
    "projects": {"kpis": ("money", "records", "avg", "change"), "sections": ("top", "monthly")},
}

GROUP_FIELDS = ("customer", "product", "category", "city", "payment", "status")


def template(kind: str) -> dict:
    return TEMPLATES.get(kind, TEMPLATES["sales"])


def pick_group(df: pd.DataFrame, raw: pd.DataFrame | None = None) -> str | None:
    """The most useful grouping column for this file: a mapped category first, then any tidy text column."""
    for key in GROUP_FIELDS:
        if key in df and df[key].notna().any():
            n = int(df[key].nunique())
            if 1 < n <= 300:
                return key
    if raw is not None:
        for c in raw.columns:
            col = raw[c].dropna()
            if col.empty or pd.api.types.is_numeric_dtype(col):
                continue
            n = int(col.nunique())
            if 1 < n <= 300:
                return str(c)
    return None


def monthly(df: pd.DataFrame) -> pd.DataFrame:
    """Amount by month, for any file that has dates and one money column."""
    if "date" not in df or "revenue" not in df or df["date"].isna().all():
        return pd.DataFrame({"period": [], "revenue": []})
    d = df[~df["cancelled"]] if "cancelled" in df else df
    d = d[d["date"].notna()]
    if d.empty:
        return pd.DataFrame({"period": [], "revenue": []})
    g = d.groupby(d["date"].dt.to_period("M").dt.to_timestamp())["revenue"].sum().reset_index()
    return g.rename(columns={"date": "period"})


def top_groups(df: pd.DataFrame, raw: pd.DataFrame | None = None, n: int = 10) -> tuple[str | None, pd.DataFrame]:
    """The biggest groups by amount: (field name, frame with group/amount/share)."""
    field = pick_group(df, raw)
    if field is None or "revenue" not in df:
        return None, pd.DataFrame({"group": [], "amount": [], "share": []})
    d = df[~df["cancelled"]] if "cancelled" in df else df
    d = d[d[field].notna()]
    if d.empty:
        return field, pd.DataFrame({"group": [], "amount": [], "share": []})
    g = d.groupby(field)["revenue"].sum().sort_values(ascending=False).head(n)
    total = float(d["revenue"].sum())
    out = g.reset_index().rename(columns={field: "group", "revenue": "amount"})
    out["group"] = out["group"].astype(str)
    out["share"] = out["amount"] / total if total else 0.0
    return field, out


def change(df: pd.DataFrame) -> float | None:
    """Percent change of the last two complete months of the money column."""
    m = monthly(df)
    if len(m) < 2:
        return None
    last, prev = float(m["revenue"].iloc[-1]), float(m["revenue"].iloc[-2])
    if prev == 0:
        return None
    return (last - prev) / abs(prev) * 100


def summary(df: pd.DataFrame, raw: pd.DataFrame | None = None) -> dict:
    """Everything a non-sales template needs, computed from the file."""
    money = float(df["revenue"].sum()) if "revenue" in df and df["revenue"].notna().any() else None
    records = int(len(df))
    field, top = top_groups(df, raw)
    return {"money": money, "records": records,
            "avg": (money / records) if (money is not None and records) else None,
            "change": change(df), "group_field": field, "top": top,
            "first": df["date"].min() if "date" in df and df["date"].notna().any() else None,
            "last": df["date"].max() if "date" in df and df["date"].notna().any() else None}
