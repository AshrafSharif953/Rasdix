"""Forecast vs actual: what we predicted, kept until the period it predicted has real data.

A forecast nobody scores cannot earn trust. Every time a forecast is shown, the periods it predicts are
written to a small JSON file in the data folder. When the file later covers one of those periods, the
difference is computed and shown next to the forecast, so the user can see whether the number earned
its place. Only the aggregate revenue we predicted is stored - no rows, no customers, no file name -
and nothing leaves the machine.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pandas as pd

from . import paths

MAX_ENTRIES = 40


def _path() -> Path:
    return paths.data_dir() / "forecast_ledger.json"


def _key(period) -> str:
    """One spelling for a period, so a stored forecast can find its actual later."""
    try:
        return pd.Timestamp(period).strftime("%Y-%m-%d")
    except Exception:
        return str(period)


def load() -> list[dict]:
    """Every forecast we remember. A broken or missing file reads as none, never as an error."""
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [e for e in data if isinstance(e, dict) and isinstance(e.get("forecast"), dict)]


def _save(entries: list[dict]) -> None:
    path = _path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        paths.replace_with_retry(tmp, path)
    except OSError:
        pass                      # a read-only folder must never stop a forecast from showing


def record(freq: str, periods, values, method: str = "") -> dict | None:
    """Remember what we predicted. One entry per (frequency, first predicted period)."""
    periods = [_key(p) for p in periods]
    values = [float(v) for v in values]
    if not periods or len(periods) != len(values):
        return None
    forecast = dict(zip(periods, values))
    entries = load()
    for e in entries:
        if e.get("freq") == freq and e.get("forecast", {}).get(periods[0]) is not None:
            if e["forecast"] == forecast and e.get("method") == method:
                return e                       # nothing changed: do not rewrite the file
            e["forecast"] = forecast
            e["method"] = method
            e["made_at"] = time.strftime("%Y-%m-%d %H:%M")
            _save(entries)
            return e
    entry = {"made_at": time.strftime("%Y-%m-%d %H:%M"), "freq": freq, "method": method, "forecast": forecast}
    entries.append(entry)
    _save(entries[-MAX_ENTRIES:])
    return entry


def evaluate(history: pd.DataFrame | None) -> dict:
    """Compare every predicted period the file now covers with what actually happened.

    Returns the scored rows plus two plain measures: MAE (average absolute error, in money) and WAPE
    (total absolute error over total actual, as a percentage) - the second is the one to read when the
    periods differ in size.
    """
    empty = {"n": 0, "mae": None, "wape": None, "rows": []}
    if history is None or history.empty or "period" not in history.columns or "actual" not in history.columns:
        return empty
    actual = {}
    for p, v in zip(history["period"], history["actual"]):
        if pd.notna(v):
            actual[_key(p)] = float(v)
    if not actual:
        return empty
    rows = []
    for entry in load():
        for period, predicted in entry["forecast"].items():
            if period in actual:
                got = actual[period]
                err = abs(predicted - got)
                rows.append({"period": period, "predicted": float(predicted), "actual": got,
                             "err_pct": (err / abs(got) * 100.0) if got else None})
    if not rows:
        return empty
    rows.sort(key=lambda r: r["period"])
    total_actual = sum(abs(r["actual"]) for r in rows)
    return {"n": len(rows),
            "mae": sum(abs(r["predicted"] - r["actual"]) for r in rows) / len(rows),
            "wape": (sum(abs(r["predicted"] - r["actual"]) for r in rows) / total_actual * 100.0) if total_actual else None,
            "rows": rows}
