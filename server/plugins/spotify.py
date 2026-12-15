"""Controls the Spotify desktop app with its own AppleScript commands.

This isn't Spotify's Web API, so it needs no Premium and no developer account.
"""

from mac import run_applescript
from plugins.base import Plugin, to_int

SEPARATOR = "\x1f"  # a character that never appears in song names

# Asks for everything in one go, because starting AppleScript is the slow part.
# "is running" comes first: talking to a closed app would open it.
STATE_SCRIPT = """
if application "Spotify" is not running then return "closed"
tell application "Spotify"
    if player state is stopped then return "stopped"
    set sep to character id 31
    set t to current track
    return (player state as text) & sep & (name of t) & sep & (artist of t) & sep & ¬
        (album of t) & sep & (artwork url of t) & sep & (duration of t) & sep & ¬
        ((player position * 1000) as integer) & sep & (sound volume) & sep & ¬
        shuffling & sep & repeating & sep & (id of t)
end tell
"""


def tell(command: str) -> None:
    run_applescript(f'tell application "Spotify" to {command}')


def tell_number(command: str, number: int) -> None:
    run_applescript(
        "on run argv\n"
        f'tell application "Spotify" to {command} ((item 1 of argv) as integer)\n'
        "end run",
        str(number),
    )


def parse_state(output: str) -> dict:
    """Turn the script's text into a dictionary the phone can use."""
    if output in ("closed", "stopped"):
        return {"status": output}
    (status, title, artist, album, art, duration, position,
     volume, shuffle, repeat, track_id) = output.split(SEPARATOR)
    return {
        "status": status,  # "playing" or "paused"
        "title": title,
        "artist": artist,
        "album": album,
        "art": art if art.startswith("https://") else None,
        "duration": int(duration),  # milliseconds
        "position": int(position),  # milliseconds
        "volume": int(volume),
        "shuffle": shuffle == "true",
        "repeat": repeat == "true",
        "isAd": track_id.startswith("spotify:ad:"),
    }


class Spotify(Plugin):
    name = "spotify"

    def __init__(self) -> None:
        super().__init__()
        self.actions = {
            "playpause": lambda _: tell("playpause"),
            "next": lambda _: tell("next track"),
            "previous": lambda _: tell("previous track"),
            "shuffle": lambda _: tell("set shuffling to not shuffling"),
            "repeat": lambda _: tell("set repeating to not repeating"),
            "volume": lambda v: tell_number("set sound volume to", to_int(v, 0, 100)),
            "seek": self.seek,
        }

    def seek(self, value) -> None:
        # The phone sends milliseconds, but Spotify expects seconds here.
        tell_number("set player position to", to_int(value, 0, 86_400_000) // 1000)

    def state(self) -> dict:
        return parse_state(run_applescript(STATE_SCRIPT))
