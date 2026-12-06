"""The database connection: URL building, redaction, the read-only guard, the row cap and the saved record.

Everything here runs against a real SQLite file in a temporary folder, so it works offline in CI.
A live PostgreSQL, MySQL or SQL Server is the only thing these tests cannot cover.
"""
from __future__ import annotations

import json
import sqlite3

import pandas as pd
import pytest

from waznoun import dbconnect, sources


@pytest.fixture()
def shop_db(tmp_path):
    path = tmp_path / "shop.db"
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE sales (order_date TEXT, revenue REAL, cost REAL, customer TEXT, product TEXT);
        INSERT INTO sales VALUES ('2026-01-02', 1200.5, 400.0, 'محمود', 'قميص');
        INSERT INTO sales VALUES ('2026-01-03', 800.0, 250.0, 'سارة', 'حذاء');
        """
    )
    con.commit()
    con.close()
    return str(path)


def test_url_from_sqlite(shop_db):
    url = dbconnect.url_from({"dialect": "sqlite", "path": shop_db})
    assert url == "sqlite:///" + shop_db


def test_url_from_escapes_special_characters():
    url = dbconnect.url_from({"dialect": "postgresql", "host": "db.example.com", "port": 5432,
                              "database": "sales", "user": "read only"}, "p@ss:word/1")
    assert url.startswith("postgresql+psycopg2://")
    assert "p%40ss%3Aword%2F1" in url
    assert "read+only" in url
    assert url.endswith(":5432/sales")


def test_url_from_rejects_missing_host():
    with pytest.raises(ValueError):
        dbconnect.url_from({"dialect": "mysql", "host": "", "database": "x"})
    with pytest.raises(ValueError):
        dbconnect.url_from({"dialect": "oracle", "host": "h"})


def test_redact_hides_the_password():
    url = dbconnect.url_from({"dialect": "mysql", "host": "h", "database": "d", "user": "u"}, "s3cret")
    assert "s3cret" not in dbconnect.redact(url)
    assert "u:***@h" in dbconnect.redact(url)


@pytest.mark.parametrize("q", ["SELECT * FROM sales", "  with t as (select 1) select * from t",
                               "select 1;", "SELECT count(*) FROM sales WHERE product = 'delete'"])
def test_is_select_accepts_reads(q):
    assert dbconnect.is_select(q)


def test_select_into_is_refused(shop_db):
    """A statement that starts with SELECT is not automatically a read: SELECT ... INTO writes."""
    url = dbconnect.url_from({"dialect": "sqlite", "path": shop_db})
    df, err = dbconnect.run_query(url, "SELECT * INTO sales_backup FROM sales")
    assert df is None and err == "write_query"
    tables, _ = dbconnect.list_tables(url)
    assert "sales_backup" not in tables


@pytest.mark.parametrize("q", ["delete from sales", "DROP TABLE sales", "update sales set revenue = 0",
                               "insert into sales values (1)", "select 1; drop table sales", "",
                               "SELECT * INTO sales_backup FROM sales",        # SQL Server: creates a table
                               "select * from openrowset('x','y','z')",
                               "with t as (select 1) delete from sales"])
def test_is_select_refuses_writes(q):
    assert not dbconnect.is_select(q)


def test_test_connection(shop_db):
    ok, err = dbconnect.test(dbconnect.url_from({"dialect": "sqlite", "path": shop_db}))
    assert ok and err == ""


def test_list_tables_and_columns(shop_db):
    url = dbconnect.url_from({"dialect": "sqlite", "path": shop_db})
    tables, err = dbconnect.list_tables(url)
    assert "sales" in tables and err == ""
    cols, cerr = dbconnect.columns(url, "sales")
    assert cerr == "" and "revenue" in cols


def test_preview_shows_the_first_rows(shop_db):
    url = dbconnect.url_from({"dialect": "sqlite", "path": shop_db})
    df, err = dbconnect.preview(url, "sales")
    assert err == "" and len(df) == 2 and "revenue" in df.columns


def test_preview_refuses_a_strange_table_name(shop_db):
    url = dbconnect.url_from({"dialect": "sqlite", "path": shop_db})
    df, err = dbconnect.preview(url, "sales; drop table sales")
    assert df is None and err == "bad_table"


def test_run_query_refuses_a_write(shop_db):
    url = dbconnect.url_from({"dialect": "sqlite", "path": shop_db})
    df, err = dbconnect.run_query(url, "delete from sales")
    assert df is None and err == "write_query"
    assert dbconnect.preview(url, "sales")[0].shape[0] == 2          # the rows are still there


def test_run_query_row_cap(shop_db):
    url = dbconnect.url_from({"dialect": "sqlite", "path": shop_db})
    df, err = dbconnect.run_query(url, "SELECT * FROM sales", max_rows=1)
    assert df is None and err == "too_many_rows"


def test_suggest_mapping_finds_the_roles():
    got = dbconnect.suggest_mapping(["order_date", "revenue", "cost", "customer", "product"])
    assert got.get("date") == "order_date"
    assert got.get("revenue") == "revenue"
    assert got.get("cost") == "cost"


def test_add_db_never_stores_the_password(shop_db, tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_SOURCES", str(tmp_path / "sources.json"))
    rec = sources.add_db({"dialect": "sqlite", "path": shop_db}, table="sales",
                         mapping={"date": "order_date", "revenue": "revenue"})
    assert rec["kind"] == "db" and rec["table"] == "sales"
    saved = json.loads((tmp_path / "sources.json").read_text(encoding="utf-8"))
    assert saved and saved[0]["kind"] == "db"
    text = json.dumps(saved, ensure_ascii=False)
    assert "password" not in text.lower() or saved[0].get("parts", {}).get("password") is None
    assert saved[0]["mapping"]["revenue"] == "revenue"


def test_add_db_refuses_a_write_query(shop_db, tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_SOURCES", str(tmp_path / "sources.json"))
    with pytest.raises(ValueError):
        sources.add_db({"dialect": "sqlite", "path": shop_db}, table="sales", query="delete from sales")


def test_read_db_reads_the_saved_table(shop_db, tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_SOURCES", str(tmp_path / "sources.json"))
    rec = sources.add_db({"dialect": "sqlite", "path": shop_db}, table="sales")
    df, err = sources.read_source(rec)
    assert err is None and len(df) == 2


def test_read_db_asks_for_a_missing_password(shop_db, tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_SOURCES", str(tmp_path / "sources.json"))
    rec = sources.add_db({"dialect": "postgresql", "host": "db.example.com", "port": 5432,
                          "database": "sales", "user": "readonly"}, table="sales", needs_password=True)
    monkeypatch.setattr(dbconnect, "get_password", lambda name: None)
    df, err = sources.read_source(rec)
    assert df is None and err == "no_password"


def test_secret_name_is_stable_and_has_no_password():
    parts = {"dialect": "mysql", "host": "h", "port": 3306, "database": "d", "user": "u"}
    assert dbconnect.secret_name(parts) == dbconnect.secret_name(dict(parts))
    assert dbconnect.secret_name(parts).startswith("waznoun-db-")


def test_connection_errors_map_to_keys():
    ok, err = dbconnect.test("postgresql+psycopg2://u:p@127.0.0.1:1/none")
    assert ok is False
    assert err in dbconnect.ERRORS
