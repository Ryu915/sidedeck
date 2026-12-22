"""Shows the Mac's desktops on the phone, with a picture of each, and moves between them.

Pictures are fetched separately from /desktops/<id>.jpg, so the state sent every
2 seconds stays small. Each picture's number changes only when the picture does,
so the phone downloads it again only then.
"""

import threading
import time
import zlib

from config import Settings
from mac import MacError
from plugins.base import Plugin, to_int

PICTURE_GAP = 10.0  # seconds between new pictures of every desktop; the current one is redrawn each time
BROKEN = "Couldn't read your desktops. A macOS update may have changed how they work."


class Desktops(Plugin):
    name = "desktops"
    interval = 2.0

    def __init__(self, settings: Settings, source=None) -> None:
        super().__init__()
        self.settings = settings
        self.source = source  # reads macOS; made on first use, because it only exists on a Mac
        self.pictures: dict[int, bytes] = {}
        self.pictured_at = float("-inf")
        self.lock = threading.Lock()  # pictures are read by web requests while being drawn
        self.actions = {"go": self.go}

    def mac(self):
        if self.source is None:
            from desktops import Desktops as Source

            self.source = Source()
        return self.source

    def shown(self) -> bool:
        """Whether any screen has this panel, so the Mac does no work for nothing."""
        return any(screen["panels"].get("desktops") for screen in self.settings.values["screens"])

    def read(self) -> list[dict]:
        try:
            return self.mac().read()
        except MacError:
            raise
        except Exception as error:  # the undocumented functions changed or went away
            raise MacError(BROKEN) from error

    def state(self) -> dict:
        if not self.shown():
            return {"off": True}
        desktops = self.read()
        can_capture = self.can_capture()
        if can_capture:
            self.draw(desktops)
        names = self.settings.values["desktopNames"]
        with self.lock:
            for desktop in desktops:
                picture = self.pictures.get(desktop["id"])
                desktop["name"] = names.get(desktop["key"], "")
                desktop["picture"] = zlib.crc32(picture) if picture else None
        return {"desktops": desktops, "needsScreenRecording": not can_capture}

    def can_capture(self) -> bool:
        try:
            import Quartz
        except ImportError:
            return False
        return bool(Quartz.CGPreflightScreenCaptureAccess())

    def draw(self, desktops: list[dict]) -> None:
        """Redraw every desktop now and then, and the one you're on each time."""
        everything = time.monotonic() - self.pictured_at >= PICTURE_GAP
        if everything:
            self.pictured_at = time.monotonic()
        fresh = {}
        for desktop in desktops:
            if everything or desktop["current"]:
                fresh[desktop["id"]] = self.mac().picture(desktop["id"])
        with self.lock:
            if everything:
                self.pictures = {}
            for space_id, picture in fresh.items():
                if picture:
                    self.pictures[space_id] = picture
                else:
                    self.pictures.pop(space_id, None)

    def picture(self, space_id: int) -> bytes | None:
        with self.lock:
            return self.pictures.get(space_id)

    def go(self, value) -> None:
        self.mac().go(to_int(value, 0, 2**63 - 1))
