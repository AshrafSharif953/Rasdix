"""Data trust: how far the numbers can be trusted, and how fresh they are."""
from __future__ import annotations

import pandas as pd


def as_of(df: pd.DataFrame):
    """Last date the data actually covers."""
    if df is None or "date" not in df or df["date"].isna().all():
        return None
    return df["date"].max()


def days_stale(df: pd.DataFrame, today=None) -> int | None:
    last = as_of(df)
    if last is None:
        return None
    ref = pd.Timestamp(today) if today is not None else pd.Timestamp.utcnow().tz_localize(None)
    return max((ref.normalize() - pd.Timestamp(last).normalize()).days, 0)


def checks(df: pd.DataFrame, raw: pd.DataFrame | None = None) -> list[dict]:
    """Each check: key, level (ok/warn/bad), value, weight."""
    out = []
    n = len(df) if df is not None else 0
    if n == 0:
        return [{"key": "trust_empty", "level": "bad", "value": "0", "weight": 100}]

    # 1. duplicates: exact repeated rows in the source file
    dup = 0
    if raw is not None and len(raw):
        dup = int(raw.duplicated().sum())
    out.append({"key": "trust_dupes", "level": "ok" if dup == 0 else ("warn" if dup < max(3, n * 0.01) else "bad"),
                "value": f"{dup:,}", "weight": 20})

    # 2. missing critical fields
    crit = [c for c in ("date", "revenue") if c in df]
    miss = 0
    for c in crit:
        miss += int(df[c].isna().sum())
    out.append({"key": "trust_missing", "level": "ok" if miss == 0 else ("warn" if miss < max(3, n * 0.02) else "bad"),
                "value": f"{miss:,}", "weight": 25})

    # 3. date coverage: a single day cannot support trends
    days = int(df["date"].dt.normalize().nunique()) if "date" in df and df["date"].notna().any() else 0
    out.append({"key": "trust_coverage", "level": "ok" if days >= 60 else ("warn" if days >= 14 else "bad"),
                "value": f"{days:,}", "weight": 25})

    # 4. freshness
    st = days_stale(df)
    out.append({"key": "trust_fresh", "level": "ok" if (st is not None and st <= 7) else ("warn" if (st is not None and st <= 45) else "bad"),
                "value": f"{st:,}" if st is not None else "-", "weight": 15})

    # 5. impossible values: negative revenue or quantity
    bad_vals = 0
    for c in ("revenue", "quantity"):
        if c in df:
            bad_vals += int((df[c] < 0).sum())
    out.append({"key": "trust_negative", "level": "ok" if bad_vals == 0 else ("warn" if bad_vals < max(3, n * 0.01) else "bad"),
                "value": f"{bad_vals:,}", "weight": 15})
    return out


def score(items: list[dict]) -> int:
    """0-100: start at 100 and subtract weighted penalties for each problem."""
    total = 0.0
    for it in items:
        if it["level"] == "bad":
            total += it["weight"]
        elif it["level"] == "warn":
            total += it["weight"] * 0.4
    return int(max(0, min(100, round(100 - total))))


def headline(sc: int, lang: str = "en") -> str:
    if sc >= 85:
        return "high" if lang == "en" else "عالية"
    if sc >= 65:
        return "medium" if lang == "en" else "متوسطة"
    return "low" if lang == "en" else "ضعيفة"
