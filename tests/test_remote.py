import json
import sqlite3

import pandas as pd
import pytest

from waznoun import remote, schema, sources


def test_sheets_url_accepts_only_google_https():
    assert remote.sheets_url("https://docs.google.com/spreadsheets/d/ABC123/edit#gid=5").endswith("/d/ABC123/export?format=csv&gid=5")
    assert "output=csv" in remote.sheets_url("https://docs.google.com/spreadsheets/d/e/XYZ/pub?output=html")
    for bad in ("http://docs.google.com/spreadsheets/d/A/edit", "https://evil.example/spreadsheets/d/A/edit",
                "https://docs.google.com.evil.example/spreadsheets/d/A", "https://docs.google.com/document/d/A", "", "file:///etc/passwd"):
        with pytest.raises(ValueError):
            remote.sheets_url(bad)


def test_read_sheet_parses_csv_and_detects_sign_in_page():
    csv = b"Date,Product,Quantity,Price\n2025-01-02,A,2,10\n2025-01-03,B,1,5\n"
    df = remote.read_sheet("https://docs.google.com/spreadsheets/d/ABC/edit", fetch=lambda u: (csv, {}))
    assert list(df.columns) == ["Date", "Product", "Quantity", "Price"] and len(df) == 2
    with pytest.raises(ValueError, match="sheet_private"):
        remote.read_sheet("https://docs.google.com/spreadsheets/d/ABC/edit", fetch=lambda u: (b"<!DOCTYPE html><html>", {}))


def test_sql_reads_select_only_from_env_var(tmp_path, monkeypatch):
    db = tmp_path / "shop.db"
    con = sqlite3.connect(db)
    con.execute("create table orders(date text, product text, qty int)")
    con.executemany("insert into orders values (?,?,?)", [("2025-01-01", "A", 1), ("2025-01-02", "B", 2)])
    con.commit(); con.close()
    monkeypatch.setenv("WAZNOUN_DB_TEST", f"sqlite:///{db}")
    df = remote.read_sql("WAZNOUN_DB_TEST", "select * from orders")
    assert len(df) == 2 and list(df.columns) == ["date", "product", "qty"]
    with pytest.raises(ValueError):
        remote.read_sql("PATH", "select 1")                       # only WAZNOUN_DB_ names can be read
    with pytest.raises(ValueError, match="var_unset"):
        remote.read_sql("WAZNOUN_DB_NOPE", "select 1")
    with pytest.raises(ValueError, match="bad_query"):
        remote.read_sql("WAZNOUN_DB_TEST", "insert into orders values ('x','y',1)")   # read-only connection refuses writes
    assert sqlite3.connect(db).execute("select count(*) from orders").fetchone()[0] == 2


def test_sql_row_cap(tmp_path, monkeypatch):
    db = tmp_path / "big.db"
    con = sqlite3.connect(db)
    con.execute("create table t(x int)"); con.executemany("insert into t values (?)", [(i,) for i in range(50)]); con.commit(); con.close()
    monkeypatch.setenv("WAZNOUN_DB_BIG", f"sqlite:///{db}")
    with pytest.raises(Exception):
        remote.read_sql("WAZNOUN_DB_BIG", "select * from t", max_rows=10)


ORDERS = {"orders": [
    {"name": "#1001", "created_at": "2025-03-01T10:00:00+02:00", "email": "a@x.com", "currency": "EGP", "financial_status": "paid",
     "shipping_address": {"city": "Cairo"}, "line_items": [{"title": "Shirt", "quantity": 2, "price": "100.00"}, {"title": "Cap", "quantity": 1, "price": "50.00"}]},
    {"name": "#1002", "created_at": "2025-03-02T11:00:00+02:00", "email": "b@x.com", "currency": "EGP", "cancelled_at": "2025-03-03T00:00:00Z",
     "line_items": [{"title": "Shirt", "quantity": 1, "price": "100.00"}]}]}


def test_shopify_orders_flatten_and_map(monkeypatch):
    monkeypatch.setenv("WAZNOUN_SHOPIFY_T", "tok")
    seen = {}

    def fetch(u):
        seen["u"] = u
        return json.dumps(ORDERS).encode(), {}
    df = remote.read_shopify("demo-shop.myshopify.com", "WAZNOUN_SHOPIFY_T", fetch=fetch)
    assert seen["u"].startswith("https://demo-shop.myshopify.com/admin/api/")
    assert len(df) == 3 and df["Revenue"].sum() == 350
    m = schema.detect_mapping(df)
    assert m["product"] == "Product" and m["revenue"] == "Revenue" and m["date"] == "Date" and m["customer"] == "Customer"
    out = schema.standardize(df, m)
    assert bool(out["cancelled"].sum() >= 1)


def test_shopify_rejects_other_hosts_and_unprefixed_vars(monkeypatch):
    monkeypatch.setenv("WAZNOUN_SHOPIFY_T", "tok")
    with pytest.raises(ValueError, match="bad_shop"):
        remote.read_shopify("evil.example.com", "WAZNOUN_SHOPIFY_T", fetch=lambda u: (b"{}", {}))
    with pytest.raises(ValueError, match="bad_var"):
        remote.read_shopify("demo.myshopify.com", "HOME", fetch=lambda u: (b"{}", {}))


def test_sources_store_names_never_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_SOURCES", str(tmp_path / "s.json"))
    monkeypatch.setenv("WAZNOUN_DB_Q", "sqlite:///secret-address.db")
    r = sources.add("sql", "WAZNOUN_DB_Q", "select 1 as x", "q")
    sources.add("sheets", "https://docs.google.com/spreadsheets/d/ABC/edit", None, "")
    sources.add("shopify", "demo.myshopify.com", "WAZNOUN_SHOPIFY_T", "")
    saved = (tmp_path / "s.json").read_text(encoding="utf-8")
    assert "secret-address" not in saved and "WAZNOUN_DB_Q" in saved
    df, err = sources.read_source(r)
    assert err is None and int(df["x"].iloc[0]) == 1
    for args in (("sql", "PATH", "select 1"), ("sql", "WAZNOUN_DB_Q", "delete from t"), ("sheets", "https://evil.example/x", None),
                 ("shopify", "evil.com", "WAZNOUN_SHOPIFY_T")):
        with pytest.raises(ValueError):
            sources.add(*args)
