"""Shop tools for small owners: daily WhatsApp summary, slow stock, reorder list, best weekdays, monthly goal, cash outlook.

All offline and rule based. Output text is ready to copy into WhatsApp; nothing is sent anywhere.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

AR_DAYS = ["الاتنين", "التلات", "الأربع", "الخميس", "الجمعة", "السبت", "الحد"]
EN_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _live(df):
    return df[~df["cancelled"]] if "cancelled" in df else df


def _fmt(v):
    return f"{v:,.0f}"


def daily_summary(df: pd.DataFrame, lang: str = "ar", currency: str = "") -> str:
    live = _live(df)
    day = live["date"].dt.normalize().max()
    d = live[live["date"].dt.normalize() == day]
    prev = live[live["date"].dt.normalize() == day - pd.Timedelta(days=1)]
    rev, prv = float(d["revenue"].sum()), float(prev["revenue"].sum())
    orders = d["order_id"].nunique() if "order_id" in d else len(d)
    ch = (rev - prv) / prv * 100 if prv else None
    top = d.groupby("product")["revenue"].sum().sort_values(ascending=False).head(3) if "product" in d else pd.Series(dtype=float)
    lines = []
    ar = lang == "ar"
    if ar and currency.upper() == "EGP":
        currency = "ج.م"
    dstr = f"{day:%d/%m/%Y}"
    lines.append(f"■ {'ملخص مبيعات يوم' if ar else 'Sales summary for'} " + (f"\u2066{dstr}\u2069" if ar else dstr))
    lines.append(f"{'المبيعات' if ar else 'Sales'}: {_fmt(rev)} {currency}".strip())
    lines.append(f"{'عدد الطلبات' if ar else 'Orders'}: {orders}")
    if ch is not None:
        arrow = "▲" if ch >= 0 else "▼"
        lines.append(f"{arrow} {'مقارنة بإمبارح' if ar else 'vs previous day'}: {ch:+.0f}%")
    if "profit" in d and d["profit"].notna().any():
        lines.append(f"{'الربح' if ar else 'Profit'}: {_fmt(d['profit'].sum())} {currency}".strip())
    if len(top):
        lines.append(("أكتر المنتجات: " if ar else "Top products: ") + "، ".join(f"{k} ({_fmt(v)})" for k, v in top.items()) if ar
                     else "Top products: " + ", ".join(f"{k} ({_fmt(v)})" for k, v in top.items()))
    if "profit" in d and "product" in d:
        loss = d.groupby("product")["profit"].sum()
        loss = loss[loss < 0].sort_values().head(2)
        for k, v in loss.items():
            lines.append(f"● {'خسارة في' if ar else 'Loss on'} {k}: {_fmt(abs(v))} {currency}".strip())
    return "\n".join(lines)


def stock_tools(df: pd.DataFrame, days: int = 30) -> pd.DataFrame:
    """Per product: sold in the last `days`, daily rate, weeks since last sale, flag slow or fast."""
    live = _live(df)
    end = live["date"].max()
    recent = live[live["date"] > end - pd.Timedelta(days=days)]
    qty = "quantity" if "quantity" in live else None
    base = live.groupby("product").agg(last_sale=("date", "max"), total_rev=("revenue", "sum"))
    if qty:
        base["sold_recent"] = recent.groupby("product")[qty].sum()
    else:
        base["sold_recent"] = recent.groupby("product")["revenue"].count()
    base["sold_recent"] = base["sold_recent"].fillna(0)
    base["per_day"] = base["sold_recent"] / days
    base["days_since_sale"] = (end - base["last_sale"]).dt.days
    med = base["per_day"].median()
    base["flag"] = np.where(base["days_since_sale"] >= 30, "slow",
                            np.where(base["per_day"] >= med * 1.5, "fast", "normal"))
    # suggested reorder for one week of cover, only fast movers
    base["reorder_7d"] = np.where(base["flag"] == "fast", np.ceil(base["per_day"] * 7), 0).astype(int)
    return base.reset_index().sort_values("sold_recent")


def best_days(df: pd.DataFrame, lang: str = "ar") -> pd.DataFrame:
    live = _live(df)
    g = live.groupby(live["date"].dt.day_of_week)["revenue"].sum().reindex(range(7), fill_value=0)
    out = pd.DataFrame({"day": [(AR_DAYS if lang == "ar" else EN_DAYS)[i] for i in range(7)], "revenue": g.values})
    if live["date"].dt.hour.nunique() > 1:  # real times exist
        h = live.groupby(live["date"].dt.hour)["revenue"].sum()
        out.attrs["peak_hour"] = int(h.idxmax())
    return out


def goal_progress(df: pd.DataFrame, target: float) -> dict:
    live = _live(df)
    end = live["date"].max()
    m = live[(live["date"].dt.year == end.year) & (live["date"].dt.month == end.month)]
    got = float(m["revenue"].sum())
    dim = end.days_in_month
    elapsed = end.day
    pace = got / elapsed * dim if elapsed else 0
    return {"got": got, "target": target, "pct": got / target * 100 if target else 0, "pace": pace,
            "days_left": dim - elapsed, "need_per_day": max(target - got, 0) / max(dim - elapsed, 1), "month": f"{end:%Y-%m}"}


def cash_outlook(df: pd.DataFrame, fixed_costs: float = 0.0, days: int = 30) -> dict:
    """Plain 30-day outlook: expected profit from recent daily average minus fixed monthly costs."""
    live = _live(df)
    end = live["date"].max()
    last = live[live["date"] > end - pd.Timedelta(days=days)]
    prof_col = "profit" if "profit" in live and live["profit"].notna().any() else "revenue"
    daily = last.groupby(last["date"].dt.normalize())[prof_col].sum()
    daily = daily.reindex(pd.date_range(end - pd.Timedelta(days=days - 1), end).normalize(), fill_value=0)
    mean, sd = float(daily.mean()), float(daily.std() or 0)
    exp = mean * 30 - fixed_costs
    spread = sd * np.sqrt(30)
    return {"basis": prof_col, "expected": exp, "low": exp - 1.28 * spread, "high": exp + 1.28 * spread, "daily": mean}


def price_sim(df: pd.DataFrame, product: str, change_pct: float, elasticity: float = -1.0) -> dict:
    """What if the price of one product moves by change_pct? Volume reacts with a simple elasticity (default -1)."""
    live = _live(df)
    p = live[live["product"] == product]
    rev, prof = float(p["revenue"].sum()), float(p["profit"].sum()) if "profit" in p else float("nan")
    cost = rev - prof if prof == prof else float("nan")
    k = 1 + change_pct / 100
    vol = max(1 + elasticity * change_pct / 100, 0)
    new_rev = rev * k * vol
    new_cost = cost * vol
    return {"rev": rev, "profit": prof, "new_rev": new_rev, "new_profit": new_rev - new_cost if cost == cost else float("nan"), "vol_pct": (vol - 1) * 100}


def expected_today(df: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    """Customers whose usual gap between orders says they are due to come back around now."""
    live = _live(df)
    if "customer_id" not in live:
        return pd.DataFrame()
    days = live.groupby(["customer_id", live["date"].dt.normalize()]).size().reset_index()[["customer_id", "date"]]
    g = days.sort_values("date").groupby("customer_id")["date"].agg(list)
    end = live["date"].max().normalize()
    rows = []
    for cid, ds in g.items():
        if len(ds) < 3:
            continue
        gap = float(np.median(np.diff(ds)) / np.timedelta64(1, "D"))
        since = (end - ds[-1]).days
        if gap > 0 and since >= gap and since <= gap * 2.5:
            rows.append({"customer": cid, "usual_gap_days": round(gap), "days_since": since, "orders": len(ds)})
    return pd.DataFrame(rows).sort_values("orders", ascending=False).head(limit) if rows else pd.DataFrame()


def quality_report(df: pd.DataFrame) -> dict:
    """Counts of common data problems. Does not change the data."""
    out = {"dupes": int(df.duplicated().sum())}
    neg = 0
    for c in ("quantity", "unit_price", "revenue"):
        if c in df:
            neg += int((pd.to_numeric(df[c], errors="coerce") < 0).sum())
    out["neg"] = neg
    miss = pd.Series(False, index=df.index)
    for c in ("product", "date", "revenue"):
        if c in df:
            miss |= df[c].isna()
    out["missing"] = int(miss.sum())
    out["outliers"] = 0
    if "revenue" in df:
        r = pd.to_numeric(df["revenue"], errors="coerce").dropna()
        if len(r) > 20:
            q1, q3 = r.quantile([.25, .75])
            out["outliers"] = int((r > q3 + 6 * (q3 - q1)).sum())
    out["total"] = sum(out.values())
    return out
