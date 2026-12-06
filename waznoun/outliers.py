"""Outliers in the money and quantity columns, and what to do about them.

A row far outside its column's normal range is either a real event (a wholesale order) or a typing mistake. The
app never decides alone: it shows the rows and the normal range, and the user picks keep, cap, median or delete.
Every change is logged, and the original frame is never touched.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

COLUMNS = ("revenue", "price", "cost", "profit", "quantity")
ACTIONS = ("keep", "clip", "median", "drop")
MIN_ROWS = 20          # below this, "far from normal" has no meaning


@dataclass
class Outlier:
    column: str
    count: int
    low: float
    high: float
    examples: list = field(default_factory=list)


def bounds(s: pd.Series, k: float = 3.0) -> tuple[float, float]:
    """Tukey fences with a wide k, so only genuinely extreme values are flagged.

    A column where most rows share one value has no spread between the quartiles, so the fences fall back to the
    median absolute deviation and then to the standard deviation. Without that, a single 100,000 next to thirty
    10s would look normal.
    """
    s = pd.to_numeric(s, errors="coerce").dropna()
    if s.empty:
        return (float("nan"), float("nan"))
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    if np.isfinite(iqr) and iqr > 0:
        return float(q1 - k * iqr), float(q3 + k * iqr)
    med = float(s.median())
    scale = 1.4826 * float((s - med).abs().median())
    if not np.isfinite(scale) or scale <= 0:
        scale = float(s.std(ddof=0))
    if not np.isfinite(scale) or scale <= 0:
        return (float("nan"), float("nan"))
    return med - k * scale, med + k * scale


def find_outliers(frame: pd.DataFrame, columns=None, k: float = 3.0) -> list[Outlier]:
    out: list[Outlier] = []
    if frame is None or len(frame) < MIN_ROWS:
        return out
    for c in columns or COLUMNS:
        if c not in frame.columns:
            continue
        s = pd.to_numeric(frame[c], errors="coerce")
        if s.notna().sum() < MIN_ROWS:
            continue
        lo, hi = bounds(s, k)
        if not (np.isfinite(lo) and np.isfinite(hi)) or hi <= lo:
            continue
        mask = (s < lo) | (s > hi)
        n = int(mask.sum())
        if n:
            out.append(Outlier(c, n, lo, hi, [float(v) for v in s[mask].head(5)]))
    return out


def apply_outliers(frame: pd.DataFrame, choices: dict, k: float = 3.0) -> tuple[pd.DataFrame, list[str]]:
    """choices: {column: 'keep'|'clip'|'median'|'drop'}. Returns the new frame and one log line per column."""
    df = frame.copy()
    log: list[str] = []
    for c, act in (choices or {}).items():
        if c not in df.columns or act not in ("clip", "median", "drop"):
            continue
        s = pd.to_numeric(df[c], errors="coerce")
        lo, hi = bounds(s, k)
        if not (np.isfinite(lo) and np.isfinite(hi)) or hi <= lo:
            continue
        mask = (s < lo) | (s > hi)
        n = int(mask.sum())
        if not n:
            continue
        if act == "drop":
            df = df.loc[~mask].copy()
        elif act == "clip":
            df[c] = s.clip(lower=lo, upper=hi)
        else:                                  # median of the rows that are not outliers
            med = float(s[~mask].median())
            df[c] = s.where(~mask, med)
        log.append(f"outlier:{c}:{act}:{n}")
    return df, log
