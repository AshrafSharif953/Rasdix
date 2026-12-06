"""Debt tracker: who owes you money, how old the debt is, and a ready reminder text.

Works offline. Debts are typed in a small table (customer, amount, due date). Nothing is stored on a server.
"""
from __future__ import annotations

import pandas as pd

BUCKETS = ["not_due", "d1_30", "d31_60", "d61_plus"]


def bucket(days_late: int) -> str:
    if days_late <= 0:
        return "not_due"
    if days_late <= 30:
        return "d1_30"
    if days_late <= 60:
        return "d31_60"
    return "d61_plus"


def aging(debts: pd.DataFrame, today=None) -> pd.DataFrame:
    """Add days_late and bucket. Rows without a customer or a positive amount are dropped."""
    if debts is None or debts.empty:
        return pd.DataFrame(columns=["customer", "amount", "due", "days_late", "bucket"])
    d = debts.copy()
    d["amount"] = pd.to_numeric(d.get("amount"), errors="coerce")
    d["due"] = pd.to_datetime(d.get("due"), errors="coerce")
    name = d["customer"].astype("string").str.strip()
    d = d[name.notna() & (name != "") & (d["amount"] > 0)].copy()
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    d["days_late"] = (today - d["due"]).dt.days.fillna(0).astype(int)
    d["bucket"] = d["days_late"].map(bucket)
    return d.sort_values(["days_late", "amount"], ascending=False).reset_index(drop=True)


def summary(d: pd.DataFrame) -> dict:
    if d.empty:
        return {"total": 0.0, "overdue": 0.0, "count": 0, "by_bucket": {b: 0.0 for b in BUCKETS}}
    by = d.groupby("bucket")["amount"].sum().to_dict()
    return {"total": float(d["amount"].sum()), "overdue": float(d.loc[d["days_late"] > 0, "amount"].sum()), "count": int(d["customer"].nunique()),
            "by_bucket": {b: float(by.get(b, 0.0)) for b in BUCKETS}}


def reminder(customer: str, amount: float, days_late: int, lang: str = "ar", currency: str = "") -> str:
    a = f"{amount:,.0f} {currency}".strip()
    if lang == "ar":
        late = f" ومتأخر {days_late} يوم" if days_late > 0 else ""
        return f"أهلًا {customer}، تذكير ودّي بمبلغ {a} مستحق عليكم{late}. لو تم السداد تجاهل الرسالة، وشكرًا لتعاملكم معانا."
    late = f" ({days_late} days overdue)" if days_late > 0 else ""
    return f"Hello {customer}, a friendly reminder that {a} is outstanding{late}. If you have already paid, please ignore this message. Thank you."
