"""One anonymous "the app was opened" count per run, and nothing else.

The point is to replace a guessed number with a real one: how many times the app is opened. What it
sends is deliberately tiny: a GET to a counter service, carrying nothing but the app version in the
user agent. No file name, no file content, no customer, no IP stored by us, no device id, no cookie,
no session id. The app works exactly the same when the request fails, when there is no network, or
when the counter is turned off, and nothing here ever blocks the page.

Turning it off: set WAZNOUN_OPEN_COUNTER=off (or point WAZNOUN_OPEN_COUNTER_URL somewhere else, or to
an empty string) and the module does nothing at all.
"""
from __future__ import annotations

import os
import threading
import urllib.request

# A free counter service, no account and no key. It answers {"value": n}. Swap it with
# WAZNOUN_OPEN_COUNTER_URL; an empty value turns counting off.
DEFAULT_URL = "https://abacus.jasoncameron.dev/hit/rasdix/opens"
# The counter's own key stays "rasdix" on purpose: the service counts per key, so renaming it would
# throw away every count already made and start again from zero. The key is not shown to anyone.
NAMESPACE = "rasdix"

_lock = threading.Lock()
_counted = False


def enabled() -> bool:
    """Whether this build should count at all."""
    for var in ("WAZNOUN_OPEN_COUNTER", "MASRIN_OPEN_COUNTER", "KEMTI_OPEN_COUNTER"):     # the old name still works
        if os.environ.get(var, "").strip().lower() in ("off", "0", "false", "no"):
            return False
    return bool(_url())


def _url() -> str:
    for var in ("WAZNOUN_OPEN_COUNTER_URL", "MASRIN_OPEN_COUNTER_URL", "KEMTI_OPEN_COUNTER_URL"):
        if var in os.environ:
            return os.environ[var].strip()
    return DEFAULT_URL


def _send(url: str, version: str, timeout: float = 4.0) -> bool:
    """Send the one request. Returns False instead of raising: no network, no counter, no crash."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"Waznoun/{version}"}, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:   # noqa: S310 - a fixed https URL
            resp.read(64)
        return True
    except Exception:
        return False


def record_open(version: str = "", timeout: float = 4.0, block: bool = False) -> bool:
    """Count one open. Returns True when a request was actually sent.

    Called once per process: a second call in the same run does nothing, so a page rerun or a second
    visit in the same session is not a second open. Failures are swallowed on purpose - a counter that
    can break the app, or slow it down, is worse than no counter.
    """
    global _counted
    with _lock:
        if _counted or not enabled():
            return False
        _counted = True
    url = _url()
    if not url:
        return False

    def _work():
        try:
            _send(url, version or "unknown", timeout)
        except Exception:
            pass          # belt and braces: nothing about counting may ever reach the reader

    if block:
        _work()
        return True
    try:
        threading.Thread(target=_work, name="waznoun-open-counter", daemon=True).start()
        return True
    except Exception:
        return False


def reset_for_tests() -> None:
    """Forget that this process already counted, so a test can start from zero."""
    global _counted
    with _lock:
        _counted = False
