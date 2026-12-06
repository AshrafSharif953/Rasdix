"""Saved work: the file you loaded and the cleaning you applied, kept on this machine.

One project per user, so closing the browser tab or restarting the app does not throw the
work away. Nothing leaves the machine: it is a file next to the app, not a service.
"""
from __future__ import annotations

import hashlib
import json
import os
import pickle
import re
import time
from pathlib import Path

import pandas as pd
from . import paths

MAX_BYTES = 60 * 1024 * 1024
FORMAT = 1


def _dir() -> Path:
    env = os.environ.get("WAZNOUN_PROJECTS")
    if env:
        return Path(env)
    # outside the program folder: an update or an uninstall must not delete the saved work
    return paths.migrate("projects", paths.data_dir() / "projects")


def _key(user: str | None) -> str:
    """A file name for one user's saved work. ASCII names are kept as they are; a name with Arabic
    (or any other non-ASCII) letters would otherwise collapse to nothing and two users would end up
    sharing one saved project, so the cleaned name carries a short hash of the original."""
    raw = (user or "default").strip() or "default"
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", raw).strip("._")[:40]
    if clean != raw:
        clean = (clean or "user") + "-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
    return clean or "default"


def path_for(user: str | None) -> Path:
    return _dir() / (_key(user) + ".pickle")


def _meta_path(user: str | None) -> Path:
    return _dir() / (_key(user) + ".json")


def _write_private(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    paths.replace_with_retry(tmp, path)


def save_project(user: str | None, *, raw: pd.DataFrame | None, mapping: dict | None = None,
                 names: list[str] | None = None, clean: pd.DataFrame | None = None,
                 clean_log: list | None = None, currency: str | None = None,
                 date_order: str | None = None, extras: dict | None = None) -> Path:
    """Write the current work. Returns where it went; raises ValueError when it is too big.

    extras keeps the settings the numbers depend on (currency conversion, blank-currency choice) so a
    restored project is analysed exactly like the session it came from.
    """
    if raw is None:
        raise ValueError("nothing_to_save")
    blob = pickle.dumps({"format": FORMAT, "raw": raw, "mapping": mapping or {}, "names": list(names or []),
                         "clean": clean, "clean_log": list(clean_log or []), "currency": currency,
                         "date_order": date_order, "extras": dict(extras or {})}, protocol=4)
    if len(blob) > MAX_BYTES:
        raise ValueError("too_big")
    path = path_for(user)
    _write_private(path, blob)
    meta = {"saved_at": time.strftime("%Y-%m-%d %H:%M"), "rows": int(len(raw)), "cols": int(raw.shape[1]),
            "names": list(names or []), "bytes": len(blob), "cleaned": clean is not None,
            "clean_rows": int(len(clean)) if clean is not None else None}
    _write_private(_meta_path(user), json.dumps(meta, ensure_ascii=False).encode("utf-8"))
    return path


def _upgrade(data: dict) -> dict:
    """Bring a project saved by an older version up to the current meaning of its columns.

    Two things changed and both matter to the totals: returns are no longer counted as cancellations,
    and there is a `returned` column. A saved frame keeps the `cancelled` column it was stored with,
    so it is recomputed here from the status column that is still in it. Without this an old project
    would keep overstating revenue by the value of its returns, silently.
    """
    from . import schema
    for key in ("raw", "clean"):
        df = data.get(key)
        if df is None or "status" not in getattr(df, "columns", []):
            continue
        df = df.copy()
        st_ = df["status"].astype("string").str.lower().map(schema._norm)
        cancel = {schema._norm(w) for w in schema.CANCEL_WORDS}
        df["cancelled"] = st_.isin(cancel).fillna(False).astype(bool)
        df["returned"] = (st_.str.contains(schema._RETURN_RX, regex=True, na=False)
                          & ~st_.str.contains(schema._NEG_RX, regex=True, na=False)).astype(bool)
        # a return written with a positive amount: the status column is the truth, so the amount is
        # money going back. Frames saved before this rule keep the positive number, so it is fixed here
        # once and the marker column says it happened, which is what the report note counts.
        cols = [c for c in ("revenue", "profit", "quantity") if c in df.columns]
        if schema.RETURN_FIX_COL not in df.columns and cols:
            num = {c: pd.to_numeric(df[c], errors="coerce") for c in cols}
            positive = None
            for c in cols:
                positive = (num[c] > 0) if positive is None else (positive | (num[c] > 0))
            df[schema.RETURN_FIX_COL] = (df["returned"] & positive).fillna(False).astype(bool)
            for c in cols:
                flip = df["returned"] & (num[c] > 0)
                if bool(flip.any()):
                    df.loc[flip, c] = -num[c][flip]
        data[key] = df
    return data


def load_project(user: str | None) -> dict | None:
    """The saved work, or None when there is none or the file cannot be read."""
    path = path_for(user)
    if not path.exists():
        return None
    try:
        data = pickle.loads(path.read_bytes())
    except Exception:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("raw"), pd.DataFrame):
        return None
    return _upgrade(data)


def info(user: str | None) -> dict | None:
    """Cheap summary for the page: no big file read unless the sidecar is missing."""
    path = path_for(user)
    if not path.exists():
        return None
    try:
        meta = json.loads(_meta_path(user).read_text(encoding="utf-8"))
    except Exception:
        data = load_project(user)
        if data is None:
            return {"path": str(path), "corrupt": True}
        raw = data["raw"]
        meta = {"saved_at": "-", "rows": int(len(raw)), "cols": int(raw.shape[1]),
                "names": list(data.get("names") or []), "bytes": path.stat().st_size,
                "cleaned": data.get("clean") is not None,
                "clean_rows": int(len(data["clean"])) if data.get("clean") is not None else None}
    meta["path"] = str(path)
    return meta


def delete_project(user: str | None) -> bool:
    gone = False
    for p in (path_for(user), _meta_path(user)):
        if p.exists():
            try:
                p.unlink()
                gone = True
            except OSError:
                pass
    return gone
