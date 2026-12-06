"""Data cleaning: detect problems, propose fixes, apply only what the user approves.

The original frame is never modified. Every function returns a new frame plus a log.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import loader, names, schema


@dataclass
class Issue:
    key: str            # translation key
    count: int
    column: str | None = None
    detail: str = ""
    fixable: bool = True
    examples: list = field(default_factory=list)


def _canon_text(s: pd.Series) -> pd.Series:
    """One key per name: spaces, case and Arabic letter forms are not a difference."""
    return s.map(names.norm).astype("string")


_RETURN_WORDS = schema.RETURN_WORDS      # one list, so cleaning and the totals agree on what a return is


def _return_like(df: pd.DataFrame) -> pd.Series:
    """True for rows that are a genuine return: a return/refund status, or revenue and quantity both negative."""
    out = pd.Series(False, index=df.index)
    if "status" in df:
        st_ = df["status"].astype("string").str.lower().fillna("")
        out |= st_.map(lambda v: any(w in v for w in _RETURN_WORDS)).astype(bool)
    if "revenue" in df and "quantity" in df:
        out |= (df["revenue"] < 0) & (df["quantity"] < 0)
    return out


def detect_issues(frame: pd.DataFrame) -> list[Issue]:
    issues: list[Issue] = []
    n = len(frame)
    if n == 0:
        return issues
    # missing values per column
    for c in frame.columns:
        if c in ("month", "cancelled"):
            continue
        miss = int(frame[c].isna().sum())
        if miss and c != "date":
            issues.append(Issue("missing_values", miss, c))
    # duplicates (full-row duplicates on business columns)
    cols = [c for c in frame.columns if c not in ("month",)]
    dups = int(frame.duplicated(subset=cols).sum())
    if dups:
        issues.append(Issue("duplicate_rows", dups))
    # dates
    if "date" in frame:
        bad = int(frame["date"].isna().sum())
        if bad:
            issues.append(Issue("bad_dates", bad, "date"))
        valid = frame["date"].dropna()
        if len(valid):
            future = int((valid > pd.Timestamp.today() + pd.Timedelta(days=1)).sum())
            if future:
                issues.append(Issue("future_dates", future, "date", fixable=False))
            old = int((valid < pd.Timestamp("2000-01-01")).sum())
            if old:
                issues.append(Issue("old_dates", old, "date", fixable=False))
    # unrealistic numbers
    for c in ("price", "revenue", "quantity"):
        if c in frame:
            neg = int(((frame[c] < 0) & ~_return_like(frame)).sum())   # genuine returns are not data errors
            zero = int((frame[c] == 0).sum())
            if neg:
                issues.append(Issue("negative_values", neg, c))
            if zero and c != "quantity":
                issues.append(Issue("zero_values", zero, c, fixable=False))
    if schema.RETURN_FIX_COL in frame:
        fixed = int(frame[schema.RETURN_FIX_COL].fillna(False).sum())
        if fixed:
            # a return written with a positive amount: counted as money back, and said out loud
            issues.append(Issue("return_positive", fixed, "revenue", fixable=False))
    if "discount" in frame:
        neg = int((frame["discount"] < 0).sum())
        if neg:
            issues.append(Issue("discount_negative", neg, "discount", fixable=False))
        if "revenue" in frame:
            over = int(((frame["discount"] > frame["revenue"]) & (frame["revenue"] > 0) & frame["discount"].notna()).sum())
            if over:
                # a discount bigger than the sale it sits on: either a credit note or a column that is not a discount
                issues.append(Issue("discount_above_revenue", over, "discount", fixable=False))
    if "stock" in frame:
        neg_stock = int((frame["stock"] < 0).sum())
        if neg_stock:
            issues.append(Issue("stock_negative", neg_stock, "stock", fixable=False))
    if "cost" in frame and "revenue" in frame:
        weird = int(((frame["cost"] > frame["revenue"] * 3) & (frame["revenue"] > 0)).sum())
        if weird:
            issues.append(Issue("cost_above_price", weird, "cost", fixable=False))
    # outliers on revenue (very conservative: 10x the 99th percentile)
    if "revenue" in frame and frame["revenue"].notna().sum() > 20:
        q99 = frame["revenue"].quantile(0.99)
        out = int((frame["revenue"] > q99 * 10).sum()) if q99 > 0 else 0
        if out:
            issues.append(Issue("extreme_values", out, "revenue", fixable=False))
    # inconsistent category / product / city spellings
    for c in ("category", "product", "city", "payment", "status"):
        if c in frame:
            groups = _variant_groups(frame[c])
            if groups:
                ex = [" / ".join(g[:3]) for g in groups[:3]]
                issues.append(Issue("inconsistent_names", len(groups), c, examples=ex))
    # mixed types: numeric columns with stray text were parsed to NaN; report big shortfalls in missing
    return issues


def _variant_groups(s: pd.Series) -> list[list[str]]:
    vals = s.dropna().astype(str)
    if vals.empty:
        return []
    counts = vals.value_counts()
    key = _canon_text(pd.Series(counts.index))
    groups: dict[str, list[str]] = {}
    for orig, k in zip(counts.index, key):
        groups.setdefault(k, []).append(orig)
    return [g for g in groups.values() if len(g) > 1]


def apply_cleaning(frame: pd.DataFrame, actions: dict) -> tuple[pd.DataFrame, list[str]]:
    """actions keys: drop_duplicates, drop_missing_dates, fill_missing_text (str), drop_missing_revenue,
    fix_negative ('abs'|'drop'|None), unify_names (list of columns), trim_text, fill_cost_with_median."""
    df = frame.copy()
    log: list[str] = []
    if actions.get("trim_text"):
        for c in df.columns:
            if loader.is_text_dtype(df[c].dtype):
                before_vals = df[c].astype("string")
                after_vals = before_vals.str.strip()
                changed = int((after_vals != before_vals).fillna(False).sum())
                df[c] = after_vals
                if changed:
                    log.append(f"trim_text:{c}:{changed}")   # only a real change goes in the log
    if actions.get("unify_names"):
        for c in actions["unify_names"]:
            if c not in df:
                continue
            counts = df[c].value_counts()
            mapping = {}
            for g in _variant_groups(df[c]):
                canon = max(g, key=lambda v: counts.get(v, 0))
                for v in g:
                    mapping[v] = canon
            if mapping:
                df[c] = df[c].map(lambda v: mapping.get(v, v)).astype("string")
                log.append(f"unify_names:{c}:{len(mapping)}")
    if actions.get("drop_duplicates"):
        cols = [c for c in df.columns if c != "month"]
        before = len(df)
        df = df.drop_duplicates(subset=cols)
        log.append(f"drop_duplicates:{before - len(df)}")
    if actions.get("drop_missing_dates") and "date" in df:
        before = len(df)
        df = df[df["date"].notna()]
        log.append(f"drop_missing_dates:{before - len(df)}")
    if actions.get("drop_missing_revenue") and "revenue" in df:
        before = len(df)
        df = df[df["revenue"].notna()]
        log.append(f"drop_missing_revenue:{before - len(df)}")
    mode = actions.get("fix_negative")
    if mode in ("abs", "drop"):
        # a return is real money going back, not a typo: rows that look like returns keep their sign
        is_return = _return_like(df)
        for c in ("price", "revenue", "quantity"):
            if c in df:
                neg = (df[c] < 0) & ~is_return
                kept = int(((df[c] < 0) & is_return).sum())
                if kept:
                    log.append(f"kept_returns:{c}:{kept}")
                if neg.any():
                    if mode == "abs":
                        df.loc[neg, c] = df.loc[neg, c].abs()
                    else:
                        df = df[~neg]
                    log.append(f"fix_negative:{c}:{int(neg.sum())}")
    if actions.get("fill_missing_text"):
        for c in ("category", "city", "payment", "customer", "product"):
            if c in df and df[c].isna().any():
                df[c] = df[c].fillna(actions["fill_missing_text"])
                log.append(f"fill_missing_text:{c}")
    if "date" in df:
        df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    return df.reset_index(drop=True), log


AUTO_STEPS = (
    ("trim_text", {"trim_text": True}),
    ("drop_duplicates", {"drop_duplicates": True}),
    ("drop_missing_dates", {"drop_missing_dates": True}),
    ("drop_missing_revenue", {"drop_missing_revenue": True}),
    ("fix_negative", {"fix_negative": "abs"}),
    ("unify_names", {"unify_names": ["category", "product", "city", "payment", "status"]}),
)
NAME_COLUMNS = ("category", "product", "city", "payment", "status")


def auto_clean(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[dict], list[str]]:
    """Run the rules that need no human decision, in order, and report exactly what each one changed.

    The steps: trim spaces, drop exact duplicate rows, drop rows with no usable date, drop rows with no revenue,
    turn stray negative values positive (genuine returns are left alone), and unify spellings of the same name.
    Nothing that changes a money figure is silent: every step is listed with the row count before and after.
    """
    report: list[dict] = []
    log_all: list[str] = []
    cur = frame.copy()
    names = [c for c in NAME_COLUMNS if c in cur.columns]
    for key, act in AUTO_STEPS:
        if key == "unify_names":
            if not names:
                continue
            act = {"unify_names": names}
        before = len(cur)
        cur, log = apply_cleaning(cur, act)
        removed = before - len(cur)
        if log or removed:
            real = [l for l in log if not l.endswith(":0")]
            report.append({"key": key, "before": before, "after": len(cur), "removed": removed, "log": real})
            log_all += real
    return cur, report, log_all


def health_score(frame: pd.DataFrame) -> tuple[int, dict[str, float]]:
    """0-100 data health score with the components that drive it."""
    n = len(frame)
    if n == 0:
        return 0, {}
    core = [c for c in ("date", "revenue", "product", "customer", "city", "cost") if c in frame]
    completeness = 1 - (frame[core].isna().sum().sum() / (n * max(len(core), 1))) if core else 0.0
    cols = [c for c in frame.columns if c != "month"]
    uniqueness = 1 - frame.duplicated(subset=cols).mean()
    valid = 1.0
    bad = 0
    for c in ("price", "revenue", "quantity"):
        if c in frame:
            bad += int((frame[c] < 0).sum())
    if "date" in frame:
        bad += int((frame["date"].dropna() > pd.Timestamp.today() + pd.Timedelta(days=1)).sum())
    valid = 1 - min(bad / n, 1)
    names = 1.0
    chk = [c for c in ("category", "product", "city") if c in frame]
    if chk:
        incons = sum(len(_variant_groups(frame[c])) / max(frame[c].nunique(), 1) for c in chk) / len(chk)
        names = 1 - min(incons * 2, 1)
    richness = min(len([c for c in ("date", "revenue", "product", "customer", "city", "cost", "category", "payment", "status", "order_id") if c in frame]) / 8, 1)
    parts = {"completeness": completeness, "uniqueness": uniqueness, "validity": valid, "consistency": names, "richness": richness}
    w = {"completeness": 0.30, "uniqueness": 0.15, "validity": 0.25, "consistency": 0.15, "richness": 0.15}
    score = int(round(100 * sum(parts[k] * w[k] for k in parts)))
    return max(0, min(100, score)), {k: round(v * 100, 1) for k, v in parts.items()}
