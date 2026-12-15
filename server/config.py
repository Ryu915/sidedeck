"""Your settings. They're edited on the Mac at /settings and saved in config.json."""

import json
import re
import sys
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


def installed_apps() -> list[str]:
    names = {app.stem for folder in APP_FOLDERS for app in folder.glob("*.app")}
    return sorted(names, key=str.lower)


def check(new: dict, defaults: dict) -> dict:
    """Return clean settings, or raise ValueError. Never trust input, even your own."""
    settings = {**defaults, **{k: v for k, v in new.items() if k in defaults}}
    apps, size, panels = settings["apps"], settings["iconSize"], settings["panels"]
    if not isinstance(apps, list) or not all(isinstance(a, str) and "/" not in a for a in apps):
        raise ValueError("Apps must be a list of names")
    if isinstance(size, bool) or not isinstance(size, int) or not 28 <= size <= 72:
        raise ValueError("Icon size must be from 28 to 72")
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
    if not isinstance(panels, dict):
        raise ValueError("Panels must be on or off")
    return {
        "apps": list(dict.fromkeys(apps)),  # removes repeats and keeps the order
        "iconSize": size,
        "showNames": bool(settings["showNames"]),
        "accent": settings["accent"],
        "glass": settings["glass"],
        "glow": settings["glow"],
        "playerSide": settings["playerSide"],
        "keepAwake": bool(settings["keepAwake"]),
        "cursorEdge": settings["cursorEdge"],
        "panels": {name: bool(panels.get(name, True)) for name in defaults["panels"]},
    }


class Settings:
    """Shared by the plug-ins, so a saved change applies without a restart."""

    def __init__(self, path: Path = DATA / "config.json") -> None:
        self.path = path
        self.defaults = json.loads((HERE / "config.example.json").read_text())
        saved = json.loads(path.read_text()) if path.exists() else {}
        self.values = check(saved, self.defaults)

    def save(self, new: dict) -> None:
        self.values = check(new, self.defaults)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.values, indent=2) + "\n")
