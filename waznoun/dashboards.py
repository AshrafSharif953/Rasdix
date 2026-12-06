"""User-built dashboards: a short list of widgets saved with the project.

Each widget is a plain dict so it survives a restart exactly as it was built:
{"kind": "bars"|"trend"|"donut"|"table"|"kpi", "dim": column, "val": column, "top": int, "title": str}
Nothing is computed here; the page turns each dict into a chart.
"""
from __future__ import annotations

import json
import os
import re
from . import paths
from pathlib import Path

KINDS = ("bars", "trend", "donut", "table", "kpi")
MAX_WIDGETS = 12


def _dir() -> Path:
    env = os.environ.get("WAZNOUN_PROJECTS")
    if env:
        return Path(env)
    return paths.migrate("projects", paths.data_dir() / "projects")


def _key(user: str | None) -> str:
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", (user or "default")).strip("._")[:40]
    return clean or "default"


def path_for(user: str | None) -> Path:
    return _dir() / (_key(user) + ".dashboards.json")


def clean_widget(w: dict) -> dict | None:
    """Accept only what the page can draw. Anything else is dropped rather than half-drawn."""
    if not isinstance(w, dict):
        return None
    kind = str(w.get("kind", ""))
    if kind not in KINDS:
        return None
    dim = w.get("dim")
    val = w.get("val")
    out = {"kind": kind, "dim": str(dim) if dim else "", "val": str(val) if val else "",
           "title": str(w.get("title", ""))[:80]}
    try:
        top = int(w.get("top", 10))
    except (TypeError, ValueError):
        top = 10
    out["top"] = max(3, min(top, 30))
    return out


def load(user: str | None) -> list[dict]:
    p = path_for(user)
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(rows, list):
        return []
    return [c for c in (clean_widget(w) for w in rows) if c][:MAX_WIDGETS]


def save(user: str | None, widgets: list[dict]) -> Path:
    p = path_for(user)
    p.parent.mkdir(parents=True, exist_ok=True)
    keep = [c for c in (clean_widget(w) for w in widgets) if c][:MAX_WIDGETS]
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(p)
    return p
