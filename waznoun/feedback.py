"""The one-time rating question, asked after the first report the user builds.

Nothing is sent anywhere: the answer is written next to the app's saved work, so it survives a restart
and the user can read it again in Settings. The developer only ever sees it if the user chooses to paste
it into the feedback page, which the app says plainly when the question is shown.

It is asked after the first report, and if the user picks "later" it comes back after the next report,
at most MAX_ASKS times, and then it stops for good. An answer also stops it for good.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import paths

MAX_ASKS = 3


def _path() -> Path:
    return paths.data_dir() / "rating.json"


def load() -> dict:
    """What this machine remembers about the question. Never raises: a broken file reads as empty."""
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> None:
    path = _path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        paths.replace_with_retry(tmp, path)
    except OSError:
        pass                      # a read-only folder must never stop a report from being made


def report_made() -> int:
    """One more report built by this user. Returns how many so far."""
    data = load()
    data["reports"] = int(data.get("reports") or 0) + 1
    if not data.get("first_report_at"):
        data["first_report_at"] = time.strftime("%Y-%m-%d %H:%M")
    _save(data)
    return data["reports"]


def should_ask() -> bool:
    """Whether the rating question belongs on the screen right now."""
    data = load()
    if int(data.get("stars") or 0) > 0:
        return False                                  # answered: never ask again
    asks = int(data.get("asks") or 0)
    if asks >= MAX_ASKS:
        return False                                  # said "later" often enough
    # at most once per report: "later" hides it until the next report, not for one frame
    return asks < int(data.get("reports") or 0)


def save_rating(stars: int, note: str = "") -> dict:
    """Store the answer. Returns the stored record."""
    stars = max(1, min(5, int(stars)))
    data = load()
    data["stars"] = stars
    data["note"] = str(note or "").strip()[:500]
    data["answered_at"] = time.strftime("%Y-%m-%d %H:%M")
    _save(data)
    return data


def dismiss() -> dict:
    """'Later': come back after the next report, up to MAX_ASKS times."""
    data = load()
    data["asks"] = int(data.get("asks") or 0) + 1
    data["last_ask_at"] = time.strftime("%Y-%m-%d %H:%M")
    _save(data)
    return data
