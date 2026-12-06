"""Start Waznoun as a desktop app.

Double-click Waznoun.exe: the app opens in your browser on this machine and everything stays
local. No internet, no account, no server. Close the window to stop it.
"""
from __future__ import annotations

import os
import shutil
import socket
import sys
import threading
import time
import traceback
import webbrowser
from datetime import datetime
from pathlib import Path


def log_file() -> Path:
    """Where a start-up failure goes. A windowed exe has no console, so without this a crash on a
    Windows machine is completely silent: the window blinks and nothing else happens."""
    try:
        from waznoun.paths import data_dir
        folder = data_dir() / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / "waznoun.log"
    except Exception:
        return Path(os.environ.get("TEMP") or ".") / "waznoun.log"


def log(text: str) -> None:
    try:
        with open(log_file(), "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")
    except OSError:
        pass


def say(text: str) -> None:
    """Tell the user something on Windows, where a double-clicked exe has nowhere to print."""
    log(text)
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, "Waznoun", 0x10)
        except Exception:
            pass
    else:
        print(text)


def root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def old_data_dir() -> Path:
    """Where versions up to 0.63 kept the saved work: next to the exe, if it was writable."""
    return Path(sys.executable).parent / "data"


def move_old_data(new: Path) -> None:
    """Bring the saved projects and sources over from next to the exe, once, without overwriting anything."""
    old = old_data_dir()
    try:
        if not old.is_dir() or old.resolve() == new.resolve():
            return
        for name in ("projects", "sources.json"):
            src, dst = old / name, new / name
            if not src.exists() or dst.exists():
                continue
            new.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
    except Exception:
        pass                     # a read-only folder must never stop the app from starting


def free_port(start: int = 8501) -> int:
    for port in range(start, start + 40):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return start


def open_when_ready(port: int) -> None:
    for _ in range(120):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.5)
    try:
        webbrowser.open(f"http://127.0.0.1:{port}/")
    except Exception:
        pass


def main() -> int:
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    base = root()
    from waznoun.paths import data_dir as app_data_dir
    try:
        data = app_data_dir()             # one folder for everything the app writes, never the program folder
        data.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        say("Waznoun cannot use its data folder.\n\n" + str(exc) +
            "\n\nIf Windows is blocking writes to %LOCALAPPDATA%, fix the permission or set WAZNOUN_DATA "
            "to a folder you can write to.")
        return 1
    move_old_data(data)
    os.environ.setdefault("WAZNOUN_PROJECTS", str(data / "projects"))
    os.environ.setdefault("WAZNOUN_SOURCES", str(data / "sources.json"))
    os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    os.environ.setdefault("STREAMLIT_GLOBAL_DEVELOPMENT_MODE", "false")

    if "--import-due" in sys.argv:
        # started by the Windows Task Scheduler: do the weekly imports that are due and exit, no window, no browser.
        # The exit code is what Task Scheduler shows as the last result, so a failure must not exit 0.
        from waznoun import imports
        try:
            done = imports.run_due(trigger="task")
            log(f"import-due: {len(done)} source(s) imported")
            return 0
        except Exception as exc:
            log("import-due failed: " + repr(exc) + "\n" + traceback.format_exc())
            return 1

    port = free_port()
    app = base / "app.py"
    sys.argv = [
        "streamlit", "run", str(app),
        "--server.headless=true",
        "--server.port", str(port),
        "--server.address", "127.0.0.1",
        "--server.maxUploadSize", "25",
        "--server.enableXsrfProtection", "true",
        "--server.enableStaticServing", "true",
        "--browser.gatherUsageStats", "false",
        "--client.toolbarMode", "minimal",
        "--global.developmentMode", "false",
        "--theme.primaryColor", "#2F80ED",
        "--theme.backgroundColor", "#F5F8FC",
        "--theme.secondaryBackgroundColor", "#FFFFFF",
        "--theme.textColor", "#0B1F3A",
        "--theme.font", "sans serif",
    ]
    threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()
    from streamlit.web import cli as stcli
    try:
        stcli.main()
    except SystemExit:
        return 0
    except Exception as exc:  # a windowed exe has no console: the message has to be a dialog plus a log line
        say("Waznoun could not start: " + str(exc) + "\n\nDetails were written to:\n" + str(log_file()) +
            "\n\n" + traceback.format_exc(limit=3))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
