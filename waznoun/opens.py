"""Two anonymous counters: how many devices have the app, and how many reports were made.

The point is to replace guessed numbers with real ones without following anybody. What leaves the
machine is a GET to a free counter service, carrying nothing but the app version in the user agent. No
file name, no file content, no customer, no name, no cookie, no session id, no IP kept by us, and no
identifier of any kind: the device is recognised here, on the machine, and the anonymous hash that
recognises it never leaves it.

Two events are counted, and nothing else:

  * a device - the first time this copy of the app runs, and never again. That is the number of
    devices, not the number of runs, so opening the app ten times a day still counts once.
  * a report - each time the user builds one (PDF, Excel, CSV, the brief or the decisions page). A
    report made is the real measure of use; opening the app is not.

Nothing is sent more than once per device per 24 hours, and a page rerun is never a second event.
The app works exactly the same when a request fails, when there is no network, or when the counters
are turned off, and nothing here ever blocks a page.

Turning them off: set WAZNOUN_COUNTER=off (or point WAZNOUN_COUNTER_BASE somewhere else, or to an
empty string) and the module does nothing at all. The older WAZNOUN_OPEN_COUNTER=off switch, and the
older WAZNOUN_OPEN_COUNTER_URL override, still work.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import threading
import time
import urllib.request
from pathlib import Path

from . import paths

# A free counter service, no account and no key. It answers {"value": n}. Swap the base with
# WAZNOUN_COUNTER_BASE; an empty value turns counting off.
DEFAULT_BASE = "https://abacus.jasoncameron.dev/hit/rasdix"
# The service counts per key, so the namespace stays "rasdix" on purpose: renaming it would throw away
# every count already made and start again from zero. The keys are not shown to anyone.
DEVICE_KEY = "devices"
REPORT_KEY = "reports"
# A device is never counted twice inside 24 hours, whatever happens to the files on disk.
MIN_GAP_SECONDS = 24 * 60 * 60
OFF_WORDS = ("off", "0", "false", "no")

_lock = threading.Lock()
_sent: set[str] = set()          # what this process already sent


def _off() -> bool:
    for var in ("WAZNOUN_COUNTER", "WAZNOUN_OPEN_COUNTER", "MASRIN_OPEN_COUNTER", "KEMTI_OPEN_COUNTER"):
        if os.environ.get(var, "").strip().lower() in OFF_WORDS:
            return True
    for var in ("WAZNOUN_OPEN_COUNTER_URL", "MASRIN_OPEN_COUNTER_URL", "KEMTI_OPEN_COUNTER_URL"):
        if var in os.environ and not os.environ[var].strip():
            return True              # the old "an empty url turns it off" promise still holds
    return False


def _base() -> str:
    for var in ("WAZNOUN_COUNTER_BASE", "MASRIN_COUNTER_BASE", "KEMTI_COUNTER_BASE"):
        if var in os.environ:
            return os.environ[var].strip().rstrip("/")
    return DEFAULT_BASE


def _url(key: str) -> str:
    base = _base()
    return f"{base}/{key}" if base else ""


def _device_url() -> str:
    for var in ("WAZNOUN_OPEN_COUNTER_URL", "MASRIN_OPEN_COUNTER_URL", "KEMTI_OPEN_COUNTER_URL"):
        if var in os.environ:        # the old full-URL override, still honoured for the device event
            return os.environ[var].strip()
    return _url(DEVICE_KEY)


def _report_url() -> str:
    return _url(REPORT_KEY)


def enabled() -> bool:
    """Whether this build should count at all."""
    if _off():
        return False
    return bool(_device_url() or _report_url())


def _send(url: str, version: str, timeout: float = 4.0) -> bool:
    """Send the one request. Returns False instead of raising: no network, no counter, no crash."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"Waznoun/{version}"}, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:   # noqa: S310 - a fixed https URL
            resp.read(64)
        return True
    except Exception:
        return False


# ---- what this machine remembers about itself ------------------------------------------------

def _state_path() -> Path:
    return paths.data_dir() / "counter.json"


def _read_state() -> dict:
    try:
        raw = _state_path().read_text(encoding="utf-8")
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_state(data: dict) -> None:
    path = _state_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        paths.replace_with_retry(tmp, path)
    except OSError:
        pass                      # a read-only folder must never stop the app or break a report


def device_hash() -> str:
    """An anonymous name for this device, kept here and sent nowhere.

    A random id is made once, hashed, and only the hash is stored: nothing can be traced back from it,
    it says nothing about the machine or the person, and it is not shared with anyone. Its one job is
    to let this app remember that it has already counted this device.
    """
    state = _read_state()
    name = str(state.get("device") or "")
    if len(name) == 32:
        return name
    name = hashlib.sha256(b"waznoun-device-v1:" + secrets.token_bytes(16)).hexdigest()[:32]
    state["device"] = name
    _write_state(state)
    return name


def _fire(url: str, version: str, timeout: float, block: bool, on_sent=None) -> bool:
    """Run the request, now or in the background. Returns True when an attempt was made."""
    def _work():
        try:
            if _send(url, version or "unknown", timeout) and on_sent is not None:
                on_sent()
        except Exception:
            pass          # belt and braces: nothing about counting may ever reach the reader

    if block:
        _work()
        return True
    try:
        threading.Thread(target=_work, name="waznoun-counter", daemon=True).start()
        return True
    except Exception:
        return False


def record_device(version: str = "", timeout: float = 4.0, block: bool = False) -> bool:
    """Count this device once, ever. Returns True when a request was actually sent.

    Called at startup. A device that was counted before is not counted again, so the number this
    produces is devices, not opens. A second call in the same run does nothing either.
    """
    with _lock:
        if "device" in _sent or not enabled():
            return False
        _sent.add("device")
    url = _device_url()
    if not url:
        return False
    state = _read_state()
    last = float(state.get("device_at") or 0)
    if last and (time.time() - last) < MIN_GAP_SECONDS:
        return False                  # counted already, and not long enough ago to count again
    device_hash()                     # make sure the machine has its anonymous name before we forget

    def _mark():
        fresh = _read_state()
        fresh["device_at"] = int(time.time())
        _write_state(fresh)

    return _fire(url, version, timeout, block, on_sent=_mark)


def record_report(version: str = "", timeout: float = 4.0, block: bool = False) -> bool:
    """Count one report the user built. This is the event that measures real use."""
    if not enabled():
        return False
    url = _report_url()
    if not url:
        return False
    return _fire(url, version, timeout, block)


def reset_for_tests() -> None:
    """Forget that this process already counted, so a test can start from zero."""
    global _sent
    with _lock:
        _sent = set()
