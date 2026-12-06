import os
from pathlib import Path

import pandas as pd
import pytest

from waznoun import store


@pytest.fixture(autouse=True)
def tmp_projects(tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path / "projects"))
    yield tmp_path / "projects"


def frame():
    return pd.DataFrame({"date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
                         "revenue": [10.0, 20.0], "product": ["a", "b"]})


def test_roundtrip_keeps_file_and_cleaning():
    raw = frame()
    clean = raw.drop(index=1)
    store.save_project("ashraf", raw=raw, mapping={"revenue": "revenue"}, names=["sales.csv"],
                       clean=clean, clean_log=["dropped 1 duplicate"], currency="EGP", date_order="dmy")
    data = store.load_project("ashraf")
    assert data is not None
    assert len(data["raw"]) == 2 and len(data["clean"]) == 1
    assert data["names"] == ["sales.csv"] and data["currency"] == "EGP"
    assert data["clean_log"] == ["dropped 1 duplicate"] and data["date_order"] == "dmy"


def test_info_reports_rows_and_path():
    store.save_project("ashraf", raw=frame(), names=["sales.csv"])
    meta = store.info("ashraf")
    assert meta["rows"] == 2 and meta["cols"] == 3 and meta["names"] == ["sales.csv"]
    assert meta["path"].endswith("ashraf.pickle") and meta["cleaned"] is False


def test_one_project_per_user_and_isolation():
    store.save_project("ashraf", raw=frame())
    assert store.info("mona") is None
    assert store.load_project("mona") is None
    store.save_project("mona", raw=frame().head(1))
    assert store.info("ashraf")["rows"] == 2
    assert store.info("mona")["rows"] == 1


def test_delete_removes_file_and_meta():
    store.save_project("ashraf", raw=frame())
    assert store.delete_project("ashraf") is True
    assert store.info("ashraf") is None and store.load_project("ashraf") is None
    assert store.delete_project("ashraf") is False


def test_corrupt_file_does_not_crash():
    p = store.path_for("ashraf")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"not a pickle at all")
    assert store.load_project("ashraf") is None
    assert store.info("ashraf")["corrupt"] is True


def test_nothing_to_save():
    with pytest.raises(ValueError):
        store.save_project("ashraf", raw=None)


@pytest.mark.skipif(os.name == "nt", reason="Windows has no POSIX modes; access follows the user's profile ACL")
def test_file_is_private():
    p = store.save_project("ashraf", raw=frame())
    mode = os.stat(p).st_mode & 0o777
    assert mode == 0o600


def test_user_name_is_made_safe():
    store.save_project("../../etc/passwd", raw=frame())
    p = store.path_for("../../etc/passwd")
    assert p.parent == Path(os.environ["WAZNOUN_PROJECTS"])
    assert "/" not in p.name and ".." not in p.name
