"""Weekly import: re-read a saved source once a week, keep a copy, and write down what happened.

Two things can start it, and both call the same `run_due`:
  * the Windows Task Scheduler entry that Settings can create (`Waznoun.exe --import-due`), and
  * the app itself, when it opens and an import is overdue (the PC was off on the day).
It never touches the project the user is working on. Each import saves a dated copy of the rows and adds one
line to the import log. The user loads the copy with one click, so a new file can never silently replace
hand-cleaned work. Errors are logged too: a failed import is a line in the log, not a missing one.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from . import paths, sources

WEEK_DAYS = 7
KEEP_COPIES = 4          # dated copies kept per source; older ones are deleted
MAX_LOG = 500            # log lines kept
TASK_NAME = "Waznoun weekly import"
STAMP = "%Y-%m-%d %H:%M"


def folder() -> Path:
    return paths.ensure(paths.data_dir() / "imports")


def log_file() -> Path:
    return paths.data_dir() / "import_log.jsonl"


def record(entry: dict) -> None:
    """Add one line to the import log, keeping the file to about the last MAX_LOG lines.

    Appended rather than rewritten: on Windows the app and the scheduled task can write here at the
    same time, and a rewrite by one of them would drop the other's line. A log write must never be
    the reason an import is reported as failed, so every error here is swallowed.
    """
    path = log_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if path.stat().st_size > MAX_LOG * 400:          # roughly twice the lines we keep: trim once
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > MAX_LOG:
                tmp = path.with_suffix(".jsonl.tmp")
                tmp.write_text("\n".join(lines[-MAX_LOG:]) + "\n", encoding="utf-8")
                paths.replace_with_retry(tmp, path)
    except OSError:
        pass


def read_log(limit: int = 30) -> list[dict]:
    """Newest first."""
    path = log_file()
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return list(reversed(out))[:limit]


def _parse(stamp: str | None) -> datetime | None:
    try:
        return datetime.strptime(stamp or "", STAMP)
    except ValueError:
        return None


def is_due(rec: dict, now: datetime | None = None) -> bool:
    """On the weekly list, and a week or more since the last import (or never imported)."""
    if not rec.get("weekly"):
        return False
    now = now or datetime.now()
    last = _parse(rec.get("last_import"))
    if last is not None and now - last < timedelta(days=WEEK_DAYS):
        return False
    tried = _parse(rec.get("last_import_attempt"))
    return tried is None or now - tried >= timedelta(days=1)    # a failed import is retried tomorrow, not on every open


def next_due(rec: dict) -> str | None:
    last = _parse(rec.get("last_import"))
    return (last + timedelta(days=WEEK_DAYS)).strftime("%Y-%m-%d") if last else None


def _prune(sid: str) -> None:
    files = sorted(folder().glob(f"{sid}-*.csv"))
    for old in files[:-KEEP_COPIES]:
        try:
            old.unlink()
        except OSError:
            pass


def latest_copy(sid: str) -> Path | None:
    files = sorted(folder().glob(f"{sid}-*.csv"))
    return files[-1] if files else None


def import_source(rec: dict, trigger: str = "app", now: datetime | None = None) -> dict:
    """Read one source, keep a dated copy, log it. Returns the log entry (status ok or error)."""
    now = now or datetime.now()
    label = rec.get("label") or rec.get("path") or rec.get("id")
    entry = {"when": now.strftime(STAMP), "source": label, "id": rec.get("id"), "kind": rec.get("kind"),
             "trigger": trigger, "status": "error", "rows": None, "change": None, "note": ""}
    try:
        df, err = sources.read_source(rec)
    except Exception as exc:                       # a source can fail in ways read_source did not expect
        df, err = None, type(exc).__name__
    if df is None or df.empty:
        entry["note"] = err or "no_rows"
    else:
        try:
            dest = folder() / f"{rec['id']}-{now:%Y%m%d-%H%M}.csv"
            df.to_csv(dest, index=False, encoding="utf-8-sig")
            _prune(rec["id"])
            entry.update(status="ok", rows=int(len(df)), file=dest.name)
            prev = rec.get("last_import_rows")
            entry["change"] = int(len(df)) - int(prev) if isinstance(prev, int) else None
            sources.set_fields(rec["id"], last_import=now.strftime(STAMP), last_import_rows=int(len(df)),
                               last_import_file=dest.name, last_import_seen=False)
        except Exception as exc:
            entry["note"] = "save_failed:" + type(exc).__name__
    if entry["status"] == "error":                 # a failure still counts as an attempt, so it is not retried all day
        sources.set_fields(rec["id"], last_import_attempt=now.strftime(STAMP))
    record(entry)
    return entry


def _lock():
    """One import at a time: the scheduled task and the app must not run together."""
    path = folder() / ".lock"
    try:
        if path.exists() and time.time() - path.stat().st_mtime > 600:
            path.unlink()                          # a lock from a run that died
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        return path
    except OSError:
        return None


def run_due(trigger: str = "app", now: datetime | None = None, force: bool = False) -> list[dict]:
    """Import every weekly source that is due (or all of them with force). Safe to call often: it does nothing
    when nothing is due."""
    now = now or datetime.now()
    todo = [r for r in sources.list_sources() if r.get("weekly") and (force or is_due(r, now))]
    if not todo:
        return []
    lock = _lock()
    if lock is None:
        return []
    try:
        # re-read inside the lock: another process may have just imported them
        fresh = {r["id"]: r for r in sources.list_sources()}
        return [import_source(fresh[r["id"]], trigger, now) for r in todo
                if r["id"] in fresh and (force or is_due(fresh[r["id"]], now))]
    finally:
        try:
            lock.unlink()
        except OSError:
            pass


def unseen() -> list[dict]:
    """Sources whose latest import has not been loaded yet."""
    return [r for r in sources.list_sources() if r.get("weekly") and r.get("last_import_file")
            and r.get("last_import_seen") is False]


def load_copy(rec: dict) -> pd.DataFrame | None:
    path = latest_copy(rec["id"])
    if path is None:
        return None
    df = pd.read_csv(path, encoding="utf-8-sig", low_memory=False)
    sources.set_fields(rec["id"], last_import_seen=True)
    return df


def set_weekly(sid: str, on: bool) -> dict | None:
    return sources.set_fields(sid, weekly=bool(on))


# ---- the Windows Task Scheduler entry -------------------------------------------------------------------

def task_command() -> list[str] | None:
    """The command the scheduled task runs: the installed exe only. None from a source checkout."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--import-due"]
    return None


def _schtasks(args: list[str]) -> tuple[int, str]:
    """Run schtasks. Output is decoded leniently on purpose: on an Arabic Windows the tool answers in
    the OEM code page, and a strict decode raised UnicodeDecodeError, which read as "the task failed"
    even when it had been created."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        p = subprocess.run(["schtasks", *args], capture_output=True, text=True,
                           errors="replace", timeout=30, creationflags=flags)
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, type(exc).__name__
    return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()


def task_enabled() -> bool:
    if not sys.platform.startswith("win"):
        return False
    try:
        return _schtasks(["/Query", "/TN", TASK_NAME])[0] == 0
    except Exception:
        return False


def set_task(on: bool) -> str:
    """Create or remove the weekly Windows task. Returns 'ok', 'not_windows', 'not_installed' or 'failed'."""
    if not sys.platform.startswith("win"):
        return "not_windows"
    try:
        if not on:
            _schtasks(["/Delete", "/TN", TASK_NAME, "/F"])
            return "ok"
        cmd = task_command()
        if cmd is None:
            return "not_installed"
        tr = f'"{cmd[0]}" {cmd[1]}'
        code, _ = _schtasks(["/Create", "/TN", TASK_NAME, "/TR", tr, "/SC", "WEEKLY", "/D", "MON", "/ST", "09:00", "/F"])
        return "ok" if code == 0 else "failed"
    except Exception:
        return "failed"
