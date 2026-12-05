"""Ask Your Data: a rules-based assistant that answers in Arabic or English.

It never executes free text. A question is mapped to one of a fixed set of safe pandas operations, the numbers
come from the data, and anything the data cannot answer is said plainly instead of guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import anomaly as anom
from . import customers as cust
from . import forecast as fc
from . import metrics as mt
from . import products as prod
from .schema import _norm

MONTHS = {
    1: ["january", "jan", "يناير", "كانون الثاني"], 2: ["february", "feb", "فبراير", "شباط"], 3: ["march", "mar", "مارس", "اذار"],
    4: ["april", "apr", "ابريل", "نيسان"], 5: ["may", "مايو", "ايار"], 6: ["june", "jun", "يونيو", "يونيه", "حزيران"],
    7: ["july", "jul", "يوليو", "يوليه", "تموز"], 8: ["august", "aug", "اغسطس", "اب"], 9: ["september", "sep", "sept", "سبتمبر", "ايلول"],
    10: ["october", "oct", "اكتوبر", "تشرين الاول"], 11: ["november", "nov", "نوفمبر", "تشرين الثاني"], 12: ["december", "dec", "ديسمبر", "كانون الاول"],
}
MONTH_AR = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو", 7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}

ENTITY = {
    "product": ["product", "products", "item", "items", "منتج", "منتجات", "المنتجات", "المنتج", "صنف", "اصناف", "بضاعه", "حاجه", "سلعه", "سلع"],
    "city": ["city", "cities", "region", "مدينه", "مدن", "المدن", "المدينه", "محافظه", "محافظات"],
    "customer": ["customer", "customers", "client", "clients", "عميل", "عملاء", "العملاء", "العميل", "زبون", "زباين", "زبائن", "كستمر"],
    "category": ["category", "categories", "فئه", "فئات", "الفئات", "تصنيف", "تصنيفات", "قسم", "اقسام"],
    "payment": ["payment", "payments", "طريقه الدفع", "طرق الدفع", "الدفع"],
}
METRIC = {
    "profit": ["profit", "profits", "ربح", "ارباح", "الارباح", "الربح", "صافي", "مكسب", "المكسب", "كسبنا", "كسب", "مكاسب"],
    "revenue": ["revenue", "sales", "income", "ايرادات", "الايرادات", "مبيعات", "المبيعات", "ايراد", "دخل", "كسبنا", "بعنا", "بيع", "فلوس", "الفلوس", "كاش"],
    "orders": ["orders", "order", "طلبات", "الطلبات", "طلب", "اوردر", "اوردرات", "الاوردرات"],
    "customers": ["customers count", "number of customers", "how many customers", "عدد العملاء", "كم عميل", "كام عميل", "عدد الزباين", "كم عدد العملاء"],
    "aov": ["average order", "aov", "avg order", "متوسط قيمه الطلب", "متوسط الطلب", "متوسط قيمة الطلب"],
    "margin": ["margin", "هامش"],
    "cancel": ["cancel", "cancellation", "cancelled", "canceled", "الغاء", "كنسل", "اتلغي", "اتلغت", "مرتجع", "ملغي", "ملغيه", "الملغيه", "الغاءات", "المرتجعات"],
}


@dataclass
class Answer:
    key: str                              # which template
    params: dict = field(default_factory=dict)
    table: pd.DataFrame | None = None
    chart: tuple | None = None            # (kind, x, y, title_key)
    evidence: list[str] = field(default_factory=list)
    ok: bool = True


def _n(text: str) -> str:
    t = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    return _norm(re.sub(r"[؟?!.,،:;]", " ", t))


def _tokens(q: str) -> set[str]:
    toks = set(q.split())
    for t in list(toks):
        if t.startswith("ال") and len(t) > 4:
            toks.add(t[2:])
        if t.startswith("و") and len(t) > 3:
            toks.add(t[1:])
            if t[1:].startswith("ال") and len(t) > 6:
                toks.add(t[3:])
    return toks


def _has(q: str, words: list[str]) -> bool:
    toks = _tokens(q)
    for w in words:
        wn = _norm(w)
        if " " in wn:
            if wn in q:
                return True
        elif wn in toks or any(t.startswith(wn) and len(wn) >= 3 and len(t) <= len(wn) + 2 for t in toks):
            return True
    return False


def _entity(q: str, default: str | None = None) -> str | None:
    for k, words in ENTITY.items():
        if _has(q, words):
            return k
    return default


def _metric(q: str, default: str = "revenue") -> str:
    # order matters: more specific first
    for k in ("aov", "margin", "cancel", "customers", "profit", "orders", "revenue"):
        if _has(q, METRIC[k]):
            return k
    return default


def _months_in(q: str, frame: pd.DataFrame) -> list[pd.Timestamp]:
    found = []
    toks = list(_tokens(q))
    for m, names in MONTHS.items():
        for nm in names:
            nmn = _norm(nm)
            if (" " in nmn and nmn in q) or nmn in toks or any(t == nmn or (t.startswith("ال") and t[2:] == nmn) or (len(nmn) > 3 and t.startswith(nmn)) for t in toks):
                found.append(m)
                break
    if not found or "month" not in frame:
        return []
    months = sorted(frame["month"].dropna().unique())
    out = []
    for m in found:
        cands = [x for x in months if pd.Timestamp(x).month == m]
        if cands:
            out.append(pd.Timestamp(cands[-1]))
    return out


def _number(q: str, default: int = 5) -> int:
    m = re.search(r"\b(\d{1,3})\b", q)
    if m:
        return max(1, min(int(m.group(1)), 50))
    words = {"ثلاث": 3, "ثلاثه": 3, "خمس": 5, "خمسه": 5, "عشر": 10, "عشره": 10, "three": 3, "five": 5, "ten": 10, "ثلاثة": 3, "خمسة": 5, "عشرة": 10}
    for w, v in words.items():
        if _norm(w) in q.split():
            return v
    return default


def _live(df):
    return df[~df["cancelled"]] if "cancelled" in df else df


def _need(frame: pd.DataFrame, *cols: str) -> list[str]:
    return [c for c in cols if c not in frame or frame[c].dropna().empty]


def ask(question: str, frame: pd.DataFrame) -> Answer:
    q = _n(question)
    if not q.strip() or frame.empty:
        return Answer("not_understood", ok=False)

    if _has(q, ["ملخص", "summary", "summarize", "overview", "الدنيا ماشيه", "ماشي ازاي", "الحال", "الاحوال", "عامل ايه", "حاله الشغل", "الشغل ماشي", "لخص", "اداء المتجر", "performance"]):
        return _summary(frame)
    if _has(q, ["لماذا", "ليه", "ليش", "علشان ايه", "why", "سبب", "اسباب"]) and _has(q, ["انخفض", "قلت", "نزلت", "انخفضت", "تراجع", "تراجعت", "drop", "dropped", "decrease", "decreased", "decline", "declined", "fell", "down", "lower", "نقص", "قل", "وقعت", "وقع", "هبطت", "هبط", "قلت", "نزل"]):
        return _why_drop(frame)
    if _has(q, ["تحتاج مراجعه", "مراجعه", "review", "problem", "problems", "خسر", "تخسر", "بتخسر", "بيخسر", "بيخسرنا", "خسرنا", "بتخسرنا", "بتضر", "بيضر", "خسارة", "خساره", "بتخسرنا", "عايزه تتراجع", "losing", "loss", "مشاكل", "مشكله"]) and (_entity(q, "product") == "product"):
        return _review(frame)
    if _has(q, ["توقع", "توقعات", "forecast", "predict", "prediction", "next month", "الشهر القادم", "القادم", "الشهر الجاي", "الجاي", "هنبيع", "هيبقي", "هيبقى", "هنكسب", "future"]):
        return _forecast(frame)
    if _has(q, ["شاذه", "غير طبيعيه", "anomaly", "anomalies", "unusual", "outlier", "outliers", "غريبه", "حاجه غريبه", "مش طبيعي", "مش طبيعيه", "عجيبه"]):
        return _anomalies(frame)
    months = _months_in(q, frame)
    if len(months) >= 2 and (_has(q, ["قارن", "مقارنه", "compare", "comparison", "vs", "versus", "مقابل", "بين"]) or len(months) == 2):
        return _compare_months(frame, months[0], months[1], _metric(q))
    ent = _entity(q)
    asks_rank = _has(q, ["افضل", "اعلي", "اكتر", "اكثر", "الاكثر", "اعلى", "اغلي", "احسن", "الاحسن", "اشطر", "top", "best", "highest", "biggest", "most", "leading"])
    asks_worst = _has(q, ["اسوا", "اضعف", "اقل", "الاقل", "worst", "lowest", "least", "bottom", "weakest", "ضعيف", "اوحش", "الاوحش", "وحش", "اقل حاجه"])
    if ent and (asks_rank or asks_worst or _has(q, ["مين", "من هو", "من هي", "مين", "مين اللي", "فين", "who", "which", "ما هي", "ما هو", "what are", "ايه", "اي", "أي"])) and not _has(q, ["كم عدد", "how many", "عدد"]):
        return _rank(frame, ent, _metric(q), _number(q), ascending=asks_worst and not asks_rank)
    if months and len(months) == 1:
        return _single_month(frame, months[0], _metric(q))
    if any(_has(q, v) for v in METRIC.values()):
        return _scalar(frame, _metric(q))
    return Answer("not_understood", ok=False)


# ---------------------------------------------------------------- handlers
def _scalar(frame: pd.DataFrame, metric: str) -> Answer:
    k = mt.kpis(frame)
    if metric == "profit" and np.isnan(k["profit"]):
        return Answer("unavailable", {"what": "profit", "need": "cost"}, ok=False)
    if metric == "customers" and k["customers"] is None:
        return Answer("unavailable", {"what": "customers", "need": "customer"}, ok=False)
    if metric == "cancel" and np.isnan(k["cancel_rate"]):
        return Answer("unavailable", {"what": "cancel", "need": "status"}, ok=False)
    val = {"revenue": k["revenue"], "profit": k["profit"], "orders": k["orders"], "customers": k["customers"], "aov": k["aov"],
           "margin": k["margin"], "cancel": k["cancel_rate"]}[metric]
    return Answer("scalar", {"metric": metric, "value": float(val)}, evidence=[f"rows={len(frame)}"])


def _rank(frame: pd.DataFrame, ent: str, metric: str, n: int, ascending: bool) -> Answer:
    if _need(frame, ent):
        return Answer("unavailable", {"what": ent, "need": ent}, ok=False)
    if ent == "customer":
        t = cust.customer_table(frame)
        t = t.rename(columns={"customer": "name"})
    else:
        t = mt.by_dimension(frame, ent).rename(columns={ent: "name"})
    if t.empty:
        return Answer("unavailable", {"what": ent, "need": ent}, ok=False)
    col = {"profit": "profit", "orders": "orders", "revenue": "revenue"}.get(metric, "revenue")
    if col not in t:
        return Answer("unavailable", {"what": "profit", "need": "cost"}, ok=False)
    t = t.sort_values(col, ascending=ascending).head(n)
    keep = [c for c in ("name", "revenue", "profit", "orders", "margin_pct") if c in t]
    return Answer("rank", {"entity": ent, "metric": col, "n": len(t), "worst": ascending}, table=t[keep].reset_index(drop=True),
                  chart=("bar", "name", col, ent), evidence=[f"grouped by {ent}, sorted by {col}"])


def _month_kpi(frame: pd.DataFrame, month: pd.Timestamp) -> dict:
    return mt.kpis(frame[frame["month"] == month])


def _compare_months(frame, a, b, metric):
    if _need(frame, "month"):
        return Answer("unavailable", {"what": "dates", "need": "date"}, ok=False)
    ka, kb = _month_kpi(frame, a), _month_kpi(frame, b)
    key = {"cancel": "cancel_rate", "customers": "customers"}.get(metric, metric)
    if key not in ka or ka[key] is None or (isinstance(ka[key], float) and np.isnan(ka[key])):
        return Answer("unavailable", {"what": metric, "need": "cost" if metric in ("profit", "margin") else metric}, ok=False)
    rows = []
    for lbl, kk in ((a, ka), (b, kb)):
        rows.append({"month": lbl.strftime("%Y-%m"), "revenue": kk["revenue"], "profit": kk["profit"], "orders": kk["orders"]})
    t = pd.DataFrame(rows)
    ch = mt.growth(kb[key], ka[key])
    return Answer("compare_months", {"a": a.strftime("%Y-%m"), "b": b.strftime("%Y-%m"), "metric": metric, "va": float(ka[key]), "vb": float(kb[key]), "change": float(ch)},
                  table=t, chart=("bar", "month", "revenue", "month"))


def _single_month(frame, month, metric):
    k = _month_kpi(frame, month)
    key = {"cancel": "cancel_rate"}.get(metric, metric)
    v = k.get(key)
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return Answer("unavailable", {"what": metric, "need": "cost" if metric in ("profit", "margin") else metric}, ok=False)
    return Answer("scalar_month", {"metric": metric, "value": float(v), "month": month.strftime("%Y-%m")})


def _summary(frame):
    k = mt.kpis(frame)
    facts = dict(k)
    t = mt.by_dimension(frame, "product")
    if not t.empty:
        facts["top_product"] = str(t.iloc[0]["product"])
        facts["top_product_share"] = float(t.iloc[0]["revenue"] / t["revenue"].sum() * 100)
    c = mt.by_dimension(frame, "city")
    if not c.empty:
        facts["top_city"] = str(c.iloc[0]["city"])
    review = prod.products_to_review(frame)
    facts["review_count"] = int(review["product"].nunique()) if not review.empty else 0
    an = [a for a in anom.detect_all(frame) if a.severity != "low"]
    facts["anomaly_count"] = len(an)
    if "date" in frame and frame["date"].notna().any():
        facts["start"] = frame["date"].min().strftime("%Y-%m-%d")
        facts["end"] = frame["date"].max().strftime("%Y-%m-%d")
    return Answer("summary", facts, evidence=["kpis, product and city tables, anomaly scan"])


def _why_drop(frame):
    if _need(frame, "month") or frame["month"].nunique() < 2:
        return Answer("unavailable", {"what": "trend", "need": "date"}, ok=False)
    months = sorted(frame["month"].dropna().unique())
    last_date = frame["date"].max()
    cur = pd.Timestamp(months[-1])
    # a month that is not nearly complete would fake a drop
    full = (last_date - cur).days >= 26 or (last_date + pd.Timedelta(days=1)).day == 1
    if not full and len(months) >= 3:
        cur = pd.Timestamp(months[-2])
        prev = pd.Timestamp(months[-3])
        partial_note = True
    else:
        prev = pd.Timestamp(months[-2])
        partial_note = False
    live = _live(frame)
    r_cur = float(live.loc[live["month"] == cur, "revenue"].sum())
    r_prev = float(live.loc[live["month"] == prev, "revenue"].sum())
    ch = mt.growth(r_cur, r_prev)
    if np.isnan(ch) or ch >= -1:
        return Answer("no_drop", {"cur": cur.strftime("%Y-%m"), "prev": prev.strftime("%Y-%m"), "change": float(ch), "va": r_prev, "vb": r_cur})
    drivers = []
    for dim in ("product", "city", "category"):
        if dim in live:
            a = live[live["month"] == prev].groupby(dim)["revenue"].sum()
            b = live[live["month"] == cur].groupby(dim)["revenue"].sum()
            d = (b.reindex(a.index.union(b.index), fill_value=0) - a.reindex(a.index.union(b.index), fill_value=0)).sort_values()
            for name, v in d.head(2).items():
                if v < 0:
                    drivers.append({"dimension": dim, "name": str(name), "change": float(v)})
    extra = {}
    if "order_id" in live and live["order_id"].notna().any():
        o_cur = live.loc[live["month"] == cur, "order_id"].nunique()
        o_prev = live.loc[live["month"] == prev, "order_id"].nunique()
        extra["orders_change"] = float(mt.growth(o_cur, o_prev))
        extra["aov_change"] = float(mt.growth(r_cur / max(o_cur, 1), r_prev / max(o_prev, 1)))
    if "cancelled" in frame and "status" in frame:
        cr = lambda m: float(frame.loc[frame["month"] == m, "cancelled"].mean() * 100)
        extra["cancel_cur"], extra["cancel_prev"] = cr(cur), cr(prev)
    t = pd.DataFrame(drivers)
    return Answer("why_drop", {"cur": cur.strftime("%Y-%m"), "prev": prev.strftime("%Y-%m"), "change": float(ch), "va": r_prev, "vb": r_cur,
                               "partial_note": partial_note, **extra}, table=t if not t.empty else None,
                  evidence=["monthly revenue by product, city and category, order count, average order value, cancellation rate"])


def _review(frame):
    r = prod.products_to_review(frame)
    if r.empty:
        return Answer("nothing_to_review")
    return Answer("review", {"n": int(r["product"].nunique())}, table=r)


def _forecast(frame):
    res = fc.forecast_revenue(frame)
    if res is None or res.forecast.empty:
        return Answer("unavailable", {"what": "forecast", "need": "history"}, ok=False)
    nxt = res.forecast
    total = float(nxt["forecast"].sum())
    return Answer("forecast", {"freq": res.freq, "periods": len(nxt), "total": total, "lower": float(nxt["lower"].sum()),
                               "upper": float(nxt["upper"].sum()), "mape": res.mape, "trend": res.trend_pct, "warning": res.warning,
                               "season": res.season},
                  table=nxt.assign(period=nxt["period"].dt.strftime("%Y-%m-%d")))


def _anomalies(frame):
    items = anom.detect_all(frame)[:8]
    if not items:
        return Answer("no_anomalies")
    rows = [{"kind": a.kind, "when": a.when.strftime("%Y-%m-%d") if a.when is not None else "", "subject": a.subject,
             "value": a.value, "expected": a.expected, "severity": a.severity} for a in items]
    return Answer("anomalies", {"n": len(rows)}, table=pd.DataFrame(rows))


# ---------------------------------------------------------------- facts for an optional LLM
def facts_for_llm(frame: pd.DataFrame, redact: bool = True) -> dict:
    """Aggregates only. No raw rows, no customer identifiers."""
    k = mt.kpis(frame)
    out = {"kpis": {a: (None if isinstance(b, float) and np.isnan(b) else b) for a, b in k.items()}}
    for dim in ("product", "city", "category", "payment"):
        t = mt.by_dimension(frame, dim)
        if not t.empty:
            out[f"top_{dim}"] = t.head(10)[[dim, "revenue"] + (["profit"] if "profit" in t else [])].round(2).to_dict("records")
    return out
