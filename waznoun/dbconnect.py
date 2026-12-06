"""Real databases: PostgreSQL, MySQL/MariaDB, SQL Server and SQLite, over one SQLAlchemy connection.

Everything here is read-only by intent, and three limits are enforced on every path:
  * only a SELECT (or WITH) is ever sent, and a read-only transaction is set where the dialect has one;
  * a row cap, so a big table cannot fill the machine's memory;
  * a time limit, so a slow server cannot hang the page.

Passwords never touch the project file, the log or a message: they go to the OS keychain through `keyring`
when it is available, and otherwise live in the session only. `redact` is the only way a connection string
should ever be printed.
"""
from __future__ import annotations

import re
import urllib.parse

import pandas as pd

DIALECTS = ("postgresql", "mysql", "mssql", "sqlite")
DEFAULT_PORTS = {"postgresql": 5432, "mysql": 3306, "mssql": 1433, "sqlite": 0}
DRIVER = {"postgresql": "postgresql+psycopg2", "mysql": "mysql+pymysql", "mssql": "mssql+pyodbc", "sqlite": "sqlite"}
PACKAGE = {"postgresql": "psycopg2-binary", "mysql": "pymysql", "mssql": "pyodbc", "sqlite": "sqlite3"}
LABEL = {"postgresql": "PostgreSQL", "mysql": "MySQL / MariaDB", "mssql": "SQL Server", "sqlite": "SQLite"}
MAX_ROWS = 200_000
TIMEOUT = 20
ERRORS = ("driver_missing", "net_error", "auth_error", "bad_db", "bad_query", "too_many_rows",
          "timeout", "no_tables", "bad_table", "write_query", "no_password", "keyring_missing")
# Words that make a statement change something, or reach outside the query. "into" matters on SQL
# Server, where SELECT ... INTO creates a table: a statement that starts with SELECT is not
# automatically a read.
_WRITE = ("insert", "update", "delete", "drop", "alter", "create", "truncate", "grant", "revoke",
          "attach", "detach", "vacuum", "pragma", "call", "exec", "execute", "merge", "copy",
          "into", "openrowset", "openquery", "opendatasource", "bulk", "reconfigure", "shutdown",
          "kill", "setuser", "waitfor", "backup", "restore", "dbcc", "sp_")


def _bare(query: str) -> str:
    """The statement with string literals and comments removed, so words inside a value are not keywords."""
    text = re.sub(r"/\*.*?\*/", " ", query or "", flags=re.S)
    text = re.sub(r"--[^\n]*", " ", text)
    text = re.sub(r"'(?:[^']|'')*'", "''", text)
    text = re.sub(r'"(?:[^"]|"")*"', '""', text)
    return text


def is_select(query: str) -> bool:
    """A single read statement, and nothing hiding behind a semicolon."""
    text = _bare(query).strip().rstrip(";").strip()
    if not re.match(r"^(select|with)\b", text, re.I):
        return False
    if ";" in text:                        # a second statement behind the first
        return False
    words = set(re.findall(r"[a-z_]+", text.lower()))
    return not (words & set(_WRITE))


def url_from(parts: dict, password: str | None = None) -> str:
    """Build a SQLAlchemy URL from what the user typed. Never raises on odd characters."""
    dialect = str(parts.get("dialect") or "").lower()
    if dialect not in DIALECTS:
        raise ValueError("bad_db")
    if dialect == "sqlite":
        path = str(parts.get("path") or "").strip()
        if not path:
            raise ValueError("bad_db")
        return "sqlite:///" + path
    host = str(parts.get("host") or "").strip()
    if not host:
        raise ValueError("bad_db")
    user = urllib.parse.quote_plus(str(parts.get("user") or ""))
    pwd = urllib.parse.quote_plus(password or "")
    port = int(parts.get("port") or DEFAULT_PORTS[dialect])
    name = urllib.parse.quote_plus(str(parts.get("database") or ""))
    auth = f"{user}:{pwd}@" if user else ""
    return f"{DRIVER[dialect]}://{auth}{host}:{port}/{name}"


def redact(url: str) -> str:
    """The same connection string with the password replaced, for logs and messages."""
    return re.sub(r"(://[^:/@]+):[^@]*@", r"\1:***@", url or "")


def _engine(url: str):
    from sqlalchemy import create_engine
    opts = {"pool_pre_ping": True, "pool_recycle": 300}
    if url.startswith(("postgresql", "mysql")):
        opts["connect_args"] = {"connect_timeout": 10}
        if url.startswith("mysql"):
            # MAX_EXECUTION_TIME does not stop a query that is only sleeping, so the socket read
            # timeout is what actually returns control to the page.
            opts["connect_args"].update({"read_timeout": TIMEOUT, "write_timeout": TIMEOUT})
    elif url.startswith("sqlite"):
        opts["connect_args"] = {"timeout": TIMEOUT}       # how long a locked file may block a read
    elif url.startswith("mssql"):
        opts["connect_args"] = {"timeout": TIMEOUT}       # pyodbc: the query timeout, in seconds
    engine = create_engine(url, **opts)
    # the dialect name, not the text of the URL: a URL object or different casing would slip past a
    # startswith check, and this decides whether a driver-specific attribute is touched at all
    if getattr(getattr(engine, "dialect", None), "name", "") == "mssql":
        _limit_every_statement(engine)
    return engine


def _limit_every_statement(engine) -> None:
    """A time limit on every statement on a SQL Server engine.

    PostgreSQL and MySQL already have one set on the session. SQL Server has no session-level
    statement timeout at all, so its limit has to come from the driver: pyodbc exposes
    `cursor.timeout`, and it is applied here to every cursor the engine opens. The other three
    engines are left alone: `timeout` means something different to their drivers, and touching it
    could change how they behave.
    """
    try:
        from sqlalchemy import event

        @event.listens_for(engine, "before_cursor_execute")
        def _cap(conn, cursor, statement, parameters, context, executemany):   # noqa: ANN001
            try:
                cursor.timeout = TIMEOUT
            except Exception:
                pass
    except Exception:
        pass


def odbc_drivers() -> list[str]:
    """The ODBC drivers this machine has. SQL Server needs one installed beside the app."""
    try:
        import pyodbc
        return [str(d) for d in pyodbc.drivers()]
    except Exception:
        return []


def _reason(exc: Exception) -> str:
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    if isinstance(exc, ModuleNotFoundError) or "no module named" in text:
        return "driver_missing"
    # pyodbc with no SQL Server ODBC driver installed: IM002 / "Data source name not found".
    # Without this the message came out as "bad query", which sends the user looking in the wrong place.
    if ("im002" in text or "data source name not found" in text or "no default driver" in text
            or "driver not found" in text or "can't open lib" in text or "file not found" in text
            and "odbc" in text):
        return "driver_missing"
    if "timeout" in text or "timed out" in text:
        return "timeout"
    if "password" in text or "authentication" in text or "access denied" in text or "login failed" in text:
        return "auth_error"
    if "does not exist" in text or "unknown database" in text or "cannot open" in text or "unable to open" in text:
        return "bad_db"
    if ("could not connect" in text or "connection refused" in text or "could not translate" in text
            or "name or service" in text or "08001" in text or "tcp provider" in text
            or "network-related" in text or "server was not found" in text or "error locating server" in text
            or "no such host" in text or "getaddrinfo" in text):
        return "net_error"
    if "syntax" in text or "no such table" in text or "invalid object" in text or "column" in text:
        return "bad_query"
    return "bad_query" if "error" in name else "net_error"


def _readonly(con, url: str) -> None:
    name = con.engine.dialect.name
    try:
        if name == "sqlite":
            con.exec_driver_sql("PRAGMA query_only = ON")
        elif name == "postgresql":
            con.exec_driver_sql("SET TRANSACTION READ ONLY")
            con.exec_driver_sql(f"SET statement_timeout = {TIMEOUT * 1000}")
        elif name in ("mysql", "mariadb"):
            con.exec_driver_sql("SET SESSION TRANSACTION READ ONLY")
            con.exec_driver_sql(f"SET SESSION MAX_EXECUTION_TIME = {TIMEOUT * 1000}")
        elif name == "mssql":
            # SQL Server has no read-only transaction. The guarantees here are the SELECT-only
            # check (with SELECT ... INTO refused), the lock timeout below, and a read-only login.
            con.exec_driver_sql(f"SET LOCK_TIMEOUT {TIMEOUT * 1000}")
    except Exception:
        pass                              # a server that refuses the setting still only gets a SELECT


def test(url: str) -> tuple[bool, str]:
    """Is the server reachable with these credentials? Returns (ok, error key)."""
    from sqlalchemy import text
    try:
        engine = _engine(url)
        with engine.connect() as con:
            con.execute(text("SELECT 1"))
        engine.dispose()
        return True, ""
    except Exception as exc:
        return False, _reason(exc)


def list_tables(url: str) -> tuple[list[str], str]:
    """Tables and views the login can see, schema-qualified when the dialect needs it."""
    from sqlalchemy import inspect
    try:
        engine = _engine(url)
        insp = inspect(engine)
        out: list[str] = []
        for schema in insp.get_schema_names() or []:
            if schema in ("information_schema", "pg_catalog", "sys", "mysql", "performance_schema"):
                continue
            try:
                names = insp.get_table_names(schema=schema) + insp.get_view_names(schema=schema)
            except Exception:
                continue
            here = getattr(engine.url, "database", None)
            prefix = "" if schema in (None, "public", "dbo", "main", here) else f"{schema}."
            out.extend(sorted(prefix + n for n in names))
        engine.dispose()
        return sorted(set(out)), ("" if out else "no_tables")
    except Exception as exc:
        return [], _reason(exc)


def columns(url: str, table: str) -> tuple[list[str], str]:
    from sqlalchemy import inspect
    if not re.match(r'^[A-Za-z0-9_.]{1,200}$', table or ""):
        return [], "bad_table"
    try:
        engine = _engine(url)
        schema, _, name = table.rpartition(".")
        cols = [c["name"] for c in inspect(engine).get_columns(name, schema=schema or None)]
        engine.dispose()
        return cols, ""
    except Exception as exc:
        return [], _reason(exc)


def quote_table(url: str, table: str) -> str:
    """Quote a table name the way the dialect wants it: MySQL and SQL Server do not take double quotes."""
    parts = [p for p in str(table or "").split(".") if p]
    if str(url).startswith("mysql"):
        return ".".join("`" + p + "`" for p in parts)
    if str(url).startswith("mssql"):
        return ".".join("[" + p + "]" for p in parts)
    return ".".join('"' + p + '"' for p in parts)


def table_query(url: str, table: str) -> str:
    """A SELECT of a whole table or view, quoted for its dialect."""
    return "SELECT * FROM " + quote_table(url, table)


def preview(url: str, table: str, limit: int = 10) -> tuple[pd.DataFrame | None, str]:
    """The first rows of a table or view, so the user can see what is inside before mapping columns."""
    if not re.match(r'^[A-Za-z0-9_.]{1,200}$', table or ""):
        return None, "bad_table"
    quoted = quote_table(url, table)
    n = max(1, int(limit))
    # The limit belongs in the statement itself: asking for a capped result and treating "more rows
    # exist" as an error would refuse to preview every table bigger than the preview.
    query = f"SELECT TOP {n} * FROM {quoted}" if str(url).startswith("mssql") else f"SELECT * FROM {quoted} LIMIT {n}"
    return run_query(url, query, max_rows=n)


def run_query(url: str, query: str, max_rows: int | None = None) -> tuple[pd.DataFrame | None, str]:
    """Run one read statement with a row cap and a time limit. Returns (frame, error key)."""
    from sqlalchemy import text
    if not is_select(query):
        return None, "write_query"
    cap = int(max_rows or MAX_ROWS)
    try:
        engine = _engine(url)
        with engine.connect() as con:
            _readonly(con, url)
            res = con.execute(text(query))
            rows = res.fetchmany(cap + 1)
            cols = list(res.keys())
        engine.dispose()
    except Exception as exc:
        return None, _reason(exc)
    if len(rows) > cap:
        return None, "too_many_rows"
    return pd.DataFrame(rows, columns=cols), ""


# ---------------------------------------------------------------- passwords

def secret_name(parts: dict) -> str:
    """A stable keychain entry name for one connection, with no password inside it."""
    import hashlib
    raw = "|".join(str(parts.get(k) or "") for k in ("dialect", "host", "port", "database", "user"))
    return "waznoun-db-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def keyring_available() -> bool:
    """True only when the keychain can actually keep a password. The Windows backend writes to
    Credential Manager, which works on a home machine with no domain and no extra setup; when the
    backend is the "fail" one the app says so and keeps the password for the session only."""
    try:
        import keyring
        from keyring.backends.fail import Keyring as Fail
        backend = keyring.get_keyring()
        if isinstance(backend, Fail):
            return False
        # a backend that reports it cannot run (locked keychain, no session bus) is not usable either
        try:
            return bool(backend.priority > 0)
        except Exception:
            return True
    except Exception:
        return False


def save_password(name: str, password: str) -> bool:
    """Keep the password in the OS keychain. False when there is no usable keychain on this machine."""
    if not name or not password:
        return False
    try:
        import keyring
        keyring.set_password("Waznoun", name, password)
        return True
    except Exception:
        return False


def get_password(name: str) -> str | None:
    try:
        import keyring
        return keyring.get_password("Waznoun", name)
    except Exception:
        return None


def forget_password(name: str) -> bool:
    try:
        import keyring
        keyring.delete_password("Waznoun", name)
        return True
    except Exception:
        return False


def suggest_mapping(cols: list[str]) -> dict:
    """Guess which column is the date, the revenue and so on, with the same rules as a file upload."""
    from . import schema
    return schema.detect_mapping(pd.DataFrame(columns=list(cols)))
