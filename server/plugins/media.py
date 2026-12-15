"""Media keys. macOS sends them to whichever app played last, e.g. YouTube in Chrome."""

from mac import press_media_key
from plugins.base import Plugin

# Key codes from Apple's IOKit header, ev_keymap.h
KEYS = {"playpause": 16, "next": 17, "previous": 18}


class Media(Plugin):
    name = "media"
    interval = 60.0  # nothing to report, because keys have no state

    def __init__(self) -> None:
        super().__init__()
        # "code=code" saves each key's own code. Without it, every lambda would
        # share the loop variable and press the last key.
        self.actions = {
            action: lambda _, code=code: press_media_key(code) for action, code in KEYS.items()
        }
