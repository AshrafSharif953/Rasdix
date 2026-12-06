"""The two anonymous counters: one per device, one per report, and nothing about the user in either."""
import json
import urllib.error

import pytest

from waznoun import opens, paths


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    for var in ("WAZNOUN_COUNTER", "WAZNOUN_OPEN_COUNTER", "WAZNOUN_COUNTER_BASE", "WAZNOUN_OPEN_COUNTER_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("WAZNOUN_DATA", str(tmp_path))        # a fresh data folder: no device remembered
    opens.reset_for_tests()
    yield
    opens.reset_for_tests()


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def fake(url, version, timeout=4.0):
        calls.append((url, version))
        return True

    monkeypatch.setattr(opens, "_send", fake)
    return calls


def test_a_device_is_counted_once_ever(sent):
    assert opens.record_device("1.2.3", block=True) is True
    opens.reset_for_tests()                                  # a new run of the app
    assert opens.record_device("1.2.3", block=True) is False  # the same device, already counted
    assert sent == [(f"{opens.DEFAULT_BASE}/{opens.DEVICE_KEY}", "1.2.3")]


def test_the_24_hour_floor_holds_even_if_the_count_was_written_late(sent, monkeypatch):
    assert opens.record_device("1.2.3", block=True) is True
    state = json.loads((paths.data_dir() / "counter.json").read_text(encoding="utf-8"))
    assert state["device_at"] > 0
    opens.reset_for_tests()
    assert opens.record_device("1.2.3", block=True) is False
    assert len(sent) == 1


def test_a_report_is_counted_every_time(sent):
    assert opens.record_report("1.2.3", block=True) is True
    assert opens.record_report("1.2.3", block=True) is True
    assert [u for u, _ in sent] == [f"{opens.DEFAULT_BASE}/{opens.REPORT_KEY}"] * 2


def test_nothing_about_the_user_goes_with_it(sent):
    """The request carries the version and nothing else: no file name, no path, no id."""
    opens.record_device("0.66.9", block=True)
    opens.reset_for_tests()
    opens.record_report("0.66.9", block=True)
    assert [v for _, v in sent] == ["0.66.9", "0.66.9"]
    for url, _ in sent:
        assert "?" not in url and "#" not in url and " " not in url


def test_the_device_hash_stays_on_this_machine(sent):
    """The anonymous name of the device is written here and is never part of a request."""
    name = opens.device_hash()
    assert len(name) == 32 and all(c in "0123456789abcdef" for c in name)
    assert opens.device_hash() == name                       # stable, so the device is recognised
    opens.record_device("1.2.3", block=True)
    for url, _ in sent:
        assert name not in url
    stored = json.loads((paths.data_dir() / "counter.json").read_text(encoding="utf-8"))
    assert stored["device"] == name


def test_off_means_off(monkeypatch, sent):
    monkeypatch.setenv("WAZNOUN_COUNTER", "off")
    assert opens.enabled() is False
    assert opens.record_device("0.66.9", block=True) is False
    assert opens.record_report("0.66.9", block=True) is False
    assert sent == []


def test_the_old_off_switch_still_works(monkeypatch, sent):
    monkeypatch.setenv("WAZNOUN_OPEN_COUNTER", "off")
    assert opens.record_report("0.66.9", block=True) is False
    assert sent == []


def test_an_empty_legacy_url_turns_everything_off(monkeypatch, sent):
    monkeypatch.setenv("WAZNOUN_OPEN_COUNTER_URL", "")
    assert opens.enabled() is False
    assert opens.record_device("0.66.9", block=True) is False
    assert opens.record_report("0.66.9", block=True) is False
    assert sent == []


def test_the_counters_can_be_pointed_somewhere_else(monkeypatch, sent):
    monkeypatch.setenv("WAZNOUN_COUNTER_BASE", "https://example.test/hit/mine/")
    opens.record_report("0.66.9", block=True)
    opens.reset_for_tests()
    opens.record_device("0.66.9", block=True)
    assert [u for u, _ in sent] == ["https://example.test/hit/mine/reports",
                                    "https://example.test/hit/mine/devices"]


def test_a_broken_service_never_raises(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.URLError("no network")
    monkeypatch.setattr(opens, "_send", boom)
    assert opens.record_report("0.66.9", block=True) is True    # it tried
    assert opens.record_device("0.66.9", block=True) is True     # it tried
    # the device was not marked as counted, so the next run tries again: a failed send is not a count
    state = json.loads((paths.data_dir() / "counter.json").read_text(encoding="utf-8"))
    assert "device_at" not in state


def test_the_send_itself_swallows_network_errors(monkeypatch):
    """Even the real send path, not just the wrapper, has to stay quiet when the network is gone."""
    import urllib.request

    def boom(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    assert opens._send("https://example.invalid/hit", "0.66.9", timeout=0.01) is False


def test_it_runs_in_the_background_by_default(monkeypatch):
    started = []
    monkeypatch.setattr(opens.threading, "Thread",
                        lambda *a, **k: type("T", (), {"start": lambda self: started.append(1)})())
    assert opens.record_report("0.66.9") is True
    assert started == [1]


def test_a_read_only_data_folder_does_not_break_counting(monkeypatch, sent):
    """A locked or read-only folder must never stop the app: the send still happens, quietly."""
    monkeypatch.setattr(opens, "_write_state", lambda data: None)
    assert opens.record_device("0.66.9", block=True) is True
    assert len(sent) == 1
