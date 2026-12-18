"""Tests notes against a pretend Notion, so nothing is sent anywhere."""

import json
import stat

import pytest
from fastapi.testclient import TestClient

from config import Settings
from main import PORT, create_app
from notion import NotionError, from_markdown, is_plain, page_id, to_markdown
from plugins import notes as module
from plugins.notes import Notes

HOME = "a" * 32
LINK = f"https://www.notion.so/me/Notes-{HOME}?pvs=4"


class FakeNotion:
    def __init__(self, key="key"):
        self.pages, self.fail, self.writes = {}, None, 0

    def check(self, page=None):
        if self.fail:
            raise self.fail
        if page and page not in self.pages:
            raise NotionError("gone", 404)

    def page_title(self, page):
        self.check()
        return "My notes"

    def subpages(self, parent):
        self.check()
        return [{"id": k, "title": t, "edited": "2026-12-01T10:00:00.000Z"} for k, (t, _) in self.pages.items()]

    def read(self, page):
        self.check(page)
        return self.pages[page][1], True

    def write(self, page, markdown):
        self.check(page)
        self.writes += 1
        self.pages[page][1] = markdown
        return markdown

    def rename(self, page, title):
        self.check(page)
        self.pages[page][0] = title

    def create(self, parent, title, markdown):
        self.check()
        key = f"page{len(self.pages)}"
        # The real one tidies Markdown too, which mustn't look like someone else's change.
        self.pages[key] = [title, markdown.replace("* ", "- ")]
        return key


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(module.time, "time", lambda: now[0])
    return now


@pytest.fixture
def setup(tmp_path, clock):
    notion = FakeNotion()
    plugin = Notes(tmp_path / "notion.json", tmp_path / "drafts.json", lambda key: notion)
    plugin.connect("key", LINK)
    plugin.sent = []
    plugin.push = plugin.sent.append
    return plugin, notion, clock


def write(plugin, text, edit="1"):
    plugin.actions["edit"]({"id": plugin.open_id, "text": text, "edit": edit})


def later(plugin, clock, seconds=2):
    clock[0] += seconds
    plugin.sync()


def opened(plugin):
    return plugin.state()["open"]


def test_new_note_reaches_notion_after_a_pause(setup):
    plugin, notion, clock = setup
    plugin.actions["new"](None)
    write(plugin, "Shopping\n* milk\n* eggs", "7")
    plugin.sync()
    assert not notion.pages and opened(plugin)["status"] == "saving"
    later(plugin, clock)
    assert notion.pages == {"page0": ["Shopping", "- milk\n- eggs"]}
    assert opened(plugin) | {"id": ""} == {"id": "", "text": "Shopping\n* milk\n* eggs", "edit": "7",
                                           "readOnly": False, "inNotion": True, "status": "saved"}
    write(plugin, "Food\n* milk")
    later(plugin, clock)
    assert notion.pages == {"page0": ["Food", "* milk"]}  # the same page, and no copy
    assert [n["title"] for n in plugin.state()["notes"]] == ["Food"]


def test_typing_without_a_pause_still_saves(setup):
    plugin, notion, clock = setup
    plugin.actions["new"](None)
    for i in range(12):
        write(plugin, "x" * (i + 1))
        later(plugin, clock, 1)
    assert notion.pages


def test_empty_new_note_is_forgotten(setup):
    plugin, notion, clock = setup
    plugin.actions["new"](None)
    plugin.actions["close"](None)
    later(plugin, clock)
    assert not notion.pages and not plugin.notes and plugin.state()["notes"] == []


def test_offline_draft_survives_a_restart(setup, tmp_path):
    plugin, notion, clock = setup
    notion.fail = NotionError("No internet")
    plugin.actions["new"](None)
    write(plugin, "Idea\nBig one")
    later(plugin, clock)
    assert opened(plugin)["status"] == "waiting" and plugin.state()["error"] == "No internet"
    notion.fail = None
    again = Notes(tmp_path / "notion.json", tmp_path / "drafts.json", lambda key: notion)
    later(again, clock, 60)
    assert notion.pages == {"page0": ["Idea", "Big one"]}
    assert json.loads((tmp_path / "drafts.json").read_text()) == []


def test_a_change_in_notion_is_never_overwritten(setup):
    plugin, notion, clock = setup
    notion.pages["p"] = ["Plan", "one"]
    later(plugin, clock, 60)
    plugin.refresh(notion)
    plugin.actions["open"]("p")
    write(plugin, "Plan\nmine")
    notion.pages["p"][1] = "theirs"
    later(plugin, clock)
    assert notion.pages["p"] == ["Plan", "theirs"]
    assert notion.pages["page1"] == ["Plan (Sidedeck copy)", "mine"]
    write(plugin, "Plan\nmine too")
    later(plugin, clock)
    assert notion.pages["page1"] == ["Plan (Sidedeck copy)", "mine too"] and len(notion.pages) == 2


def test_note_deleted_in_notion_is_put_back(setup):
    plugin, notion, clock = setup
    notion.pages["p"] = ["Plan", "one"]
    plugin.refresh(notion)
    plugin.actions["open"]("p")
    write(plugin, "Plan\nstill needed")
    del notion.pages["p"]
    later(plugin, clock)
    assert [body for _, body in notion.pages.values()] == ["still needed"]


def test_open_note_follows_changes_made_in_notion(setup):
    plugin, notion, clock = setup
    notion.pages["p"] = ["Plan", "one"]
    plugin.refresh(notion)
    plugin.actions["open"]("p")
    notion.pages["p"] = ["New plan", "two"]
    plugin.refresh(notion)
    assert opened(plugin)["text"] == "New plan\ntwo"
    write(plugin, "New plan\ntwo and a half")
    notion.pages["p"][1] = "three"
    plugin.refresh(notion)
    assert opened(plugin)["text"] == "New plan\ntwo and a half"  # never while you're typing


def test_complicated_notes_are_read_only(setup):
    plugin, notion, clock = setup
    notion.pages["p"] = ["Plan", "| a | b |\n| - | - |"]
    plugin.refresh(notion)
    plugin.actions["open"]("p")
    assert opened(plugin)["readOnly"]
    with pytest.raises(ValueError):
        write(plugin, "Plan\ngone")
    later(plugin, clock, 60)
    assert notion.writes == 0


@pytest.mark.parametrize("action, value", [
    ("open", "other-page"), ("open", None), ("open", {}), ("edit", None), ("edit", {"id": "x", "text": "y"}),
    ("edit", {"id": [], "text": "y"}), ("edit", {"id": "x", "text": "y" * 100_001}),
])
def test_phone_can_only_touch_listed_notes(setup, action, value):
    with pytest.raises(ValueError):
        setup[0].actions[action](value)


@pytest.mark.parametrize("text, markdown", [
    ("one\ntwo", "one\n\ntwo"),
    ("one\n\n\ntwo", "one\n\n<p />\n\n<p />\n\ntwo"),
    ("# Title\n- a\n  - b\n- [ ] c\nafter", "# Title\n\n- a\n  - b\n- [ ] c\n\nafter"),
    ("> a\n> b", "> a\\\n> b"),
    ("a < b and <b> for $5", r"a \< b and \<b> for \$5"),
    ("```js\nif (a < b) {\n\n  $x\n}\n```\nend", "```js\nif (a < b) {\n\n  $x\n}\n```\n\nend"),
    ("use `<b>` or https://a.com/?x=$1", "use `<b>` or https://a.com/?x=$1"),
    ("", ""),
])
def test_text_survives_the_trip_to_notion_and_back(text, markdown):
    assert to_markdown(text) == markdown
    assert from_markdown(markdown) == text
    assert is_plain(markdown)


@pytest.mark.parametrize("markdown", [
    '<page url="x">Sub</page>', "![a](b)", "- a\n\n  nested", "| a |", "so $x^2$", "a <mention url='x' />",
    "<callout>\nhi\n</callout>",
])
def test_anything_unusual_is_not_plain(markdown):
    assert not is_plain(markdown)


@pytest.mark.parametrize("markdown, text", [
    ("one<br />two", "one\ntwo"), ("one<br>two<br/>three", "one\ntwo\nthree"), ("> a<br />b", "> a\n> b"),
    ("keep `<br />` as code", "keep `<br />` as code"), (r"typed \<br />", "typed <br />"),
])
def test_line_breaks_inside_a_paragraph_are_plain(markdown, text):
    assert is_plain(markdown)
    assert from_markdown(markdown) == text


def test_a_line_break_in_a_list_item_is_not_plain():
    assert not is_plain("- a<br />b")


def test_bare_links_are_plain():
    assert is_plain("see <https://a.com/b>")
    assert from_markdown("see <https://a.com/b>") == "see https://a.com/b"


def test_page_links():
    assert page_id(LINK) == HOME
    assert page_id("https://app.notion.com/p/12345678-1234-1234-1234-1234567890ab") == "123456781234123412341234567890ab"
    with pytest.raises(ValueError):
        page_id("https://example.com")


def test_key_stays_on_the_mac(tmp_path):
    plugin = Notes(tmp_path / "notion.json", tmp_path / "drafts.json", FakeNotion)
    app = create_app([plugin], "t", Settings(tmp_path / "config.json"))
    body = {"key": "ntn_secret", "page": LINK}
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}", client=("192.168.1.9", 5000)) as phone:
        assert phone.put("/api/notion", json=body).status_code == 403
        assert phone.get("/api/notion").status_code == 403
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}", client=("127.0.0.1", 5000)) as mac:
        assert mac.put("/api/notion", json={"key": "", "page": LINK}).status_code == 422
        assert mac.put("/api/notion", json=body).json() == {"connected": True, "page": "My notes"}
        assert "ntn_secret" not in mac.get("/api/notion").text + json.dumps(plugin.state())
        assert stat.S_IMODE((tmp_path / "notion.json").stat().st_mode) == 0o600
        assert mac.delete("/api/notion").json()["connected"] is False
        assert not (tmp_path / "notion.json").exists()
