"""Data sources: a file, a folder that files land in, a local SQLite database (all offline), and three optional online ones (see remote.py).

The first three read from this machine only, and the SQLite connection is opened read-only, so a pasted
query can never change the database. The online kinds live in remote.py and only run when connected.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path

import pandas as pd

from . import loader
from . import paths

KINDS = ("file", "folder", "sqlite", "db", "sheets", "sql", "shopify")
REMOTE = ("sheets", "sql", "shopify")
EXTS = (".csv", ".xlsx", ".xlsm", ".tsv", ".txt", ".json", ".xml", ".parquet")
MAX_BYTES = loader.MAX_BYTES
_WRITE_WORDS = ("insert", "update", "delete", "drop", "alter", "attach", "detach", "pragma",
                "vacuum", "truncate")


def _file() -> Path:
    env = os.environ.get("WAZNOUN_SOURCES")
    if env:
        return Path(env)
    return paths.migrate("sources.json", paths.data_dir() / "sources.json")


def _read() -> list[dict]:
    path = _file()
    if not path.exists():
        return []
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    return [r for r in rows if isinstance(r, dict) and r.get("kind") in KINDS] if isinstance(rows, list) else []


def _write(rows: list[dict]) -> None:
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    paths.replace_with_retry(tmp, path)


def _id(kind: str, path: str, query: str | None) -> str:
    return hashlib.sha1(f"{kind}|{path}|{query or ''}".encode("utf-8")).hexdigest()[:10]


def list_sources() -> list[dict]:
    return _read()


def add(kind: str, path: str, query: str | None = None, label: str = "") -> dict:
    """Save a source. Raises ValueError with a message key the page translates."""
    if kind not in KINDS:
        raise ValueError("bad_kind")
    p = str(path or "").strip()
    if not p:
        raise ValueError("no_path")
    # absolute, so the same source still reads when the weekly task starts it from C:\Windows\System32
    target = Path(p).expanduser().resolve()
    if kind in REMOTE:
        return _add_remote(kind, p, (query or "").strip(), label)
    if kind in ("file", "folder"):
        if not target.exists():
            raise ValueError("missing_path")
        if kind == "file" and target.suffix.lower() not in EXTS:
            raise ValueError("bad_type")
        if kind == "folder" and not target.is_dir():
            raise ValueError("not_a_folder")
    if kind == "sqlite" and not target.is_file():
        raise ValueError("missing_path")
    q = (query or "").strip() or None
    if kind == "sqlite":
        if not q:
            raise ValueError("no_query")
        if not _is_select(q):
            raise ValueError("write_query")
    rec = {"id": _id(kind, str(target), q), "kind": kind, "path": str(target), "query": q,
           "label": (label or "").strip() or target.name, "added_at": time.strftime("%Y-%m-%d %H:%M"),
           "last_read": None, "last_rows": None}
    rows = [r for r in _read() if r.get("id") != rec["id"]]
    rows.append(rec)
    _write(rows)
    return rec


def _add_remote(kind: str, p: str, q: str, label: str) -> dict:
    """Sheets, SQL and Shopify: nothing secret is saved, only a link or the NAME of an environment variable."""
    from . import remote
    if kind == "sheets":
        remote.sheets_url(p)
        q = ""
    elif kind == "sql":
        if not remote.DB_VAR.match(p):
            raise ValueError("bad_var")
        if not q:
            raise ValueError("no_query")
        if not _is_select(q):
            raise ValueError("write_query")
    else:
        if not remote.SHOP_HOST.match(p.lower()):
            raise ValueError("bad_shop")
        if not remote.SHOP_VAR.match(q):
            raise ValueError("bad_var")
    rec = {"id": _id(kind, p, q), "kind": kind, "path": p, "query": q or None,
           "label": (label or "").strip() or (p if kind != "sheets" else "Google Sheet"),
           "added_at": time.strftime("%Y-%m-%d %H:%M"), "last_read": None, "last_rows": None}
    rows = [r for r in _read() if r.get("id") != rec["id"]]
    rows.append(rec)
    _write(rows)
    return rec


def add_db(parts: dict, table: str = "", query: str | None = None, label: str = "",
           mapping: dict | None = None, needs_password: bool = False) -> dict:
    """A real database. The password is never written here: only the name of its keyring entry is kept."""
    from . import dbconnect
    url = dbconnect.url_from(parts, "")          # validates the parts; no secret in the record
    q = (query or "").strip() or None
    if q and not dbconnect.is_select(q):
        raise ValueError("write_query")
    if not q and not table:
        raise ValueError("bad_table")
    shown = dbconnect.redact(url)
    secret = dbconnect.secret_name(parts)
    rec = {"id": _id("db", shown, q or table), "kind": "db", "path": shown, "query": q,
           "parts": dict(parts), "table": table, "mapping": dict(mapping or {}), "secret": secret,
           "needs_password": bool(needs_password) and parts.get("dialect") != "sqlite",
           "label": (label or "").strip() or f"{dbconnect.LABEL[parts['dialect']]} · {parts.get('database') or parts.get('path') or ''}".strip(" ·"),
           "added_at": time.strftime("%Y-%m-%d %H:%M"), "last_read": None, "last_rows": None}
    rows = [r for r in _read() if r.get("id") != rec["id"]]
    rows.append(rec)
    _write(rows)
    return rec


def _read_db(rec: dict) -> tuple[pd.DataFrame | None, str | None]:
    from . import dbconnect
    parts = dict(rec.get("parts") or {})
    if not parts.get("dialect"):
        return None, "bad_kind"
    try:
        pwd = "" if parts["dialect"] == "sqlite" else (dbconnect.get_password(rec.get("secret") or "") or "")
        if rec.get("needs_password") and not pwd:
            return None, "no_password"      # the password was given once and the keychain lost it
        url = dbconnect.url_from(parts, pwd)
        q = rec.get("query")
        if q:
            if not dbconnect.is_select(q):
                return None, "write_query"
            df, err = dbconnect.run_query(url, q)
        else:                                     # the whole table, under the row cap, not the 10-row preview
            df, err = dbconnect.run_query(url, dbconnect.table_query(url, rec.get("table") or ""))
        if df is None:
            return None, err or "bad_query"
        return df, None
    except ValueError as e:
        return None, str(e) if str(e) in dbconnect.ERRORS else "bad_query"
    except Exception:
        return None, "net_error"


def remove(sid: str) -> bool:
    rows = _read()
    keep = [r for r in rows if r.get("id") != sid]
    if len(keep) == len(rows):
        return False
    _write(keep)
    return True


def _is_select(q: str) -> bool:
    low = q.strip().lower().rstrip(";").strip()
    if not (low.startswith("select") or low.startswith("with")):
        return False
    words = set(low.replace("\n", " ").replace("(", " ").replace(")", " ").split())
    return not (words & set(_WRITE_WORDS))


def _newest(folder: Path) -> Path | None:
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXTS]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def read_source(rec: dict) -> tuple[pd.DataFrame | None, str | None]:
    """(frame, error key). Never raises: the page shows the error instead of a stack trace."""
    kind = rec.get("kind")
    target = Path(str(rec.get("path") or ""))
    if kind == "db":
        return _read_db(rec)
    if kind in REMOTE:
        return _read_remote(rec)
    try:
        if kind == "file":
            if not target.is_file():
                return None, "missing_path"
            if target.stat().st_size > MAX_BYTES:
                return None, "too_big"
            return loader.load_bytes(target.name, target.read_bytes()).df, None
        if kind == "folder":
            if not target.is_dir():
                return None, "missing_path"
            newest = _newest(target)
            if newest is None:
                return None, "empty_folder"
            if newest.stat().st_size > MAX_BYTES:
                return None, "too_big"
            return loader.load_bytes(newest.name, newest.read_bytes()).df, None
        if kind == "sqlite":
            if not target.is_file():
                return None, "missing_path"
            q = rec.get("query") or ""
            if not _is_select(q):
                return None, "write_query"
            con = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
            try:
                df = pd.read_sql_query(q, con)
            finally:
                con.close()
            return df, None
    except loader.LoadError as e:
        return None, e.key
    except (sqlite3.Error, pd.errors.DatabaseError):
        return None, "bad_query"
    except Exception:
        return None, "read_error"
    return None, "bad_kind"


def _read_remote(rec: dict) -> tuple[pd.DataFrame | None, str | None]:
    from . import remote
    kind, path, q = rec["kind"], str(rec.get("path") or ""), str(rec.get("query") or "")
    try:
        if kind == "sheets":
            return remote.read_sheet(path), None
        if kind == "sql":
            if not _is_select(q):
                return None, "write_query"
            return remote.read_sql(path, q), None
        return remote.read_shopify(path, q), None
    except loader.LoadError as e:
        return None, e.key
    except ValueError as e:
        return None, str(e) if str(e) in REMOTE_ERRORS else "read_error"
    except Exception:
        return None, "net_error"


REMOTE_ERRORS = ("bad_sheet_url", "sheet_private", "bad_var", "var_unset", "driver_missing", "bad_query", "bad_shop")


def refresh(sid: str) -> tuple[dict | None, pd.DataFrame | None, str | None]:
    """Re-read a saved source and remember when it was read and how many rows came back."""
    rows = _read()
    rec = next((r for r in rows if r.get("id") == sid), None)
    if rec is None:
        return None, None, "not_found"
    df, err = read_source(rec)
    rec["last_read"] = time.strftime("%Y-%m-%d %H:%M")
    rec["last_rows"] = int(len(df)) if df is not None else None
    _write(rows)
    return rec, df, err


def set_fields(sid: str, **fields) -> dict | None:
    """Change fields on a saved source (the weekly switch, when it last imported). Other fields stay as they are."""
    rows = _read()
    rec = next((r for r in rows if r.get("id") == sid), None)
    if rec is None:
        return None
    rec.update(fields)
    _write(rows)
    return rec
