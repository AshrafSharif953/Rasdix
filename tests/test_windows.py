"""Windows-only paths that the Linux test machine cannot run: file names, user keys, absolute sources,
the weekly-task exit code and the two error messages a Windows user actually hits (a missing ODBC
driver, a server that does not answer). Everything here is decided by ordinary Python, so it runs
everywhere and would have caught the bug on any machine."""
import subprocess
import sys
from pathlib import Path

import pytest

from waznoun import dbconnect, imports, paths, sources, store


# ---- file names ---------------------------------------------------------------------------------

def test_arabic_name_is_kept_as_it_is():
    assert paths.safe_name("تقرير المبيعات ٢٠٢٥.csv") == "تقرير المبيعات ٢٠٢٥.csv"


@pytest.mark.parametrize("given", ['sales:2025?.csv', 'a<b>c|d.csv', 'x"y.csv', "back\\slash.csv"])
def test_characters_windows_refuses_are_replaced(given):
    out = paths.safe_name(given)
    assert not (set(out) & set('<>:"/\\|?*')), out
    assert out.endswith(".csv")


def test_a_path_sent_as_a_name_becomes_just_the_name():
    assert paths.safe_name("../../etc/passwd") == "passwd"
    assert paths.safe_name(r"C:\Users\you\Desktop\sales.xlsx") == "sales.xlsx"


def test_a_windows_device_name_is_made_safe():
    assert paths.safe_name("CON") != "CON"
    assert paths.safe_name("nul.csv").upper() != "NUL.CSV"


def test_a_very_long_name_is_shortened_but_keeps_its_extension():
    out = paths.safe_name("ا" * 300 + ".xlsx")
    assert len(out) < 100 and out.endswith(".xlsx")


def test_an_empty_name_still_gives_a_file():
    assert paths.safe_name("") == "file"
    assert paths.safe_name("...") == "file"


# ---- one saved project per user ----------------------------------------------------------------

def test_two_arabic_user_names_do_not_share_one_saved_project():
    assert store._key("أشرف") != store._key("محمد")
    assert store._key("أشرف").isascii() and len(store._key("أشرف")) < 60


def test_ascii_user_names_keep_their_old_file_name():
    assert store._key("Ashraf") == "Ashraf"
    assert store._key(None) == "default"


# ---- a saved source is stored as an absolute path ----------------------------------------------

def test_a_relative_source_path_is_saved_absolute(tmp_path, monkeypatch):
    (tmp_path / "sales.csv").write_text("date,revenue\n2025-01-01,5\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("WAZNOUN_SOURCES", str(tmp_path / "sources.json"))
    rec = sources.add("file", "sales.csv")
    assert Path(rec["path"]).is_absolute()
    assert Path(rec["path"]) == (tmp_path / "sales.csv").resolve()


# ---- the weekly task ---------------------------------------------------------------------------

def test_schtasks_output_that_cannot_be_decoded_is_not_a_failure(monkeypatch):
    class Done:
        returncode = 0
        stdout = "تم إنشاء المهمة بنجاح"
        stderr = ""

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(imports.subprocess, "run", lambda *a, **k: Done())
    assert imports._schtasks(["/Query", "/TN", imports.TASK_NAME])[0] == 0


def test_import_due_exits_non_zero_when_the_import_raises(monkeypatch, tmp_path):
    """Task Scheduler shows the exit code as the last run result: a crash must not look like success."""
    monkeypatch.setattr(sys, "argv", ["Waznoun.exe", "--import-due"])
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path))

    def boom(*a, **k):
        raise RuntimeError("source exploded")

    monkeypatch.setattr(imports, "run_due", boom)
    import run_waznoun
    assert run_waznoun.main() == 1
    log = (tmp_path / "logs" / "waznoun.log").read_text(encoding="utf-8")
    assert "import-due failed" in log and "source exploded" in log


# ---- the two Windows error messages ------------------------------------------------------------

def test_a_missing_sql_server_odbc_driver_is_not_reported_as_a_bad_query():
    exc = Exception("('IM002', '[IM002] [Microsoft][ODBC Driver Manager] Data source name not found "
                    "and no default driver specified')")
    assert dbconnect._reason(exc) == "driver_missing"


def test_a_server_that_does_not_answer_is_a_network_error():
    exc = Exception("('08001', '[08001] [Microsoft][ODBC Driver 18 for SQL Server]TCP Provider: "
                    "Error code 0x2749')")
    assert dbconnect._reason(exc) == "net_error"


def test_a_refused_login_is_an_auth_error():
    exc = Exception("('28000', '[28000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]"
                    "Login failed for user \\'sa\\'.')")
    assert dbconnect._reason(exc) == "auth_error"


# ---- the data folder ---------------------------------------------------------------------------

def test_writable_reports_the_data_folder_state(tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path / "data"))
    assert paths.writable() is True
    assert (tmp_path / "data").is_dir()


def test_a_replace_that_is_briefly_locked_is_retried(tmp_path, monkeypatch):
    target = tmp_path / "sources.json"
    target.write_text("old", encoding="utf-8")
    tmp = tmp_path / "sources.tmp"
    tmp.write_text("new", encoding="utf-8")
    calls = {"n": 0}
    real = paths.os.replace

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] < 3:
            raise PermissionError("held open by an antivirus scan")
        return real(src, dst)

    monkeypatch.setattr(paths.os, "replace", flaky)
    monkeypatch.setattr(paths.time, "sleep", lambda s: None)
    paths.replace_with_retry(tmp, target)
    assert target.read_text(encoding="utf-8") == "new"
    assert calls["n"] == 3


# ---- SQL Server has no session statement timeout, so the driver has to carry it ---------------

def test_every_statement_gets_a_time_limit_from_the_driver():
    from sqlalchemy import create_engine
    from waznoun import dbconnect

    engine = create_engine("sqlite://")
    dbconnect._limit_every_statement(engine)

    class FakeCursor:
        timeout = 0

    cur = FakeCursor()
    for listener in engine.dispatch.before_cursor_execute:
        listener(None, cur, "select 1", None, None, False)
    assert cur.timeout == dbconnect.TIMEOUT


def test_a_cursor_that_cannot_take_a_timeout_is_left_alone():
    from sqlalchemy import create_engine
    from waznoun import dbconnect

    engine = create_engine("sqlite://")
    dbconnect._limit_every_statement(engine)

    class Locked:
        @property
        def timeout(self):
            raise RuntimeError("read-only attribute")

    for listener in engine.dispatch.before_cursor_execute:
        listener(None, Locked(), "select 1", None, None, False)   # must not raise


def test_select_into_is_refused_for_sql_server():
    assert dbconnect.is_select("SELECT * INTO backup FROM sales") is False
    assert dbconnect.is_select("select top 10 * from sales") is True


# ---- wrong passwords cannot be guessed all night ------------------------------------------------

def test_five_wrong_passwords_stop_the_name_for_five_minutes(tmp_path, monkeypatch):
    from waznoun import accounts

    monkeypatch.setenv("WAZNOUN_USERS", str(tmp_path / "users.json"))
    monkeypatch.setenv("WAZNOUN_ATTEMPTS", str(tmp_path / "attempts.json"))
    accounts.create_user("sara", "correct horse battery", "admin")
    for _ in range(accounts.MAX_FAILS - 1):
        assert accounts.login("sara", "wrong")[0] == "bad"
    assert accounts.login("sara", "wrong")[0] == "locked"
    # even the right password waits: that is what the stop is for
    assert accounts.login("sara", "correct horse battery")[0] == "locked"
    assert 0 < accounts.locked_for("sara") <= accounts.LOCK_SECONDS


def test_a_good_password_clears_the_count(tmp_path, monkeypatch):
    from waznoun import accounts

    monkeypatch.setenv("WAZNOUN_USERS", str(tmp_path / "users.json"))
    monkeypatch.setenv("WAZNOUN_ATTEMPTS", str(tmp_path / "attempts.json"))
    accounts.create_user("omar", "another long password", "analyst")
    for _ in range(accounts.MAX_FAILS - 1):
        accounts.login("omar", "nope")
    status, user = accounts.login("omar", "another long password")
    assert status == "ok" and user.name == "omar"
    assert accounts.locked_for("omar") == 0
    # the counter started again: four more wrong ones are not a lock
    for _ in range(accounts.MAX_FAILS - 1):
        assert accounts.login("omar", "nope")[0] == "bad"


def test_the_stop_ends_by_itself(tmp_path, monkeypatch):
    from waznoun import accounts

    monkeypatch.setenv("WAZNOUN_USERS", str(tmp_path / "users.json"))
    monkeypatch.setenv("WAZNOUN_ATTEMPTS", str(tmp_path / "attempts.json"))
    accounts.create_user("nour", "yet another password", "viewer")
    for _ in range(accounts.MAX_FAILS):
        accounts.login("nour", "bad")
    assert accounts.locked_for("nour") > 0
    import time as _t
    real = _t.time
    monkeypatch.setattr(accounts.time, "time", lambda: real() + accounts.LOCK_SECONDS + 1)
    status, user = accounts.login("nour", "yet another password")
    assert status == "ok" and user is not None


# ---- an old saved project gets the new column instead of breaking -----------------------------

def test_a_project_saved_before_the_returned_column_still_opens(tmp_path, monkeypatch, frame):
    import pickle
    from waznoun import store

    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path))
    old = frame.copy()
    old["status"] = ["Returned"] + ["Completed"] * (len(old) - 1)
    old = old.drop(columns=[c for c in ("returned",) if c in old.columns])
    path = store.path_for("sara")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps({"raw": old, "clean": old, "mapping": {}, "saved_at": "2026-01-01"}))
    back = store.load_project("sara")
    assert back is not None
    assert "returned" in back["raw"].columns
    assert bool(back["raw"]["returned"].iloc[0]) is True
    assert bool(back["raw"]["returned"].iloc[1]) is False


def test_a_short_arabic_fragment_is_not_treated_as_a_return():
    """'رد' on its own matched مورد and تردد. The longer words still count."""
    from waznoun import schema

    assert "رد" not in schema.RETURN_WORDS
    for word in ("مرتجع", "مسترجع", "استرجاع", "مردود"):
        assert word in schema.RETURN_WORDS


def test_only_sql_server_engines_get_the_cursor_limit(monkeypatch):
    """Setting `timeout` on a psycopg2 or sqlite cursor means something else, so it is not touched."""
    from waznoun import dbconnect

    class FakeEngine:
        def __init__(self, url):
            self.url = url

            class D:
                name = "mssql" if str(url).startswith("mssql") else "sqlite"
            self.dialect = D()

    seen = []
    import sqlalchemy
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda url, **kw: FakeEngine(url))
    monkeypatch.setattr(dbconnect, "_limit_every_statement", lambda engine: seen.append(str(engine.url)))
    dbconnect._engine("sqlite://")
    assert seen == []
    dbconnect._engine("mssql+pyodbc://user:pass@host/db?driver=ODBC+Driver+18+for+SQL+Server")
    assert seen and seen[-1].startswith("mssql")


def test_an_old_project_is_recounted_not_just_given_a_column(tmp_path, monkeypatch, frame):
    """A project saved before the fix has returns marked as cancelled, and that is what overstated its
    revenue. Opening it has to recompute the flag from the status column, not keep the stale one."""
    import pickle
    from waznoun import metrics, store

    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path))
    old = frame.copy()
    old["status"] = ["Returned"] + ["Completed"] * (len(old) - 1)
    old["cancelled"] = True                 # what the old version stored: the return counted as cancelled
    old = old.drop(columns=[c for c in ("returned",) if c in old.columns])
    path = store.path_for("sara")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps({"raw": old, "clean": old, "mapping": {}, "saved_at": "2026-01-01"}))
    back = store.load_project("sara")
    assert bool(back["raw"]["cancelled"].iloc[0]) is False
    assert bool(back["raw"]["returned"].iloc[0]) is True
    live = back["raw"][~back["raw"]["cancelled"]]
    assert len(live) == len(old)               # the return is back in the totals
