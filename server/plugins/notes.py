"""Notes kept in Notion, and typed on the phone's screen.

What you type is saved on this Mac straight away, then sent to Notion when you
pause. If Notion can't be reached, the draft waits here and is sent later.
"""

import json
import subprocess
import threading
import time
import traceback
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from config import DATA
from notion import (CREDENTIALS, Notion, NotionError, from_markdown, is_plain, load_credentials, page_id,
                    save_private, to_markdown)
from plugins.base import Plugin

PAUSE = 1.5  # seconds without typing before saving to Notion
LONGEST = 10.0  # while typing without a pause, save at least this often
POLL = 15.0  # seconds between checks for changes made in Notion
MAX_LENGTH = 100_000
COPY = " (Sidedeck copy)"


@dataclass
class Note:
    id: str  # our own name for it, which never changes
    text: str = ""  # the first line is the title
    page: str | None = None  # Notion's id, once it's there
    base: str | None = None  # the Markdown Notion had when we last agreed
    title: str = ""  # the title Notion has
    suffix: str = ""  # added to the title of a copy
    edited: float = 0.0  # when you last typed
    dirty_since: float = 0.0  # 0 when Notion has everything
    read_only: bool = False
    edit: str = ""  # the phone's label for its latest change, sent back as a receipt
    retry_at: float = 0.0

    @property
    def heading(self) -> str:
        return self.text.split("\n", 1)[0].strip() + self.suffix

    @property
    def body(self) -> str:
        return self.text.partition("\n")[2]

    def due(self, now: float) -> bool:
        paused = now - self.edited > PAUSE or now - self.dirty_since > LONGEST
        return bool(self.dirty_since) and paused and now >= self.retry_at


class Notes(Plugin):
    name = "notes"
    interval = 5.0

    def __init__(self, credentials: Path = CREDENTIALS, drafts: Path = DATA / "drafts.json",
                 connect=Notion) -> None:
        super().__init__()
        self.actions = {
            "open": self.open,
            "close": lambda _: self.close(),
            "new": lambda _: self.new(),
            "edit": self.edit,
            "reveal": lambda _: self.reveal(),
        }
        self.credentials_file, self.drafts_file, self.make_client = credentials, drafts, connect
        self.lock = threading.RLock()  # never held while waiting for Notion
        self.notes: dict[str, Note] = {}  # the open note, and any not yet in Notion
        self.listed: list[dict] | None = None  # what Notion says is there
        self.open_id: str | None = None
        self.problem: str | None = None
        self.phone_seen = self.next_poll = 0.0
        self.stopping = threading.Event()
        self.push = lambda message: None
        self.client, self.parent, self.parent_title = None, "", ""
        if saved := load_credentials(credentials):
            self.use(saved)
        if drafts.exists():
            self.notes = {d["id"]: Note(**d) for d in json.loads(drafts.read_text())}

    # --- Connecting, from the settings page only ---

    def use(self, saved: dict) -> None:
        self.client = self.make_client(saved["key"])
        self.parent, self.parent_title = saved["page"], saved["title"]

    def status(self) -> dict:
        """For the settings page. The key itself is never sent anywhere but Notion."""
        return {"connected": bool(self.client), "page": self.parent_title}

    def connect(self, key: object, link: object) -> None:
        if not isinstance(key, str) or not key.strip() or not key.strip().isascii():
            raise ValueError("Paste the connection's key")
        if not isinstance(link, str):
            raise ValueError("Paste the page's link")
        page, client = page_id(link), self.make_client(key.strip())
        saved = {"key": key.strip(), "page": page, "title": client.page_title(page) or "Untitled"}
        listed = client.subpages(page)  # also proves it may read what's inside
        save_private(self.credentials_file, saved)
        with self.lock:
            self.use(saved)
            self.listed, self.problem = listed, None
            for note in self.notes.values():
                note.retry_at = 0.0

    def disconnect(self) -> None:
        self.credentials_file.unlink(missing_ok=True)
        with self.lock:
            self.client = self.listed = self.open_id = self.problem = None

    # --- What the phone can do ---

    def note(self, key: object) -> Note:
        if not isinstance(key, str) or key not in self.notes:
            raise ValueError("That note isn't open any more")
        return self.notes[key]

    def open(self, key) -> None:
        with self.lock:
            if isinstance(key, str) and key in self.notes:
                self.open_id = key
                return
            # Only pages on the list can be opened, whatever the phone sends.
            found = next((n for n in self.listed or [] if n["id"] == key), None)
            client = self.client
        if not found or not client:
            raise ValueError("That note isn't on the list")
        markdown, whole = client.read(found["id"])
        with self.lock:
            note = self.notes.setdefault(found["id"], Note(id=found["id"], page=found["id"]))
            if not note.dirty_since:
                self.take(note, found["title"], markdown, whole)
            self.open_id = note.id
            self.tidy()

    def new(self) -> None:
        with self.lock:
            if not self.client:
                raise ValueError("Connect Notion in Sidedeck on your Mac first")
            note = Note(id=uuid.uuid4().hex, edited=time.time())
            self.notes[note.id] = note
            self.open_id = note.id
            self.tidy()

    def close(self) -> None:
        with self.lock:
            self.open_id = None
            for note in self.notes.values():
                note.edited = min(note.edited, time.time() - PAUSE)  # finished, so save now
            self.tidy()

    def edit(self, value) -> None:
        if not isinstance(value, dict) or not isinstance(value.get("text"), str):
            raise ValueError("Expected some text")
        if len(value["text"]) > MAX_LENGTH:
            raise ValueError("This note is too long for Sidedeck. Carry on in Notion.")
        with self.lock:
            note = self.note(value.get("id"))
            if note.read_only:
                raise ValueError("This note can only be edited in Notion")
            note.edit = str(value.get("edit", ""))[:40]
            if value["text"] == note.text:
                return
            note.text, note.edited = value["text"], time.time()
            note.dirty_since = note.dirty_since or note.edited
            self.save_drafts()

    def reveal(self) -> None:
        """Show the open note in Notion on the Mac."""
        with self.lock:
            note = self.note(self.open_id)
        if not note.page:
            raise ValueError("This note isn't in Notion yet")
        link = f"www.notion.so/{note.page.replace('-', '')}"
        if subprocess.run(["open", f"notion://{link}"], capture_output=True).returncode:
            subprocess.run(["open", f"https://{link}"], capture_output=True)  # no Notion app

    def state(self) -> dict:
        with self.lock:
            self.phone_seen = time.time()  # the server only asks while a phone is connected
            if not self.client:
                return {"connected": False}
            here = {n.page or n.id: n for n in self.notes.values() if n.text.strip() or n.page}
            rows = [{"id": n["id"], "title": n["title"],
                     "edited": datetime.fromisoformat(n["edited"]).timestamp()} for n in self.listed or []]
            rows = [r for r in rows if r["id"] not in here] + [
                {"id": n.id, "title": n.heading, "edited": n.edited, "waiting": bool(n.dirty_since)}
                for n in here.values()
            ]
            rows.sort(key=lambda row: -row["edited"])
            return {
                "connected": True,
                "loading": self.listed is None and not self.problem,
                "error": self.problem,
                "notes": [{**row, "edited": round(row["edited"] * 1000)} for row in rows],
                "open": self.show(self.notes[self.open_id]) if self.open_id in self.notes else None,
            }

    def show(self, note: Note) -> dict:
        saving = "waiting" if note.retry_at > time.time() else "saving"
        return {"id": note.id, "text": note.text, "edit": note.edit, "readOnly": note.read_only,
                "inNotion": bool(note.page), "status": saving if note.dirty_since else "saved"}

    # --- Keeping up with Notion, on its own thread ---

    def start(self, push) -> None:
        self.push = push
        threading.Thread(target=self.run, daemon=True).start()

    def stop(self) -> None:
        self.stopping.set()  # anything unsent is in the drafts file, and goes next time

    def run(self) -> None:
        while not self.stopping.wait(0.5):
            try:
                changed = self.sync()
            except Exception:  # a surprise must not stop every later save
                traceback.print_exc()
                self.problem, changed = "Notes had a problem. Your drafts are safe on your Mac.", True
                self.stopping.wait(POLL)
            if changed:
                self.push({"type": "state", "app": self.name, "state": self.snapshot()})

    def snapshot(self) -> dict:
        seen = self.phone_seen
        state = self.state()
        self.phone_seen = seen  # this was us asking, not a phone
        return state

    def sync(self) -> bool:
        """Send what's due and check for changes. Returns whether anything happened."""
        now = time.time()
        with self.lock:
            client = self.client
            due = [n for n in self.notes.values() if n.due(now)]
            polling = now - self.phone_seen < 3 * self.interval and now >= self.next_poll
        if not client or not (due or polling):
            return False
        for note in due:
            try:
                self.save(client, note)
                self.problem = None
            except NotionError as error:
                note.retry_at = time.time() + error.retry_after
                self.problem = str(error)
        if polling:
            self.next_poll = now + POLL
            try:
                self.refresh(client)
                if not any(n.retry_at > now for n in self.notes.values()):
                    self.problem = None
            except NotionError as error:
                self.next_poll = now + max(POLL, error.retry_after)
                self.problem = str(error)
        return True

    def save(self, client: Notion, note: Note) -> None:
        with self.lock:
            text, title, markdown = note.text, note.heading, to_markdown(note.body)
            page, base = note.page, note.base
        if not page and not text.strip():
            return self.saved(note, text)  # an empty new note isn't worth keeping
        if page and not self.update(client, note, page, markdown, base):
            # It changed in Notion too, or was deleted there. Keep both, rather than pick one.
            note.suffix, page = COPY, None
            title = note.heading
            self.push({"type": "notice", "message":
                       "This note also changed in Notion, so yours was saved as a copy."})
        if not page:
            page = client.create(self.parent, title, markdown)
            with self.lock:
                # Remember it at once. If the next request fails, a retry won't make a second page.
                note.page, note.base, note.title = page, None, title
                self.save_drafts()
            note.base = client.read(page)[0]
        if title != note.title:
            client.rename(page, title)
            note.title = title
        self.saved(note, text)

    @staticmethod
    def update(client: Notion, note: Note, page: str, markdown: str, base: str | None) -> bool:
        """Replace what's in Notion, unless that would overwrite someone else's change."""
        try:
            theirs, _ = client.read(page)
            # Compare as text, because Notion may write the same thing slightly differently.
            same, ours = from_markdown(theirs), from_markdown(markdown)
            # Equal to ours means an earlier save worked but its reply got lost.
            if base is not None and same not in (from_markdown(base), ours):
                return False
            note.base = theirs if same == ours else client.write(page, markdown)
            return True
        except NotionError as error:
            if error.status in (400, 404):  # it's in Notion's bin, or gone
                return False
            raise

    def saved(self, note: Note, text: str) -> None:
        with self.lock:
            # You may have typed more while it was being sent.
            note.dirty_since = 0.0 if note.text == text else note.edited
            if note.page:  # keep the list right until the next check
                row = {"id": note.page, "title": note.title,
                       "edited": datetime.fromtimestamp(note.edited, UTC).isoformat()}
                self.listed = [row] + [n for n in self.listed or [] if n["id"] != note.page]
            self.tidy()
            self.save_drafts()

    def refresh(self, client: Notion) -> None:
        listed = client.subpages(self.parent)
        with self.lock:
            self.listed = listed
            note = self.notes.get(self.open_id)
            titles = {n["id"]: n["title"] for n in listed}
            if not note or note.dirty_since or note.page not in titles:
                return
            before = note.text
        markdown, whole = client.read(note.page)
        with self.lock:
            changed = markdown != note.base or titles[note.page] != note.title
            if changed and not note.dirty_since and note.text == before:
                self.take(note, titles[note.page], markdown, whole)

    def take(self, note: Note, title: str, markdown: str, whole: bool) -> None:
        """Show what Notion has."""
        body = from_markdown(markdown)
        # Keep blank lines at the end that you just typed, which Notion doesn't store.
        if note.base is None or title != note.title or body.rstrip() != from_markdown(note.base).rstrip():
            note.text = f"{title}\n{body}" if body else title
        note.title, note.base, note.suffix = title, markdown, ""
        note.read_only = not whole or not is_plain(markdown)
        note.edited = note.edited or time.time()

    def tidy(self) -> None:
        """Forget notes that are closed and safely in Notion."""
        self.notes = {k: n for k, n in self.notes.items() if k == self.open_id or n.dirty_since}

    def save_drafts(self) -> None:
        save_private(self.drafts_file, [asdict(n) for n in self.notes.values() if n.dirty_since])
