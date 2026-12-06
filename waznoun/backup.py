"""One file the user can keep: everything Waznoun saved on this machine, and a way back.

The work lives in the user's own folder, which is good until the machine dies or they move to a new
laptop. This writes a single .zip holding the saved projects, the accounts, the change log, the saved
sources and the dashboards, and reads it back.

A restore never overwrites something newer than the backup: an old copy brought back by accident must
not silently undo the work done since. Anything skipped that way is reported by name.
"""
from __future__ import annotations

import io
import json
import time
import zipfile
from pathlib import Path

from . import paths

MANIFEST = "waznoun-backup.json"
FORMAT = 1


def _places() -> list[tuple[str, Path, str]]:
    """(name in the backup, folder, glob) for every kind of file Waznoun keeps."""
    from . import accounts, audit, dashboards, sources, store

    return [
        ("projects", store._dir(), "*"),
        ("dashboards", dashboards._dir(), "*"),
        ("root", Path(audit._file()).parent, Path(audit._file()).name),
        ("root", Path(sources._file()).parent, Path(sources._file()).name),
        ("root", Path(accounts.USERS_PATH).parent, Path(accounts.USERS_PATH).name),
    ]


def _target(kind: str, name: str) -> Path | None:
    """Where a file from the backup belongs on this machine right now."""
    from . import accounts, audit, dashboards, sources, store

    if ".." in name or "/" in name or name.startswith("."):
        return None
    if kind == "projects":
        return store._dir() / name
    if kind == "dashboards":
        return dashboards._dir() / name
    for path in (audit._file(), sources._file(), accounts.USERS_PATH):
        if Path(path).name == name:
            return Path(path)
    return None


def export_bytes(note: str = "") -> bytes:
    """The whole backup as one zip, ready to download or copy to a USB stick."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        written = []
        for kind, folder, pattern in _places():
            if not Path(folder).exists():
                continue
            for path in sorted(Path(folder).glob(pattern)):
                if not path.is_file():
                    continue
                arc = f"files/{kind}/{path.name}"
                try:
                    z.write(path, arc)
                    size = path.stat().st_size
                except OSError:
                    continue
                written.append({"name": arc, "bytes": size})
        z.writestr(MANIFEST, json.dumps({
            "format": FORMAT,
            "app": "Waznoun",
            "made_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "note": note,
            "files": written,
        }, ensure_ascii=False, indent=1))
    return buf.getvalue()


def _zip_mtime(info: zipfile.ZipInfo) -> float:
    try:
        return time.mktime(info.date_time + (0, 0, -1))
    except (ValueError, OverflowError):
        return 0.0


def restore_bytes(data: bytes, overwrite_newer: bool = False) -> dict:
    """Put a backup back. Returns what was written, what was skipped as newer, and what was ignored."""
    result = {"restored": [], "skipped_newer": [], "ignored": [], "made_at": "", "error": ""}
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError):
        result["error"] = "not_a_backup"
        return result
    with z:
        try:
            manifest = json.loads(z.read(MANIFEST).decode("utf-8"))
        except (KeyError, ValueError, UnicodeDecodeError):
            result["error"] = "not_a_backup"
            return result
        if int(manifest.get("format", 0)) > FORMAT:
            result["error"] = "newer_format"
            return result
        result["made_at"] = str(manifest.get("made_at", ""))
        for info in z.infolist():
            if info.filename == MANIFEST or info.is_dir():
                continue
            parts = info.filename.split("/")
            if len(parts) != 3 or parts[0] != "files":
                result["ignored"].append(info.filename)
                continue
            target = _target(parts[1], parts[2])
            if target is None:
                result["ignored"].append(info.filename)
                continue
            if target.exists() and not overwrite_newer and target.stat().st_mtime > _zip_mtime(info):
                result["skipped_newer"].append(target.name)
                continue
            try:
                with z.open(info) as src:
                    payload = src.read()
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_suffix(target.suffix + ".tmp")
                tmp.write_bytes(payload)
                tmp.replace(target)
            except OSError:
                result["ignored"].append(info.filename)
                continue
            result["restored"].append(target.name)
    return result


def summary() -> dict:
    """What a backup would hold right now, for the page to say before the user downloads anything."""
    count = 0
    size = 0
    for kind, folder, pattern in _places():
        if not Path(folder).exists():
            continue
        for path in Path(folder).glob(pattern):
            if path.is_file():
                count += 1
                size += path.stat().st_size
    return {"files": count, "bytes": size}
