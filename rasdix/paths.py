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
