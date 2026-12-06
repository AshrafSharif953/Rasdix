"""Saved import profiles: the same file shape next month does not need the mapping done again.

A company exports from the same system every month, so the headers are the same every month. Doing the
mapping by hand each time is the step people skip, and a skipped mapping is how the wrong column becomes
"revenue". A profile is just the mapping that worked last time, kept under a name the user chose.

Nothing here reads the file: a profile holds column names, the date order and the currency, never data.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import paths

FILE = "import_profiles.json"
MAX_PROFILES = 40


def _file() -> Path:
    return paths.data_dir() / FILE


def load() -> dict[str, dict]:
    """Every saved profile, name -> profile. A broken file reads as no profiles, never as a crash."""
    try:
        raw = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    # one damaged entry must not take the whole page down with it
    return {str(k): v for k, v in raw.items() if isinstance(v, dict)}


def _write(data: dict[str, dict]) -> Path:
    target = paths.ensure(paths.data_dir()) / FILE
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(target)
    return target


def names() -> list[str]:
    """Saved names, most recently saved first."""
    data = load()
    return [n for n, p in sorted(data.items(), key=lambda kv: -float(kv[1].get("saved", 0)))]


def save(name: str, mapping: dict, dayfirst: bool | None = None, currency: str = "", kind: str = "sales") -> Path:
    """Keep this mapping under a name. An existing name is replaced, which is how a profile is corrected."""
    name = (name or "").strip()
    if not name:
        raise ValueError("empty_name")
    data = load()
    if name not in data and len(data) >= MAX_PROFILES:
        # drop the oldest, so the file cannot grow without limit
        oldest = min(data.items(), key=lambda kv: float(kv[1].get("saved", 0)))[0]
        data.pop(oldest, None)
    data[name] = {
        "mapping": {k: v for k, v in (mapping or {}).items() if v},
        "dayfirst": dayfirst,
        "currency": currency or "",
        "kind": kind or "sales",
        "saved": time.time(),
    }
    return _write(data)


def delete(name: str) -> Path:
    data = load()
    data.pop((name or "").strip(), None)
    return _write(data)


def get(name: str) -> dict | None:
    return load().get((name or "").strip())


def apply(profile: dict, columns) -> dict[str, str]:
    """The profile's mapping, keeping only the columns this file actually has.

    A profile saved on a file with an extra column must not point the app at a column that is not there.
    """
    have = set(columns)
    return {k: v for k, v in (profile or {}).get("mapping", {}).items() if v in have}


def match(columns) -> tuple[str | None, float]:
    """The saved profile that fits this file best: (name, share of the profile's columns present).

    Ties go to the most recently saved profile, because that is the one the user used last.
    """
    cols = set(columns)
    best, best_share, best_saved = None, 0.0, -1.0
    for name, prof in load().items():
        mapped = [v for v in (prof.get("mapping") or {}).values() if v]
        if not mapped:
            continue
        share = sum(1 for v in mapped if v in cols) / len(mapped)
        saved = float(prof.get("saved", 0) or 0)
        if share > best_share or (share == best_share and saved > best_saved):
            best, best_share, best_saved = name, share, saved
    return best, round(best_share, 3)
