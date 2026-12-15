"""Opens WhatsApp chats and shows the unread count.

WhatsApp for Mac has no scripting commands, so this uses two things it does
offer: whatsapp:// links, and the red badge on its Dock icon. It never reads
or sends messages.
"""

from mac import MacError, open_url, run_applescript
from plugins.base import Plugin

BADGE_SCRIPT = """
if application "WhatsApp" is not running then return "closed"
tell application "System Events" to tell process "Dock"
    set badge to value of attribute "AXStatusLabel" of UI element "WhatsApp" of list 1
end tell
if badge is missing value then return "0"
return badge
"""


class WhatsApp(Plugin):
    name = "whatsapp"
    interval = 5.0

    def __init__(self, chats: list[dict]) -> None:
        super().__init__()
        # "+1 555-123" becomes "1555123", the format the link needs.
        self.chats = {
            c["name"]: "".join(d for d in c["phone"] if d in "0123456789") for c in chats
        }
        self.actions = {"open_chat": self.open_chat}

    def open_chat(self, value) -> None:
        if value not in self.chats:
            raise ValueError("That chat isn't on your list")
        open_url(f"whatsapp://send?phone={self.chats[value]}")

    def state(self) -> dict:
        # Only names go to the phone. Numbers stay on the Mac.
        return {"chats": list(self.chats), "unread": self.unread()}

    def unread(self) -> int | None:
        """The badge number, or None if it can't be read."""
        try:
            badge = run_applescript(BADGE_SCRIPT)
        except MacError:
            return None  # usually means Accessibility permission is off
        return int(badge) if badge.isdigit() else None
