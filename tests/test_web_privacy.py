"""The privacy page must describe the copy the reader is actually using: the online trial sends the file
to a server, the Windows app does not. One page cannot claim both."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

from waznoun import i18n

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _privacy_text(monkeypatch, lang: str) -> str:
    monkeypatch.setenv("WAZNOUN_LANG", lang)
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    at.session_state["nav_radio"] = "privacy"
    at.run()
    assert not at.exception, at.exception
    return "\n".join([m.value for m in at.markdown] + [c.value for c in at.caption])


def test_the_online_page_says_the_file_is_uploaded(monkeypatch):
    monkeypatch.setenv("WAZNOUN_MODE", "web")
    text = _privacy_text(monkeypatch, "en")
    assert i18n.tr("en", "prv_off_web") in text
    assert i18n.tr("en", "prv_off") not in text, "the trial must not also claim nothing is uploaded"


def test_the_online_page_does_not_claim_a_local_log(monkeypatch):
    monkeypatch.setenv("WAZNOUN_MODE", "web")
    text = _privacy_text(monkeypatch, "ar")
    assert i18n.tr("ar", "prv_store_web") in text
    assert i18n.tr("ar", "prv_store") not in text


def test_the_desktop_page_still_says_everything_stays_local(monkeypatch):
    monkeypatch.delenv("WAZNOUN_MODE", raising=False)
    text = _privacy_text(monkeypatch, "en")
    assert i18n.tr("en", "prv_off") in text
    assert i18n.tr("en", "prv_off_web") not in text
