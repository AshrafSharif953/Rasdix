"""Where Waznoun keeps the files it writes.

The program folder is read-only in spirit: installing a new version, or removing the app, must not take the
user's saved work with it. So everything Waznoun writes (the saved project, accounts, the change log, saved
sources, dashboards) lives in the user's own data folder:

    Windows:  %LOCALAPPDATA%\\Waznoun
    macOS:    ~/Library/Application Support/Waznoun
    Linux:    $XDG_DATA_HOME/waznoun  (or ~/.local/share/waznoun)

`WAZNOUN_DATA` points somewhere else, which is what the tests use. Files from older versions that lived in
the program folder are moved over the first time the new folder is used, so nothing is lost on upgrade.
"""
from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

APP = "Waznoun"
# The app shipped under the old name before this one. A company that already has a project in the old
# folder must not open the new version and find an empty screen, so the old folder is copied across once.
OLD_APPS = ("Rasdix", "KEMTI", "Masrin")
# The old environment variable still works: a shortcut or a script that sets it must keep pointing at
# the same data, or the app would open a different (empty) folder after the upgrade.
ENV_VARS = ("WAZNOUN_DATA", "MASRIN_DATA", "KEMTI_DATA", "RASDIX_DATA")


def _base_dir() -> Path:
    """Where this platform keeps per-user application data."""
    if sys.platform.startswith("win"):
        return Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share"))


def carry_over(new: Path) -> Path:
    """Copy the old name's data folder to the new one, once, and only when the new one does not exist.

    Copied rather than moved: the old folder stays as it was, so going back to the previous version
    still works, and a copy that fails half way cannot leave the user with neither folder.
    """
    try:
        if new.exists():
            return new
        base = _base_dir()
        for old_name in OLD_APPS:
            old = base / old_name
            if old.is_dir():
                ensure(new.parent)
                shutil.copytree(old, new)
                break
    except OSError:
        pass                      # a read-only or locked folder must never stop the app from starting
    return new


def data_dir() -> Path:
    """The folder Waznoun may write to. Created on first use."""
    for var in ENV_VARS:
        env = os.environ.get(var)
        if env:
            return Path(env)
    name = APP if (sys.platform.startswith("win") or sys.platform == "darwin") else "waznoun"
    return carry_over(_base_dir() / name)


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
