"""The anonymous open counter: one request per run, nothing about the user in it, and it can never
break the app."""
import urllib.error

import pytest

from waznoun import opens


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv("WAZNOUN_OPEN_COUNTER", raising=False)
    monkeypatch.delenv("WAZNOUN_OPEN_COUNTER_URL", raising=False)
    opens.reset_for_tests()
    yield
    opens.reset_for_tests()


def test_it_sends_exactly_one_request_per_run(monkeypatch):
    sent = []
    monkeypatch.setattr(opens, "_send", lambda url, version, timeout=4.0: sent.append((url, version)))
    assert opens.record_open("1.2.3", block=True) is True
    assert opens.record_open("1.2.3", block=True) is False   # a rerun is not a second open
    assert sent == [(opens.DEFAULT_URL, "1.2.3")]


def test_nothing_about_the_user_goes_with_it(monkeypatch):
    """The request carries the version and nothing else: no file name, no path, no id."""
    seen = {}
    monkeypatch.setattr(opens, "_send", lambda url, version, timeout=4.0: seen.update(url=url, version=version))
    opens.record_open("0.66.9", block=True)
    assert seen["version"] == "0.66.9"
    assert "?" not in seen["url"] and "#" not in seen["url"]      # no query string, no fragment
    assert " " not in seen["url"]


def test_off_means_off(monkeypatch):
    monkeypatch.setenv("WAZNOUN_OPEN_COUNTER", "off")
    called = []
    monkeypatch.setattr(opens, "_send", lambda *a, **k: called.append(1))
    assert opens.record_open("0.66.9", block=True) is False
    assert called == []
    assert opens.enabled() is False


def test_an_empty_url_turns_it_off_too(monkeypatch):
    monkeypatch.setenv("WAZNOUN_OPEN_COUNTER_URL", "")
    assert opens.enabled() is False
    assert opens.record_open("0.66.9", block=True) is False


def test_a_broken_service_never_raises(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.URLError("no network")
    monkeypatch.setattr(opens, "_send", boom)
    assert opens.record_open("0.66.9", block=True) is True   # it tried
    # and the app is unaffected: the next call still returns quietly
    assert opens.record_open("0.66.9", block=True) is False


def test_the_send_itself_swallows_network_errors(monkeypatch):
    """Even the real send path, not just the wrapper, has to stay quiet when the network is gone."""
    import urllib.request

    def boom(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    assert opens._send("https://example.invalid/hit", "0.66.9", timeout=0.01) is False


def test_it_runs_in_the_background_by_default(monkeypatch):
    started = []
    monkeypatch.setattr(opens.threading, "Thread", lambda *a, **k: type("T", (), {"start": lambda self: started.append(1)})())
    assert opens.record_open("0.66.9") is True
    assert started == [1]
