"""Currency conversion with rates the user types in.

Nothing is fetched from the internet and no rate is ever invented: if a currency has no rate, the numbers stay
separate per currency and the page says which rate is missing.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

MONEY = ("revenue", "price", "cost", "profit")


def parse_rates(text: str) -> tuple[dict[str, float], list[str]]:
    """Read a small table of rates: one currency per line, code then what one unit is worth in the base currency.

    Accepts "USD 48.5", "USD,48.5", "USD = 48.5" and "USD;48.5". Returns ({code: rate}, [lines that made no sense]).
    """
    rates: dict[str, float] = {}
    bad: list[str] = []
    for raw in str(text or "").splitlines():
        line = raw.strip().replace(",", " ").replace("=", " ").replace(";", " ").replace("\t", " ")
        if not line:
            continue
        parts = [p for p in line.split(" ") if p]
        if len(parts) == 1 and re.fullmatch(r"[A-Za-z]{2,5}", parts[0]):
            continue                      # just the code, waiting for a number: not an error
        if len(parts) != 2:
            bad.append(raw.strip())
            continue
        code, value = parts[0].upper(), parts[1]
        try:
            rate = float(value)
        except ValueError:
            bad.append(raw.strip())
            continue
        if not np.isfinite(rate) or rate <= 0:
            bad.append(raw.strip())
            continue
        rates[code] = rate
    return rates, bad


def codes_in(frame: pd.DataFrame | None) -> list[str]:
    if frame is None or "currency" not in frame:
        return []
    c = frame["currency"].fillna("").astype(str)
    c = c[c != ""]
    return [k for k in c.value_counts().index]


def missing_rates(frame: pd.DataFrame | None, base: str, rates: dict[str, float]) -> list[str]:
    """Currencies in the file that have no rate yet (the base currency never needs one)."""
    return sorted(c for c in codes_in(frame) if c and c != base and c not in rates)


def convert(frame: pd.DataFrame | None, base: str, rates: dict[str, float]) -> pd.DataFrame | None:
    """Every money column into the base currency. Returns None when a currency has no rate: never guess one."""
    if frame is None or not base or "currency" not in frame:
        return None
    if missing_rates(frame, base, rates):
        return None
    out = frame.copy()
    codes = out["currency"].fillna("").astype(str)
    factor = codes.map(lambda c: 1.0 if (not c or c == base) else float(rates[c]))
    out["fx_rate"] = factor
    for col in MONEY:
        if col in out:
            out[col] = pd.to_numeric(out[col], errors="coerce") * factor
    out["currency"] = base
    return out
