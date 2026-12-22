"""Your settings. They're edited on the Mac at /settings and saved in config.json."""

import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path

HERE = Path(__file__).parent
# Inside the Mac app, the phone screen is packed next to this file.
PHONE_APP = HERE / "phone" if getattr(sys, "frozen", False) else HERE.parent / "phone" / "dist"
# Settings and the pairing token live outside the project, where Mac apps keep
# their data. The app and the Terminal version share them.
DATA = Path.home() / "Library" / "Application Support" / "Sidedeck"
APP_FOLDERS = [
    Path("/Applications"),
    Path("/Applications/Utilities"),
    Path("/System/Applications"),
    Path("/System/Applications/Utilities"),
    Path.home() / "Applications",
]
MAX_SCREENS = 10


def installed_apps() -> list[str]:
    names = {app.stem for folder in APP_FOLDERS for app in folder.glob("*.app")}
    return sorted(names, key=str.lower)


def check_screens(screens: object, panel_names: Iterable[str]) -> list[dict]:
    """Each screen has its own name, quick apps and panels. The phone swipes between them."""
    if not isinstance(screens, list) or not 1 <= len(screens) <= MAX_SCREENS:
        raise ValueError(f"Have from 1 to {MAX_SCREENS} screens")
    clean = []
    for screen in screens:
        if not isinstance(screen, dict):
            raise ValueError("Each screen needs a name, apps and panels")
        key, name = screen.get("id"), screen.get("name")
        apps, panels = screen.get("apps", []), screen.get("panels", {})
        if not isinstance(key, str) or not re.fullmatch(r"[\w-]{1,40}", key):
            raise ValueError("Each screen needs a simple id")
        if not isinstance(name, str) or len(name) > 30:
            raise ValueError("Screen names can have up to 30 characters")
        if not isinstance(apps, list) or not all(isinstance(a, str) and "/" not in a for a in apps):
            raise ValueError("Apps must be a list of names")
        if not isinstance(panels, dict):
            raise ValueError("Panels must be on or off")
        clean.append({
            "id": key,
            "name": name.strip() or "Screen",
            "apps": list(dict.fromkeys(apps)),  # removes repeats and keeps the order
            "panels": {panel: bool(panels.get(panel, False)) for panel in panel_names},
        })
    if len({screen["id"] for screen in clean}) != len(clean):
        raise ValueError("Two screens have the same id")
    return clean


def upgrade(saved: dict, defaults: dict) -> dict:
    """Older versions had one screen, with its apps and panels saved at the top level."""
    if "screens" in saved or not ("apps" in saved or "panels" in saved):
        return saved
    first = defaults["screens"][0]
    panels = saved.get("panels", {})
    if isinstance(panels, dict):
        panels = {**first["panels"], **panels}
    return {**saved, "screens": [{**first, "apps": saved.get("apps", first["apps"]), "panels": panels}]}


def check(new: dict, defaults: dict) -> dict:
    """Return clean settings, or raise ValueError. Never trust input, even your own."""
    settings = {**defaults, **{k: v for k, v in new.items() if k in defaults}}
    size = settings["iconSize"]
    if isinstance(size, bool) or not isinstance(size, int) or not 28 <= size <= 72:
        raise ValueError("Icon size must be from 28 to 72")
    note_size = settings["noteSize"]
    if isinstance(note_size, bool) or not isinstance(note_size, int) or not 12 <= note_size <= 32:
        raise ValueError("Note text size must be from 12 to 32")
    message_size = settings["messageSize"]
    if isinstance(message_size, bool) or not isinstance(message_size, int) or not 12 <= message_size <= 28:
        raise ValueError("Message text size must be from 12 to 28")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(settings["accent"])):
        raise ValueError("Accent must be a colour like #2bb3ff")
    for name in ("glass", "glow"):
        amount = settings[name]
        if isinstance(amount, bool) or not isinstance(amount, int) or not 0 <= amount <= 100:
            raise ValueError(f"{name.title()} must be from 0 to 100")
    if settings["playerSide"] not in ("left", "right"):
        raise ValueError("Player side must be left or right")
    if settings["cursorEdge"] not in ("off", "left", "right"):
        raise ValueError("Cursor edge must be off, left or right")
    return {
        "screens": check_screens(settings["screens"], defaults["screens"][0]["panels"]),
        "iconSize": size,
        "showNames": bool(settings["showNames"]),
        "noteSize": note_size,
        "messageSize": message_size,
        "accent": settings["accent"],
        "glass": settings["glass"],
        "glow": settings["glow"],
        "playerSide": settings["playerSide"],
        "keepAwake": bool(settings["keepAwake"]),
        "cursorEdge": settings["cursorEdge"],
        "restartOnAds": bool(settings["restartOnAds"]),
    }


class Settings:
    """Shared by the plug-ins, so a saved change applies without a restart."""

    def __init__(self, path: Path = DATA / "config.json") -> None:
        self.path = path
        self.defaults = json.loads((HERE / "config.example.json").read_text())
        saved = json.loads(path.read_text()) if path.exists() else {}
        self.values = check(upgrade(saved, self.defaults), self.defaults)

    def save(self, new: dict) -> None:
        self.values = check(new, self.defaults)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.values, indent=2) + "\n")
