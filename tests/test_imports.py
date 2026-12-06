"""Weekly import: due logic, a dated copy, one log line each, errors logged, never replaces the working data."""
import json
from datetime import datetime, timedelta

import pandas as pd
import pytest

from waznoun import imports, sources


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("WAZNOUN_SOURCES", str(tmp_path / "sources.json"))
    return tmp_path


def _csv(env, rows=5, name="sales.csv"):
    p = env / name
    pd.DataFrame({"date": pd.date_range("2025-01-01", periods=rows), "revenue": range(100, 100 + rows)}).to_csv(p, index=False)
    return p


def test_off_by_default_and_due_only_after_a_week(env):
    rec = sources.add("file", str(_csv(env)))
    assert not imports.is_due(rec)
    rec = imports.set_weekly(rec["id"], True)
    now = datetime(2026, 3, 2, 9, 0)
    assert imports.is_due(rec, now)                                     # never imported
    rec = dict(rec, last_import=(now - timedelta(days=3)).strftime(imports.STAMP))
    assert not imports.is_due(rec, now)
    rec = dict(rec, last_import=(now - timedelta(days=7)).strftime(imports.STAMP))
    assert imports.is_due(rec, now)


def test_run_due_imports_copies_and_logs_once(env):
    rec = sources.add("file", str(_csv(env, 5)))
    imports.set_weekly(rec["id"], True)
    now = datetime(2026, 3, 2, 9, 0)
    out = imports.run_due("task", now)
    assert len(out) == 1 and out[0]["status"] == "ok" and out[0]["rows"] == 5 and out[0]["trigger"] == "task"
    assert imports.latest_copy(rec["id"]).exists()
    assert len(imports.read_log()) == 1
    assert imports.run_due("app", now + timedelta(hours=1)) == []         # nothing is due an hour later
    assert len(imports.read_log()) == 1


def test_second_week_logs_the_change_in_rows(env):
    p = _csv(env, 5)
    rec = sources.add("file", str(p))
    imports.set_weekly(rec["id"], True)
    t0 = datetime(2026, 3, 2, 9, 0)
    imports.run_due("task", t0)
    _csv(env, 8)
    out = imports.run_due("app", t0 + timedelta(days=7))
    assert out[0]["rows"] == 8 and out[0]["change"] == 3


def test_a_failed_import_is_logged_and_retried_tomorrow_not_on_every_open(env):
    rec = sources.add("file", str(_csv(env)))
    imports.set_weekly(rec["id"], True)
    (env / "sales.csv").unlink()
    t0 = datetime(2026, 3, 2, 9, 0)
    out = imports.run_due("app", t0)
    assert out[0]["status"] == "error" and out[0]["note"]
    assert imports.run_due("app", t0 + timedelta(hours=2)) == []
    assert len(imports.run_due("app", t0 + timedelta(days=1, minutes=1))) == 1
    assert [e["status"] for e in imports.read_log()] == ["error", "error"]


def test_loading_the_copy_marks_it_seen_and_keeps_rows(env):
    rec = sources.add("file", str(_csv(env, 6)))
    imports.set_weekly(rec["id"], True)
    imports.run_due("app", datetime(2026, 3, 2, 9, 0))
    assert [r["id"] for r in imports.unseen()] == [rec["id"]]
    fresh = [r for r in sources.list_sources() if r["id"] == rec["id"]][0]
    df = imports.load_copy(fresh)
    assert len(df) == 6 and imports.unseen() == []


def test_only_four_copies_are_kept(env):
    rec = sources.add("file", str(_csv(env)))
    imports.set_weekly(rec["id"], True)
    t0 = datetime(2026, 1, 5, 9, 0)
    for i in range(6):
        imports.run_due("task", t0 + timedelta(days=7 * i))
    assert len(list(imports.folder().glob(f"{rec['id']}-*.csv"))) == imports.KEEP_COPIES


def test_a_stale_lock_does_not_block_and_a_live_one_does(env):
    rec = sources.add("file", str(_csv(env)))
    imports.set_weekly(rec["id"], True)
    lock = imports.folder() / ".lock"
    lock.write_text("x")
    assert imports.run_due("app", datetime(2026, 3, 2, 9, 0)) == []        # another run is in progress
    import os
    import time
    old = time.time() - 3600
    os.utime(lock, (old, old))
    assert len(imports.run_due("app", datetime(2026, 3, 2, 9, 0))) == 1


def test_schedule_is_windows_only_and_needs_the_installed_exe():
    import sys
    if not sys.platform.startswith("win"):
        assert imports.set_task(True) == "not_windows" and not imports.task_enabled()
    assert imports.task_command() is None            # not frozen in the tests
