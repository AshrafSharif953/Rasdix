"""Where Rasdix keeps the files it writes.

The program folder is read-only in spirit: installing a new version, or removing the app, must not take the
user's saved work with it. So everything Rasdix writes (the saved project, accounts, the change log, saved
sources, dashboards) lives in the user's own data folder:

    Windows:  %LOCALAPPDATA%\\Rasdix
    macOS:    ~/Library/Application Support/Rasdix
    Linux:    $XDG_DATA_HOME/rasdix  (or ~/.local/share/rasdix)

`RASDIX_DATA` points somewhere else, which is what the tests use. Files from older versions that lived in
the program folder are moved over the first time the new folder is used, so nothing is lost on upgrade.
"""
from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

APP = "Rasdix"


def data_dir() -> Path:
    """The folder Rasdix may write to. Created on first use."""
    env = os.environ.get("RASDIX_DATA")
    if env:
        return Path(env)
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "rasdix"


def ensure(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def legacy_dir() -> Path:
    """Where older versions wrote: next to the code."""
    return Path(__file__).resolve().parent.parent / "data"


def migrate(name: str, target: Path) -> Path:
    """Bring one file or folder over from the old location, once, without overwriting anything newer."""
    try:
        old = legacy_dir() / name
        if old.exists() and not target.exists():
            ensure(target.parent)
            if old.is_dir():
                shutil.copytree(old, target)
            else:
                shutil.copy2(old, target)
    except OSError:
        pass                      # a read-only install must never break the app
    return target


# ---- file names Windows will accept -------------------------------------------------------------

# characters NTFS refuses in a name, and the device names that mean something else entirely
_BAD_CHARS = set('<>:"/\\|?*')
_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def safe_name(name: str, max_len: int = 80) -> str:
    """A file name that can be written on Windows, made from a name the user gave us.

    An uploaded file arrives with whatever the browser sent: a full path, a colon, a question mark,
    or a name that is a Windows device. Arabic letters are kept as they are. The stem is capped so a
    long name plus a long data folder still fits inside the 260-character path limit.
    """
    # both separators, whatever machine this runs on: a browser can send a full Windows path
    base = str(name or "").replace("\\", "/").split("/")[-1].strip()
    if not base:
        return "file"
    stem, dot, ext = base.rpartition(".")
    if not dot:
        stem, ext = base, ""
    keep = "".join("_" if (c in _BAD_CHARS or ord(c) < 32) else c for c in stem).strip(" .")
    keep = keep[:max_len] or "file"
    if keep.upper() in _RESERVED:
        keep += "_"
    ext = "".join(c for c in ext if c.isalnum())[:12]
    return f"{keep}.{ext}" if ext else keep


def replace_with_retry(tmp: Path, target: Path, tries: int = 5, delay: float = 0.15) -> None:
    """os.replace, retried. On Windows an antivirus scan, the search indexer or a second copy of the
    app can hold the target open for a moment; a saved file must not fail because of that."""
    last: Exception | None = None
    for i in range(tries):
        try:
            os.replace(tmp, target)
            return
        except PermissionError as exc:          # the target is briefly locked
            last = exc
            time.sleep(delay * (i + 1))
    if last is not None:
        raise last


def writable() -> bool:
    """Can the app actually write to its data folder? A locked-down or read-only profile cannot, and
    that has to be said out loud instead of showing up later as a failed save."""
    try:
        d = ensure(data_dir())
        probe = d / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False
