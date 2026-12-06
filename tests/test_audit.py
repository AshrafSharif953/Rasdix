import json
import os
from pathlib import Path

import pytest

from waznoun import audit


@pytest.fixture(autouse=True)
def tmp_audit(tmp_path, monkeypatch):
    monkeypatch.setenv("WAZNOUN_AUDIT", str(tmp_path / "audit.jsonl"))
    return tmp_path / "audit.jsonl"


def test_record_and_tail_newest_first(tmp_audit):
    audit.record("upload", "ashraf", "sales.csv · 6000 rows")
    audit.record("clean", "ashraf", "3 fixes")
    rows = audit.events(10)
    assert [r["action"] for r in rows] == ["clean", "upload"]
    assert rows[0]["user"] == "ashraf" and "3 fixes" in rows[0]["detail"]
    assert rows[0]["ts"]


def test_count_and_clear(tmp_audit):
    audit.record("sign_in", "ashraf")
    audit.record("sign_out", "ashraf")
    assert audit.count() == 2
    assert audit.clear() is True
    assert audit.count() == 0 and audit.events() == []


def test_unicode_detail_survives(tmp_audit):
    audit.record("upload", "أشرف", "تصدير المبيعات · ٦٠٠٠ صف")
    row = audit.events(1)[0]
    assert row["user"] == "أشرف" and "تصدير المبيعات" in row["detail"]


@pytest.mark.skipif(os.name == "nt", reason="Windows has no POSIX modes; access follows the user's profile ACL")
def test_file_is_private(tmp_audit):
    audit.record("upload", "ashraf")
    assert os.stat(tmp_audit).st_mode & 0o777 == 0o600


def test_broken_file_does_not_crash(tmp_audit):
    tmp_audit.parent.mkdir(parents=True, exist_ok=True)
    tmp_audit.write_text("not json\n{\"ok\": 1}\nalso bad\n", encoding="utf-8")
    rows = audit.events(10)
    assert rows == [{"ok": 1}] or rows == []          # bad lines are skipped, never an exception
    audit.record("upload", "ashraf")                   # appending still works
    assert audit.events(1)[0]["action"] == "upload"


def test_size_guard_keeps_the_newest(monkeypatch, tmp_audit):
    monkeypatch.setattr(audit, "MAX_BYTES", 400)
    monkeypatch.setattr(audit, "KEEP_LINES", 5)
    for i in range(60):
        audit.record("upload", "ashraf", f"file {i}")
    assert audit.count() <= 6                      # trimmed, not left to grow
    rows = audit.events(10)
    assert rows[0]["detail"] == "file 59"          # the newest lines are the ones kept


def test_csv_export(tmp_audit):
    audit.record("upload", "ashraf", 'a "quoted", detail')
    text = audit.as_csv()
    assert text.splitlines()[0] == "time,user,action,detail"
    assert '"a ""quoted"", detail"' in text
