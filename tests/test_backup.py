"""A backup is only worth having if it comes back: export, wipe, restore, and never undo newer work."""
import io
import time
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from waznoun import accounts, audit, backup, store


def _frame():
    return pd.DataFrame({"date": pd.to_datetime(["2026-01-01"]), "product": ["a"], "qty": [1],
                         "price": [10.0], "cost": [4.0]})


@pytest.fixture
def env(monkeypatch, tmp_path):
    data = tmp_path / "data"
    monkeypatch.setenv("WAZNOUN_DATA", str(data))
    monkeypatch.setenv("WAZNOUN_PROJECTS", str(data / "projects"))
    monkeypatch.setenv("WAZNOUN_AUDIT", str(data / "audit.jsonl"))
    monkeypatch.setenv("WAZNOUN_USERS", str(data / "users.json"))
    monkeypatch.setenv("WAZNOUN_SOURCES", str(data / "sources.json"))
    return data


def test_a_backup_brings_the_work_back_on_a_new_machine(env, tmp_path):
    store.save_project("mona", raw=_frame(), clean=_frame(), extras={"fx_rates": {"USD": 48.5}})
    audit.record("export_pdf", "mona", "one")
    blob = backup.export_bytes("before the laptop died")

    for f in (env / "projects").glob("*"):
        f.unlink()
    assert store.load_project("mona") is None

    res = backup.restore_bytes(blob)
    assert res["error"] == ""
    assert "mona.pickle" in res["restored"]
    data = store.load_project("mona")
    assert data is not None and data["extras"]["fx_rates"]["USD"] == 48.5
    assert any(r["action"] == "export_pdf" for r in audit.events(10))


def test_a_restore_never_overwrites_work_that_is_newer(env):
    store.save_project("mona", raw=_frame(), clean=_frame())
    blob = backup.export_bytes()

    time.sleep(2.1)                      # a zip stores whole seconds; make the newer copy clearly newer
    newer = _frame()
    newer.loc[0, "price"] = 999.0
    store.save_project("mona", raw=newer, clean=newer)

    res = backup.restore_bytes(blob)
    assert "mona.pickle" in res["skipped_newer"]
    assert store.load_project("mona")["raw"]["price"].iloc[0] == 999.0


def test_the_user_can_force_it_when_they_mean_it(env):
    store.save_project("mona", raw=_frame(), clean=_frame())
    blob = backup.export_bytes()
    time.sleep(2.1)
    newer = _frame()
    newer.loc[0, "price"] = 999.0
    store.save_project("mona", raw=newer, clean=newer)

    res = backup.restore_bytes(blob, overwrite_newer=True)
    assert "mona.pickle" in res["restored"]
    assert store.load_project("mona")["raw"]["price"].iloc[0] == 10.0


def test_a_stranger_file_is_refused_and_nothing_is_written(env):
    assert backup.restore_bytes(b"hello")["error"] == "not_a_backup"
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("readme.txt", "nothing to do with waznoun")
    assert backup.restore_bytes(bad.getvalue())["error"] == "not_a_backup"


def test_a_backup_from_a_newer_app_is_refused(env):
    store.save_project("mona", raw=_frame(), clean=_frame())
    blob = backup.export_bytes()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        manifest = z.read(backup.MANIFEST).decode("utf-8")
    bumped = io.BytesIO()
    with zipfile.ZipFile(bumped, "w") as z:
        z.writestr(backup.MANIFEST, manifest.replace('"format": 1', '"format": 99'))
    assert backup.restore_bytes(bumped.getvalue())["error"] == "newer_format"


def test_a_path_inside_the_zip_cannot_escape_the_folder(env):
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w") as z:
        z.writestr(backup.MANIFEST, '{"format": 1, "made_at": "x"}')
        z.writestr("files/projects/../../evil.pickle", b"bad")
        z.writestr("files/elsewhere/evil.pickle", b"bad")
    res = backup.restore_bytes(blob.getvalue())
    assert res["restored"] == []
    assert res["ignored"]
    assert not (env.parent / "evil.pickle").exists()


def test_the_summary_counts_what_would_be_saved(env):
    store.save_project("mona", raw=_frame(), clean=_frame())
    audit.record("x", "mona", "y")
    info = backup.summary()
    assert info["files"] >= 2 and info["bytes"] > 0
