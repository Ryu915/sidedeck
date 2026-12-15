"""Reads your personal settings: which apps get an icon, and favourite chats."""

import json
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"  # created at runtime and ignored by Git


def load_config() -> dict:
    """Use config.json if it exists. Otherwise fall back to the default apps."""
    path = HERE / "config.json"
    if path.exists():
        return json.loads(path.read_text())
    example = json.loads((HERE / "config.example.json").read_text())
    return {"apps": example["apps"], "chats": []}
