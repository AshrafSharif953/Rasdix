"""Sources that live off this machine: a published Google Sheet, a SQL server, the Shopify Admin API.

These are the only places Waznoun makes a network call, and only when the user connects one of them.
Secrets are never saved by Waznoun: a database address or an API token is read from an environment
variable, and only the NAME of that variable is stored. Nothing here is ever written back to the source.

Honest status: the SQL path is tested on SQLite only (other databases need their own driver installed);
the Shopify path is tested against recorded sample data, not a live shop; Google Sheets works with a sheet
that is published to the web or shared as "anyone with the link can view".
"""
from __future__ import annotations

import os
import re
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

from . import loader

MAX_ROWS = loader.MAX_ROWS
TIMEOUT = 30
DB_VAR = re.compile(r"^WAZNOUN_DB_[A-Z0-9_]{1,40}$")
SHOP_VAR = re.compile(r"^WAZNOUN_SHOPIFY_[A-Z0-9_]{1,40}$")
SHOP_HOST = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}\.myshopify\.com$")
GOOGLE_HOSTS = ("docs.google.com", "googleusercontent.com")
SHOPIFY_VERSION = "2024-10"


def sheets_url(url: str) -> str:
    """Return the CSV address for a Google Sheets link, or raise ValueError('bad_sheet_url')."""
    u = urllib.parse.urlparse((url or "").strip())
    if u.scheme != "https" or u.hostname != "docs.google.com" or "/spreadsheets/" not in u.path:
        raise ValueError("bad_sheet_url")
    q = urllib.parse.parse_qs(u.query)
    if "/pub" in u.path:                                   # "Publish to web" link: keep it, make sure it is CSV
        q["output"] = ["csv"]
        return urllib.parse.urlunparse(u._replace(query=urllib.parse.urlencode(q, doseq=True)))
    m = re.search(r"/spreadsheets/d/([A-Za-z0-9_-]+)", u.path)
    if not m:
        raise ValueError("bad_sheet_url")
    gid = (urllib.parse.parse_qs(u.fragment).get("gid") or q.get("gid") or ["0"])[0]
    return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv&gid={urllib.parse.quote(gid)}"


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Follow redirects only inside Google and only over https."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        p = urllib.parse.urlparse(newurl)
        if p.scheme != "https" or not any(p.hostname == h or (p.hostname or "").endswith("." + h) for h in GOOGLE_HOSTS):
            raise urllib.error.URLError("redirect outside Google")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url: str, headers: dict | None = None, opener=None) -> tuple[bytes, dict]:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Waznoun"})
    op = opener or urllib.request.build_opener()
    with op.open(req, timeout=TIMEOUT) as r:
        data = r.read(loader.MAX_BYTES + 1)
        if len(data) > loader.MAX_BYTES:
            raise loader.LoadError("too_big")
        return data, dict(r.headers)


def read_sheet(url: str, fetch=None) -> pd.DataFrame:
    csv_url = sheets_url(url)
    data, _ = (fetch or (lambda u: _get(u, opener=urllib.request.build_opener(_Redirects))))(csv_url)
    if data[:15].lstrip().lower().startswith((b"<!doctype", b"<html")):
        raise ValueError("sheet_private")                  # Google sent a sign-in page: the sheet is not shared
    return loader.load_bytes("sheet.csv", data).df


def db_url(var: str) -> str:
    if not DB_VAR.match(var or ""):
        raise ValueError("bad_var")
    url = os.environ.get(var, "")
    if not url:
        raise ValueError("var_unset")
    return url


def read_sql(var: str, query: str, max_rows: int | None = None) -> pd.DataFrame:
    """Run a SELECT against the database whose address is in the environment variable `var`."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import SQLAlchemyError
    cap = max_rows or MAX_ROWS
    url = db_url(var)
    try:
        engine = create_engine(url)
        with engine.connect() as con:
            name = engine.dialect.name
            if name == "sqlite":
                con.exec_driver_sql("PRAGMA query_only = ON")
            elif name in ("postgresql", "mysql", "mariadb"):
                con.exec_driver_sql("SET TRANSACTION READ ONLY" if name == "postgresql" else "SET SESSION TRANSACTION READ ONLY")
            res = con.execute(text(query))
            rows = res.fetchmany(cap + 1)
            cols = list(res.keys())
        engine.dispose()
    except ModuleNotFoundError as exc:
        raise ValueError("driver_missing") from exc
    except SQLAlchemyError as exc:                         # never echo the error: it can contain the address
        raise ValueError("bad_query") from exc
    if len(rows) > cap:
        raise loader.LoadError("too_many_rows", rows=cap)
    return pd.DataFrame(rows, columns=cols)


def _shopify_rows(orders: list[dict]) -> pd.DataFrame:
    out = []
    for o in orders:
        ship = o.get("shipping_address") or {}
        cust = o.get("customer") or {}
        who = o.get("email") or cust.get("email") or str(cust.get("id") or "")
        for li in o.get("line_items") or []:
            qty = float(li.get("quantity") or 0)
            price = float(li.get("price") or 0)
            out.append({"Order ID": o.get("name") or o.get("id"), "Date": (o.get("created_at") or "")[:19],
                        "Customer": who, "Product": li.get("title"), "Quantity": qty, "Unit Price": price,
                        "Revenue": round(qty * price - float(li.get("total_discount") or 0), 2),
                        "City": ship.get("city"), "Currency": o.get("currency"),
                        "Status": "cancelled" if o.get("cancelled_at") else (o.get("financial_status") or "")})
    return pd.DataFrame(out)


def read_shopify(shop: str, var: str, fetch=None, max_pages: int = 40) -> pd.DataFrame:
    if not SHOP_HOST.match((shop or "").strip().lower()):
        raise ValueError("bad_shop")
    if not SHOP_VAR.match(var or ""):
        raise ValueError("bad_var")
    token = os.environ.get(var, "")
    if not token:
        raise ValueError("var_unset")
    import json
    url = f"https://{shop.strip().lower()}/admin/api/{SHOPIFY_VERSION}/orders.json?status=any&limit=250"
    orders: list[dict] = []
    getter = fetch or (lambda u: _get(u, {"X-Shopify-Access-Token": token, "User-Agent": "Waznoun"}))
    for _ in range(max_pages):
        data, headers = getter(url)
        orders += json.loads(data.decode("utf-8")).get("orders", [])
        nxt = re.search(r'<([^>]+)>;\s*rel="next"', {k.lower(): v for k, v in headers.items()}.get("link", ""))
        if not nxt or urllib.parse.urlparse(nxt.group(1)).hostname != shop.strip().lower():
            break
        url = nxt.group(1)
    df = _shopify_rows(orders)
    if df.empty:
        raise loader.LoadError("empty_file")
    return df
