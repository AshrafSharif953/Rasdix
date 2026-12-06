"""Who did what, written down.

A plain text file on this machine, one JSON object per line, newest last. It is a record, not a
security control: anyone who can read the file can read it, and anyone who can write it can edit it.
"""
from __future__ import annotations

import json
import os
import time
from . import paths
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024
KEEP_LINES = 5000

ACTIONS = ("sign_in", "sign_out", "upload", "clean", "undo_clean", "export_pdf", "export_xlsx",
           "export_csv", "source_add", "source_read", "source_remove", "user_add", "user_delete",
           "role_change", "clear_session", "saved_delete", "weekly_on", "weekly_off", "weekly_load")


def _file() -> Path:
    env = os.environ.get("WAZNOUN_AUDIT")
    if env:
        return Path(env)
    return paths.migrate("audit.jsonl", paths.data_dir() / "audit.jsonl")


def _trim(path: Path) -> bool:
    """Keep the file from growing without end: past the limit, the newest lines stay."""
    try:
        if path.stat().st_size <= MAX_BYTES:
            return False
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-KEEP_LINES:]
        tmp = path.with_suffix(".tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(path)
        return True
    except Exception:
        return False


def record(action: str, user: str | None = None, detail: str = "") -> dict:
    """Write one line. Never raises: a full disk must not take the page down."""
    rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "user": str(user or "default"),
           "action": str(action or ""), "detail": str(detail or "")}
    try:
        path = _file()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        _trim(path)
    except Exception:
        pass
    return rec


def events(limit: int = 100) -> list[dict]:
    """Newest first. Bad lines are skipped, not fatal."""
    path = _file()
    if not path.exists():
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []
    out = []
    for line in reversed(lines[-limit:] if limit else lines):
        try:
            row = json.loads(line)
        except Exception:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def count() -> int:
    path = _file()
    if not path.exists():
        return 0
    try:
        return sum(1 for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip())
    except Exception:
        return 0


def clear() -> bool:
    path = _file()
    try:
        if path.exists():
            path.unlink()
        return True
    except Exception:
        return False


def as_csv(rows: list[dict] | None = None) -> str:
    rows = events(10000) if rows is None else rows
    out = ["time,user,action,detail"]
    for r in rows:
        cells = [str(r.get("ts", "")), str(r.get("user", "")), str(r.get("action", "")), str(r.get("detail", ""))]
        out.append(",".join('"' + c.replace('"', '""') + '"' for c in cells))
    return "\n".join(out) + "\n"
