"""Console output that survives a Windows code page.

A Windows console starts on a legacy code page (cp1252, cp1256 and so on) that cannot encode Arabic. Printing a
report there raises UnicodeEncodeError and the script dies half way, so the scripts switch the console and their
own streams to UTF-8 before they print anything.
"""
from __future__ import annotations

import os
import sys


def utf8_console() -> None:
    """Make stdout and stderr able to print Arabic. Never raises: output is a nicety, the written files are not."""
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
