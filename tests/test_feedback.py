"""The one rating question: asked after the first report, saved on this machine, never sent."""
import json
import os

import pytest

from waznoun import feedback, paths


@pytest.fixture(autouse=True)
def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path))
    yield


def test_nothing_is_asked_before_a_report():
    assert feedback.should_ask() is False
    feedback.report_made()
    assert feedback.should_ask() is True


def test_the_answer_stops_the_question_for_good():
    feedback.report_made()
    feedback.save_rating(4, "التقرير واضح")
    assert feedback.should_ask() is False
    feedback.report_made()
    feedback.report_made()
    assert feedback.should_ask() is False
    data = feedback.load()
    assert data["stars"] == 4 and data["note"] == "التقرير واضح" and data["answered_at"]


def test_later_hides_it_until_the_next_report():
    feedback.report_made()
    feedback.dismiss()
    assert feedback.should_ask() is False          # not on the very next frame
    feedback.report_made()
    assert feedback.should_ask() is True           # but it comes back after another report


def test_it_stops_asking_after_three_laters():
    for _ in range(feedback.MAX_ASKS):
        feedback.report_made()
        assert feedback.should_ask() is True
        feedback.dismiss()
    feedback.report_made()
    assert feedback.should_ask() is False


def test_the_rating_is_clamped_and_trimmed():
    feedback.report_made()
    data = feedback.save_rating(9, "  " + "x" * 900 + "  ")
    assert data["stars"] == 5
    assert len(data["note"]) == 500 and not data["note"].startswith(" ")
    assert feedback.save_rating(0)["stars"] == 1


def test_it_is_written_in_the_data_folder_and_readable_again():
    feedback.report_made()
    feedback.save_rating(5, "تمام")
    path = paths.data_dir() / "rating.json"
    assert path.exists()
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["stars"] == 5
    if os.name != "nt":
        assert (path.stat().st_mode & 0o777) == 0o600      # the user's own file, nobody else's


def test_a_broken_file_reads_as_empty_and_never_raises():
    path = paths.data_dir() / "rating.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    assert feedback.load() == {}
    assert feedback.should_ask() is False
    feedback.report_made()
    assert feedback.should_ask() is True
