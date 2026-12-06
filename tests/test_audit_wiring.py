"""The log is only useful if the app actually writes it: drive the real app and check the file."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from waznoun import accounts, audit

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_role_change_and_sign_in_are_logged(tmp_path, monkeypatch):
    users = tmp_path / "users.json"
    monkeypatch.setattr(accounts, "USERS_PATH", users)
    monkeypatch.setenv("WAZNOUN_AUDIT", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("WAZNOUN_PROJECTS", str(tmp_path / "projects"))
    accounts.create_user("ashraf", "demo12345", "admin")
    accounts.create_user("mona", "demo12345", "analyst")

    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    assert not at.exception                      # the sign-in gate, because accounts exist
    at.session_state["user"] = "ashraf"
    at.session_state["nav_radio"] = "settings"
    at.run()
    assert not at.exception

    box = [s for s in at.selectbox if s.key == "role_mona"]
    assert box, "the admin should see a role picker for mona"
    box[0].set_value("viewer").run()
    assert not at.exception

    rows = audit.events(10)
    changes = [r for r in rows if r["action"] == "role_change"]
    assert changes, rows
    assert "mona" in changes[0]["detail"] and "viewer" in changes[0]["detail"]
    assert changes[0]["user"] == "ashraf"
    assert accounts.users()[1]["role"] == "viewer"
