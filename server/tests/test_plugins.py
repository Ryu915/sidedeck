"""Tests each plug-in without touching the real apps."""

import plistlib
import sqlite3

import pytest

from config import Settings
from plugins import launcher, media, spotify, stats, system, whatsapp, windows


def test_spotify_state_is_parsed():
    output = "\x1f".join([
        "playing", "A, Song", "Someone", "Album", "https://example.com/a.jpg",
        "180000", "42000", "true", "false", "spotify:track:abc",
    ])
    state = spotify.parse_state(output)
    assert state["title"] == "A, Song"
    assert state["position"] == 42000
    assert state["shuffle"] is True and state["repeat"] is False
    assert state["isAd"] is False


def test_spotify_closed():
    assert spotify.parse_state("closed") == {"status": "closed"}


@pytest.mark.parametrize("sent, used", [(50, "50"), (900, "100"), (-5, "0")])
def test_volume_stays_in_range(monkeypatch, sent, used):
    calls = []
    monkeypatch.setattr(system, "run_applescript", lambda *args: calls.append(args))
    system.System().actions["volume"](sent)
    assert calls[0][1] == used


@pytest.mark.parametrize("value", ["50", None, True, '1" & quit'])
def test_volume_rejects_non_numbers(value):
    with pytest.raises(ValueError):
        system.System().actions["volume"](value)


def test_launcher_opens_only_listed_apps(monkeypatch, tmp_path):
    opened = []
    monkeypatch.setattr(launcher, "open_app", opened.append)
    settings = Settings(tmp_path / "config.json")
    settings.save({"apps": ["Notion"]})
    plugin = launcher.Launcher(settings)
    plugin.actions["open"]("Notion")
    with pytest.raises(ValueError):
        plugin.actions["open"]("Terminal")
    assert opened == ["Notion"]
    assert plugin.icon("../../secret") is None


@pytest.fixture
def notifications(tmp_path, monkeypatch):
    """A made-up copy of the macOS notification database."""
    monkeypatch.setattr(whatsapp, "run_applescript", lambda _: "3")
    path = tmp_path / "db"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE app (app_id INTEGER, identifier TEXT)")
    db.execute("CREATE TABLE record (rec_id INTEGER, app_id INTEGER, data BLOB, delivered_date REAL)")
    db.execute("INSERT INTO app VALUES (1, 'net.whatsapp.WhatsApp'), (2, 'com.example.bank')")

    def add(row_id, app_id, title, body, when):
        data = plistlib.dumps({"req": {"titl": title, "body": body}}, fmt=plistlib.FMT_BINARY)
        db.execute("INSERT INTO record VALUES (?, ?, ?, ?)", (row_id, app_id, data, when))
        db.commit()

    yield path, add
    db.close()


def test_only_whatsapp_notifications_are_read_newest_first(notifications):
    path, add = notifications
    add(1, 1, "Sam", "Hello", 100.0)
    add(2, 2, "Bank", "Private", 200.0)
    add(3, 1, "Alex", "Hi", 300.0)
    state = whatsapp.WhatsApp(path, path.with_name("hidden.json")).state()
    assert [m["sender"] for m in state["messages"]] == ["Alex", "Sam"]
    assert state["unread"] == 3


def test_clear_hides_old_messages_but_not_new_ones(notifications):
    path, add = notifications
    plugin = whatsapp.WhatsApp(path, path.with_name("hidden.json"))
    add(1, 1, "Sam", "Old", 100.0)
    plugin.state()
    plugin.actions["clear"](None)
    assert plugin.state()["messages"] == []
    add(2, 1, "Sam", "New", 200.0)
    assert [m["text"] for m in plugin.state()["messages"]] == ["New"]


def test_one_message_can_be_dismissed_and_stays_hidden_after_a_restart(notifications):
    path, add = notifications
    hidden = path.with_name("hidden.json")
    add(1, 1, "Sam", "Keep", 100.0)
    add(2, 1, "Alex", "Remove", 200.0)
    whatsapp.WhatsApp(path, hidden).actions["dismiss"](2)
    restarted = whatsapp.WhatsApp(path, hidden)
    assert [m["text"] for m in restarted.state()["messages"]] == ["Keep"]
    assert "Remove" not in hidden.read_text()


def test_long_messages_arrive_whole(notifications):
    path, add = notifications
    text = "First line\n" + "word " * 2000
    add(1, 1, "Sam", text, 100.0)
    plugin = whatsapp.WhatsApp(path, path.with_name("hidden.json"))
    assert plugin.state()["messages"][0]["text"] == text


def test_missing_permission_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(whatsapp, "run_applescript", lambda _: "0")
    assert whatsapp.WhatsApp(tmp_path / "missing", tmp_path / "hidden.json").state()["needsAccess"] is True


def test_broken_notification_is_skipped():
    assert whatsapp.parse_notification(1, b"junk", 0.0) is None


def test_mac_volume_is_parsed():
    assert system.parse_volume("55,false") == {"volume": 55, "muted": False}
    assert system.parse_volume("missing value,true") == {"volume": None, "muted": True}



def test_network_speed():
    assert stats.Stats.speed(3000, 1000, 2) == 1000
    assert stats.Stats.speed(0, 5000, 2) == 0  # the counter restarted


def test_stats_are_percentages():
    state = stats.Stats().state()
    assert all(0 <= state[key] <= 100 for key in ("cpu", "memory", "disk"))
    assert state["temperature"] is None or 0 < state["temperature"] < 130


def test_each_media_button_presses_its_own_key(monkeypatch):
    pressed = []
    monkeypatch.setattr(media, "press_media_key", pressed.append)
    actions = media.Media().actions
    for name in ("playpause", "next", "previous"):
        actions[name](None)
    assert pressed == [16, 17, 18]


def test_record_button_starts_then_stops(monkeypatch):
    class FakeRecorder:
        active = False

        def start(self):
            self.active = True

        def stop(self):
            self.active = False

    monkeypatch.setattr(system, "run_applescript", lambda _: "50,false")
    plugin = system.System()
    plugin.recorder = FakeRecorder()
    plugin.actions["record"](None)
    assert plugin.state()["recording"] is True
    assert "Saved" in plugin.actions["record"](None)
    assert plugin.state()["recording"] is False


def menu(*names):
    return "".join(name + "\x1f" for name in names)


@pytest.fixture
def switcher(monkeypatch):
    menus = {
        "Window": menu("Minimise", "", "Bring All to Front", "", "Inbox", "Docs"),
        "Profiles": menu("Home", "Work", "", "Add Profile..."),
    }
    clicks = []

    def fake(script, *args):
        if script is windows.READ_MENU:
            return menus[args[1]]
        clicks.append(args)
        return "ok"

    monkeypatch.setattr(windows, "run_applescript", fake)
    plugin = windows.Windows()
    plugin.actions["list"]("Google Chrome")
    return plugin, clicks


def test_windows_and_profiles_are_listed(switcher):
    state = switcher[0].state()
    assert [w["title"] for w in state["windows"]] == ["Inbox", "Docs"]
    assert [p["title"] for p in state["profiles"]] == ["Home", "Work"]


def test_switching_clicks_the_right_item(switcher):
    plugin, clicks = switcher
    plugin.actions["show"]({"kind": "windows", "item": plugin.state()["windows"][1]})
    assert clicks == [("Google Chrome", "Window", "6", "Docs")]


@pytest.mark.parametrize("value", [
    {"kind": "windows", "item": {"position": 1, "title": "Minimise"}}, {"kind": "app"}, {}, None,
])
def test_other_menu_items_cannot_be_clicked(switcher, value):
    plugin, clicks = switcher
    with pytest.raises(ValueError):
        plugin.actions["show"](value)
    assert clicks == []
