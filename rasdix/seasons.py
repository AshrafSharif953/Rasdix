"""Ramadan and the two Eids on the Gregorian calendar, worked out offline.

The Islamic civil (tabular) calendar is exact arithmetic, so it needs no data and no internet. The real months
start when the moon is sighted, so a date can be one day off. Checked against Egypt's Dar al-Ifta announcements:
Ramadan 2025 (1 March), Eid al-Fitr 2025 (31 March), Eid al-Fitr 2026 (20 March) and Eid al-Adha 2026 (27 May)
match; Ramadan 2026 is announced as 19 February and this gives 18 February. Treat every date as plus or minus one day.

Four flags per day, none overlapping, so each gets its own effect in the forecast:
  ramadan  the month, without its last week
  pre_eid  the 7 days before Eid al-Fitr (the last week of Ramadan) and the 7 days before Eid al-Adha
  eid      3 days of Eid al-Fitr and 4 days of Eid al-Adha
"""
from __future__ import annotations

import math
from datetime import date, timedelta

import pandas as pd

FLAGS = ("ramadan", "pre_eid", "eid")
_EPOCH = 227015                     # date.toordinal() of 1 Muharram 1 AH (civil), 16 July 622 Julian


def hijri_to_date(y: int, m: int, d: int) -> date:
    days = (y - 1) * 354 + (3 + 11 * y) // 30 + math.ceil(29.5 * (m - 1)) + (d - 1)
    return date.fromordinal(_EPOCH + days)


def _as_date(x) -> date:
    """Accept a date, a Timestamp, or an ISO string."""
    return x if type(x) is date else pd.Timestamp(x).date()


def occurrences(start, end) -> list[dict]:
    """Every Ramadan (with its Eids) that touches [start, end], each as day ranges."""
    start, end = _as_date(start), _as_date(end)
    out = []
    hy0 = int((start.year - 622) * 33 / 32) - 2
    hy1 = int((end.year - 622) * 33 / 32) + 2
    for hy in range(hy0, hy1 + 1):
        r = hijri_to_date(hy, 9, 1)
        s = hijri_to_date(hy, 10, 1)
        a = hijri_to_date(hy, 12, 10)
        occ = {"hijri": hy, "ramadan": (r, s - timedelta(days=8)), "pre_fitr": (s - timedelta(days=7), s - timedelta(days=1)),
               "fitr": (s, s + timedelta(days=2)), "pre_adha": (a - timedelta(days=7), a - timedelta(days=1)),
               "adha": (a, a + timedelta(days=3)), "start": r, "end": a + timedelta(days=3)}
        if occ["end"] >= start and occ["start"] <= end:
            out.append(occ)
    return out


def daily_flags(start, end) -> pd.DataFrame:
    """One row per day from start to end with the three flags as 0.0 or 1.0."""
    s, e = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    idx = pd.date_range(s, e, freq="D")
    f = pd.DataFrame(0.0, index=idx, columns=list(FLAGS))
    for o in occurrences(s.date(), e.date()):
        def mark(col, rng):
            a, b = pd.Timestamp(rng[0]), pd.Timestamp(rng[1])
            f.loc[(f.index >= a) & (f.index <= b), col] = 1.0
        mark("ramadan", o["ramadan"])
        mark("pre_eid", o["pre_fitr"]); mark("pre_eid", o["pre_adha"])
        mark("eid", o["fitr"]); mark("eid", o["adha"])
    return f


def period_flags(idx: pd.DatetimeIndex, freq: str) -> pd.DataFrame:
    """The flags per forecast period: the share of the period's days that fall in each season."""
    if len(idx) == 0:
        return pd.DataFrame(columns=list(FLAGS))
    lo = idx.min() - pd.Timedelta(days=40)
    hi = idx.max() + pd.Timedelta(days=40)
    d = daily_flags(lo, hi)
    if freq != "D":
        d = d.resample(freq).mean()
    return d.reindex(idx).fillna(0.0)


def in_history(start, end, min_days: int = 15) -> list[dict]:
    """The Ramadans the data really covers: at least min_days of the month inside the date range."""
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    out = []
    for o in occurrences(s.date(), e.date()):
        a, b = pd.Timestamp(o["ramadan"][0]), pd.Timestamp(o["pre_fitr"][1])
        days = (min(b, e) - max(a, s)).days + 1
        if days >= min_days:
            out.append(o)
    return out
