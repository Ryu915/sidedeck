"""Shows WhatsApp notifications from this Mac, like a phone's lock screen does.

macOS keeps recent notifications in a small SQLite database. This reads only
the entries that belong to WhatsApp, and never writes to it. Messages show up
only if WhatsApp notifications are on and haven't been cleared on the Mac.
"""

import json
import plistlib
import sqlite3
from pathlib import Path

from config import DATA
from mac import MacError, run_applescript
from plugins.base import Plugin, to_int

DATABASE = Path.home() / "Library/Group Containers/group.com.apple.usernoted/db2/db"
APP_ID = "net.whatsapp.whatsapp"
LIMIT = 20  # how many the phone shows
SCAN = 300  # how many recent ones to look through
HIDDEN_FILE = DATA / "hidden.json"
APPLE_EPOCH = 978_307_200  # Apple counts seconds from 2001, everyone else from 1970

QUERY = """
SELECT record.rec_id, record.data, record.delivered_date
FROM record JOIN app ON app.app_id = record.app_id
WHERE lower(app.identifier) = ?
ORDER BY record.delivered_date DESC LIMIT ?
"""

BADGE_SCRIPT = """
if application "WhatsApp" is not running then return "closed"
tell application "System Events" to tell process "Dock"
    set badge to value of attribute "AXStatusLabel" of UI element "WhatsApp" of list 1
end tell
if badge is missing value then return "0"
return badge
"""


def parse_notification(row_id: int, data: bytes, delivered: float) -> dict | None:
    """Each notification is stored as a "property list", Apple's version of JSON."""
    try:
        request = plistlib.loads(data).get("req", {})
    except (plistlib.InvalidFileException, ValueError):
        return None
    title, subtitle, body = (
        value if isinstance(value := request.get(key), str) else ""
        for key in ("titl", "subt", "body")
    )
    if not (title or body):
        return None
    return {
        "id": row_id,
        "sender": title or "WhatsApp",
        "group": subtitle,
        "text": body,
        "time": int((delivered + APPLE_EPOCH) * 1000),  # milliseconds, as JavaScript expects
    }


class WhatsApp(Plugin):
    name = "whatsapp"
    interval = 3.0

    def __init__(self, database: Path = DATABASE, hidden_file: Path = HIDDEN_FILE) -> None:
        super().__init__()
        self.database = database
        self.hidden_file = hidden_file
        self.shown: list[int] = []
        # Only notification numbers are remembered, never what the messages say.
        self.hidden: list[int] = self.load_hidden()
        self.actions = {
            "clear": lambda _: self.hide(self.shown),
            "dismiss": lambda value: self.hide([to_int(value, 0, 2**63 - 1)]),
        }

    def load_hidden(self) -> list[int]:
        try:
            return [int(n) for n in json.loads(self.hidden_file.read_text())]
        except (OSError, ValueError, TypeError):
            return []  # no file yet, or it's damaged

    def hide(self, ids: list[int]) -> None:
        """Hide these on the phone, even after a restart. The Mac's copies stay."""
        new = [n for n in ids if n not in self.hidden]
        self.hidden = (self.hidden + new)[-SCAN:]
        self.hidden_file.parent.mkdir(parents=True, exist_ok=True)
        self.hidden_file.write_text(json.dumps(self.hidden))

    def state(self) -> dict:
        try:
            messages = self.messages()
        except sqlite3.OperationalError:
            # macOS refuses to open the file until you allow it.
            return {"messages": [], "unread": self.unread(), "needsAccess": True}
        return {"messages": messages, "unread": self.unread(), "needsAccess": False}

    def messages(self) -> list[dict]:
        # mode=ro opens the database read-only, so this can't change it.
        connection = sqlite3.connect(f"{self.database.as_uri()}?mode=ro", uri=True, timeout=1)
        try:
            rows = connection.execute(QUERY, (APP_ID, SCAN)).fetchall()
        finally:
            connection.close()
        hidden = set(self.hidden)
        found = [m for row in rows if row[0] not in hidden and (m := parse_notification(*row))]
        self.shown = [m["id"] for m in found]
        return found[:LIMIT]

    def unread(self) -> int | None:
        """The number on WhatsApp's Dock icon, or None if it can't be read."""
        try:
            badge = run_applescript(BADGE_SCRIPT)
        except MacError:
            return None  # usually means Accessibility permission is off
        return int(badge) if badge.isdigit() else None
