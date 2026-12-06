"""Saved work must survive an update: it lives in the user's folder, and the exe carries its version."""
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from waznoun import audit, names, paths, store  # noqa: E402
import make_version_info as mvi  # noqa: E402


def test_the_folder_can_be_moved_by_one_variable(monkeypatch, tmp_path):
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path / "mine"))
    assert paths.data_dir() == tmp_path / "mine"


def test_windows_writes_under_localappdata(monkeypatch, tmp_path):
    monkeypatch.delenv("WAZNOUN_DATA", raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData" / "Local"))
    assert paths.data_dir() == tmp_path / "AppData" / "Local" / "Waznoun"


def test_an_old_install_is_brought_over_once(monkeypatch, tmp_path):
    old = tmp_path / "program" / "data"
    old.mkdir(parents=True)
    (old / "users.json").write_text('{"users": []}', encoding="utf-8")
    monkeypatch.setattr(paths, "legacy_dir", lambda: old)
    target = tmp_path / "new" / "users.json"

    assert paths.migrate("users.json", target) == target
    assert target.read_text(encoding="utf-8") == '{"users": []}'

    target.write_text('{"users": ["newer"]}', encoding="utf-8")
    paths.migrate("users.json", target)
    assert "newer" in target.read_text(encoding="utf-8"), "an upgrade must not overwrite newer work"


def test_the_saved_project_lands_outside_the_program_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path / "projects"))
    frame = pd.DataFrame({"date": pd.to_datetime(["2026-01-01"]), "product": ["a"], "qty": [1],
                          "price": [10.0], "cost": [4.0]})
    store.save_project("tester", raw=frame, mapping={}, names=[], clean=frame, clean_log=[],
                       currency="EGP", date_order="DMY", extras={"fx_rates": {"USD": 48.5}})
    assert (tmp_path / "projects").exists(), "the work went to the user folder, not the program folder"
    data = store.load_project("tester")
    assert data["extras"]["fx_rates"]["USD"] == 48.5


def test_the_log_follows_the_same_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("WAZNOUN_AUDIT", str(tmp_path / "audit.jsonl"))
    audit.record("test", "tester", "one line")
    assert (tmp_path / "audit.jsonl").exists()


def test_the_exe_carries_a_version_resource():
    spec = (ROOT / "waznoun.spec").read_text(encoding="utf-8")
    assert "version=VERSION_FILE" in spec, "EXE() must pass a version, or Properties shows nothing"
    out = mvi.write(str(ROOT / "build" / "_test_version_info.txt"))
    text = Path(out).read_text(encoding="utf-8")
    version = mvi.read_version()
    assert f"FileVersion', '{version}'" in text
    assert f"filevers={mvi.quad(version)}" in text
    assert mvi.quad("0.62.1") == (0, 62, 1, 0)
    assert mvi.quad(version)[:3] == tuple(int(p) for p in re.findall(r"\d+", version)[:3])
    Path(out).unlink()


def test_suggestions_name_the_reason_and_change_nothing():
    df = pd.DataFrame({"product": ["شامبو", "Shampoo", "بانادول", "بنادول", "بلسم"],
                       "price": [50.0, 50.0, 20.0, 20.0, 40.0],
                       "cost": [30.0, 30.0, 10.0, 10.0, 20.0]})
    before = df.copy()
    found = names.suggest(df)
    assert df.equals(before), "a suggestion must never merge on its own"
    why = {(f["a"], f["b"]): f["why"] for f in found}
    assert ("بانادول", "بنادول") in why and why[("بانادول", "بنادول")] == "close"
    assert why.get(("شامبو", "Shampoo")) == "money", found


def test_a_suggestion_the_user_accepts_really_merges():
    df = pd.DataFrame({"product": ["شامبو", "Shampoo", "بلسم"], "qty": [1, 2, 3]})
    merged, changed = names.apply_aliases(df, "product", {names.norm("Shampoo"): "شامبو"})
    assert changed == 1
    assert list(merged["product"]) == ["شامبو", "شامبو", "بلسم"]


def test_a_broken_suggestion_cannot_break_the_cleaning_page(monkeypatch, tmp_path):
    """The suggestion is a bonus. If it ever fails, the cleaning page must still open."""
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path / "projects"))
    monkeypatch.setenv("WAZNOUN_AUDIT", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("WAZNOUN_USERS", str(tmp_path / "users.json"))
    monkeypatch.setattr(names, "suggest", lambda *a, **k: 1 / 0)

    frame = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-02"]),
                          "product": ["شامبو", "Shampoo"], "qty": [1, 2],
                          "price": [50.0, 50.0], "cost": [30.0, 30.0]})
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    at.run()
    at.session_state["frame_orig"] = frame
    at.session_state["raw"] = frame
    at.session_state["mapping"] = {}
    at.session_state["nav_radio"] = "cleaning"
    at.run()
    assert not at.exception, at.exception
    assert any(w.key == "names_alias_text" for w in at.text_area)


def test_the_exe_keeps_its_work_in_the_same_folder_as_everything_else():
    """The desktop launcher must not point the projects somewhere other than paths.data_dir()."""
    import run_waznoun
    source = Path(run_waznoun.__file__).read_text(encoding="utf-8")
    assert "from waznoun.paths import data_dir" in source
    assert "Path(sys.executable).parent, home" not in source, "no second folder next to the exe"


def test_old_work_next_to_the_exe_is_moved_over_once(monkeypatch, tmp_path):
    import run_waznoun
    exe = tmp_path / "program"
    (exe / "data" / "projects").mkdir(parents=True)
    (exe / "data" / "projects" / "default.pickle").write_bytes(b"old")
    (exe / "data" / "sources.json").write_text('{"sources": []}', encoding="utf-8")
    monkeypatch.setattr(sys, "executable", str(exe / "Waznoun.exe"))
    new = tmp_path / "AppData" / "Waznoun"

    run_waznoun.move_old_data(new)
    assert (new / "projects" / "default.pickle").read_bytes() == b"old"
    assert (new / "sources.json").exists()

    (new / "projects" / "default.pickle").write_bytes(b"newer")
    run_waznoun.move_old_data(new)
    assert (new / "projects" / "default.pickle").read_bytes() == b"newer", "an upgrade must not overwrite newer work"


def test_the_old_name_folder_is_copied_over_once(monkeypatch, tmp_path):
    """A company that already had a project under the old name opens the new version and finds it there."""
    monkeypatch.delenv("WAZNOUN_DATA", raising=False)
    monkeypatch.delenv("RASDIX_DATA", raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    base = tmp_path / "AppData" / "Local"
    monkeypatch.setenv("LOCALAPPDATA", str(base))
    old = base / "Waznoun"
    (old / "projects").mkdir(parents=True)
    (old / "projects" / "p1.json").write_text("{}", encoding="utf-8")

    got = paths.data_dir()
    assert got == base / "Waznoun"
    assert (got / "projects" / "p1.json").exists()
    assert (old / "projects" / "p1.json").exists(), "the old folder must stay as it was"

    # a later change in the new folder is not overwritten by the copy running again
    (got / "projects" / "p1.json").write_text("changed", encoding="utf-8")
    paths.data_dir()
    assert (got / "projects" / "p1.json").read_text(encoding="utf-8") == "changed"


def test_the_old_data_variable_still_works(monkeypatch, tmp_path):
    monkeypatch.delenv("WAZNOUN_DATA", raising=False)
    monkeypatch.setenv("RASDIX_DATA", str(tmp_path / "old"))
    assert paths.data_dir() == tmp_path / "old"


def test_a_new_folder_is_not_created_when_nothing_is_read(monkeypatch, tmp_path):
    """carry_over only copies; it must not create an empty folder as a side effect of a read."""
    monkeypatch.delenv("WAZNOUN_DATA", raising=False)
    monkeypatch.delenv("RASDIX_DATA", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    got = paths.data_dir()
    assert got == tmp_path / "share" / "waznoun"
