import os
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from waznoun import sources


@pytest.fixture(autouse=True)
def tmp_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_SOURCES", str(tmp_path / "sources.json"))
    return tmp_path


@pytest.fixture
def csv_file(tmp_path):
    p = tmp_path / "sales.csv"
    pd.DataFrame({"date": ["2025-01-01", "2025-01-02"], "revenue": [10.0, 20.0]}).to_csv(p, index=False)
    return p


@pytest.fixture
def db_file(tmp_path):
    p = tmp_path / "shop.db"
    con = sqlite3.connect(p)
    con.execute("create table orders (id integer, revenue real)")
    con.executemany("insert into orders values (?, ?)", [(1, 10.0), (2, 20.0), (3, 30.0)])
    con.commit()
    con.close()
    return p


def test_add_list_remove(csv_file):
    rec = sources.add("file", str(csv_file))
    assert [r["id"] for r in sources.list_sources()] == [rec["id"]]
    assert rec["label"] == "sales.csv"
    assert sources.remove(rec["id"]) is True
    assert sources.list_sources() == []
    assert sources.remove("nope") is False


def test_same_source_is_not_added_twice(csv_file):
    a = sources.add("file", str(csv_file))
    b = sources.add("file", str(csv_file))
    assert a["id"] == b["id"] and len(sources.list_sources()) == 1


def test_read_csv(csv_file):
    rec = sources.add("file", str(csv_file))
    df, err = sources.read_source(rec)
    assert err is None and len(df) == 2 and "revenue" in df.columns


def test_folder_takes_the_newest_file(tmp_path):
    folder = tmp_path / "drop"
    folder.mkdir()
    pd.DataFrame({"revenue": [1.0]}).to_csv(folder / "old.csv", index=False)
    pd.DataFrame({"revenue": [1.0, 2.0, 3.0]}).to_csv(folder / "new.csv", index=False)
    os.utime(folder / "old.csv", (1, 1))
    rec = sources.add("folder", str(folder))
    df, err = sources.read_source(rec)
    assert err is None and len(df) == 3


def test_empty_folder_says_so(tmp_path):
    folder = tmp_path / "drop"
    folder.mkdir()
    rec = sources.add("folder", str(folder))
    df, err = sources.read_source(rec)
    assert df is None and err == "empty_folder"


def test_sqlite_read(db_file):
    rec = sources.add("sqlite", str(db_file), query="select id, revenue from orders order by id")
    df, err = sources.read_source(rec)
    assert err is None and len(df) == 3 and df["revenue"].sum() == 60.0


def test_sqlite_write_query_is_refused(db_file):
    with pytest.raises(ValueError) as e:
        sources.add("sqlite", str(db_file), query="delete from orders")
    assert str(e.value) == "write_query"


def test_sqlite_bad_query_is_an_error_not_a_crash(db_file):
    rec = sources.add("sqlite", str(db_file), query="select nope from orders")
    df, err = sources.read_source(rec)
    assert df is None and err == "bad_query"


def test_sqlite_cannot_write_even_if_the_words_pass(tmp_path, db_file):
    rec = {"kind": "sqlite", "path": str(db_file), "query": "select * from orders; drop table orders"}
    df, err = sources.read_source(rec)
    assert df is None and err == "write_query"
    con = sqlite3.connect(db_file)
    assert con.execute("select count(*) from orders").fetchone()[0] == 3
    con.close()


def test_missing_path_and_bad_type(tmp_path):
    with pytest.raises(ValueError) as e:
        sources.add("file", str(tmp_path / "nope.csv"))
    assert str(e.value) == "missing_path"
    bad = tmp_path / "x.pdf"
    bad.write_bytes(b"%PDF-1.4")
    with pytest.raises(ValueError) as e:
        sources.add("file", str(bad))
    assert str(e.value) == "bad_type"
    with pytest.raises(ValueError) as e:
        sources.add("cloud", "anything")
    assert str(e.value) == "bad_kind"


def test_refresh_remembers_rows(csv_file):
    rec = sources.add("file", str(csv_file))
    got, df, err = sources.refresh(rec["id"])
    assert err is None and got["last_rows"] == 2 and got["last_read"]
    assert sources.list_sources()[0]["last_rows"] == 2


@pytest.mark.skipif(os.name == "nt", reason="Windows has no POSIX modes; access follows the user's profile ACL")
def test_file_is_private(csv_file):
    sources.add("file", str(csv_file))
    mode = os.stat(os.environ["WAZNOUN_SOURCES"]).st_mode & 0o777
    assert mode == 0o600
