"""The dashboard the app builds by itself the first time a file is loaded.

It guesses the roles from the column names (Arabic and English), says plainly which column it
used for each role, and the reader can change any of them. Nothing here computes numbers.
"""
from __future__ import annotations

import pandas as pd

DATE_WORDS = ("date", "day", "time", "تاريخ", "يوم", "شهر")
REV_WORDS = ("revenue", "amount", "total", "sales", "income", "ايراد", "إيراد", "مبيعات", "قيمة", "دخل")
PROFIT_WORDS = ("profit", "margin", "ربح", "هامش", "مكسب")
PRODUCT_WORDS = ("product", "item", "sku", "name", "منتج", "صنف", "سلعة")
CITY_WORDS = ("city", "region", "governorate", "مدينة", "محافظة", "بلد")
QTY_WORDS = ("quantity", "qty", "units", "كمية", "وحدات")


def _pick(cols, words, numeric=False, df=None):
    for c in cols:
        low = str(c).lower()
        if any(w in low for w in words):
            if numeric and df is not None and not pd.api.types.is_numeric_dtype(df[c]):
                continue
            return c
    return None


def guess(df: pd.DataFrame) -> dict:
    """Which column plays which role. Falls back to the first sensible column, never invents one."""
    cols = list(df.columns)
    nums = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
    texts = [c for c in cols if c not in nums]
    date = next((c for c in cols if pd.api.types.is_datetime64_any_dtype(df[c])), None) or _pick(cols, DATE_WORDS)
    rev = _pick(nums, REV_WORDS, True, df) or (nums[0] if nums else None)
    profit = _pick(nums, PROFIT_WORDS, True, df)
    product = _pick(texts, PRODUCT_WORDS) or (texts[0] if texts else None)
    city = _pick(texts, CITY_WORDS)
    qty = _pick(nums, QTY_WORDS, True, df)
    return {"date": date, "revenue": rev, "profit": profit, "product": product, "city": city, "quantity": qty}


def build(df: pd.DataFrame, roles: dict | None = None) -> list[dict]:
    """The ready-made dashboard: one number, a monthly line, top products, top cities and margin."""
    r = roles or guess(df)
    out: list[dict] = []
    rev, prof = r.get("revenue"), r.get("profit")
    if rev:
        out.append({"kind": "kpi", "dim": "", "val": rev, "top": 10, "title": ""})
    if r.get("date") and rev:
        out.append({"kind": "trend", "dim": r["date"], "val": rev, "top": 12, "title": ""})
    if r.get("product") and rev:
        out.append({"kind": "bars", "dim": r["product"], "val": rev, "top": 10, "title": ""})
    if r.get("city") and rev:
        out.append({"kind": "bars", "dim": r["city"], "val": rev, "top": 10, "title": ""})
    if prof and prof != rev:
        out.append({"kind": "bars", "dim": r.get("product") or r.get("city") or "", "val": prof, "top": 10, "title": ""})
    return [w for w in out if w.get("dim") or w["kind"] == "kpi"]
