"""Controls the Spotify desktop app with its own AppleScript commands.

This isn't Spotify's Web API, so it needs no Premium and no developer account.
"""

import threading
import time

from config import Settings
from mac import MacError, open_without_switching, run_applescript
from plugins.base import Plugin, to_int

SEPARATOR = "\x1f"  # a character that never appears in song names
AD_CHECK_GAP = 2  # seconds between checks for an ad, when that's switched on
AD_RESTART_GAP = 60  # at most one restart a minute, in case the ads keep coming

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
        ((player position * 1000) as integer) & sep & ¬
        shuffling & sep & repeating & sep & (id of t)
end tell
"""


def tell(command: str) -> None:
    run_applescript(f'tell application "Spotify" to {command}')


def parse_state(output: str) -> dict:
    """Turn the script's text into a dictionary the phone can use."""
    if output in ("closed", "stopped"):
        return {"status": output}
    (status, title, artist, album, art, duration, position,
     shuffle, repeat, track_id) = output.split(SEPARATOR)
    return {
        "status": status,  # "playing" or "paused"
        "id": track_id,
        "title": title,
        "artist": artist,
        "album": album,
        "art": art if art.startswith("https://") else None,
        "duration": int(duration),  # milliseconds
        "position": int(position),  # milliseconds
        "shuffle": shuffle == "true",
        "repeat": repeat == "true",
        "isAd": track_id.startswith("spotify:ad:"),
    }


class Spotify(Plugin):
    name = "spotify"

    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__()
        self.settings = settings
        self.actions = {
            "playpause": lambda _: tell("playpause"),
            "next": lambda _: tell("next track"),
            "previous": lambda _: tell("previous track"),
            "shuffle": lambda _: tell("set shuffling to not shuffling"),
            "repeat": lambda _: tell("set repeating to not repeating"),
            "seek": self.seek,
            "restart": lambda _: self.restart(),
        }
        self.restarting: dict | None = None  # what to show on the phone meanwhile
        self.restart_lock = threading.Lock()
        self.restarted_at = float("-inf")
        self.ad_restarted_at = float("-inf")
        self.closing = threading.Event()

    def start(self, push) -> None:
        # Its own thread, so ads are skipped even while no phone is connected.
        threading.Thread(target=self.watch_for_ads, daemon=True).start()

    def stop(self) -> None:
        self.closing.set()

    def watch_for_ads(self) -> None:
        while not self.closing.wait(AD_CHECK_GAP):
            try:
                self.skip_ad()
            except MacError:
                pass  # Spotify is busy or closing, so try again next time

    def skip_ad(self) -> bool:
        """If switched on, restart Spotify when an ad plays. It then moves on to the next song."""
        if not (self.settings and self.settings.values["restartOnAds"]) or self.restarting:
            return False
        if time.monotonic() - self.ad_restarted_at < AD_RESTART_GAP:
            return False
        now = self.read()
        if now["status"] != "playing" or not now["isAd"]:
            return False
        self.ad_restarted_at = time.monotonic()
        self.restart()
        return True

    def seek(self, value) -> None:
        # The phone sends milliseconds, but Spotify expects seconds here.
        run_applescript(
            "on run argv\n"
            'tell application "Spotify" to set player position to ((item 1 of argv) as integer)\n'
            "end run",
            str(to_int(value, 0, 86_400_000) // 1000),
        )

    def state(self) -> dict:
        shown = self.restarting  # don't talk to Spotify while it's closing
        return shown or self.read()

    def read(self) -> dict:
        return parse_state(run_applescript(STATE_SCRIPT))

    def restart(self) -> str | None:
        """Quit Spotify, open it again, and carry on from the same place."""
        if not self.restart_lock.acquire(blocking=False):
            return None  # already restarting
        try:
            if time.monotonic() - self.restarted_at < 2:
                return None  # an extra tap that was waiting in line
            before = self.read()
            self.restarting = {**before, "status": "paused", "restarting": True}
            if before["status"] != "closed":
                tell("quit")
                self.wait_until_closed()
            open_without_switching("Spotify", "com.spotify.client")
            return self.resume(before)
        finally:
            self.restarting = None
            self.restarted_at = time.monotonic()
            self.restart_lock.release()

    def wait_until_closed(self) -> None:
        for _ in range(20):
            if run_applescript('return application "Spotify" is running') == "false":
                return
            time.sleep(0.5)
        raise MacError("Spotify didn't close. Check it on your Mac.")

    def resume(self, before: dict) -> str | None:
        if "id" not in before:
            return None  # nothing was playing, so opening it is enough
        for _ in range(30):  # Spotify needs a few seconds before it answers
            time.sleep(0.5)
            try:
                now = self.read()
                if before["status"] == "playing" and now["status"] in ("paused", "stopped"):
                    tell("play")
                elif "id" in now:
                    if now["id"] != before["id"]:
                        return None  # Spotify chose another song, so leave it alone
                    if abs(now["position"] - before["position"]) < 3000:
                        return None  # back where it was
                    self.seek(before["position"])
            except MacError:
                pass  # still starting
        return "Spotify is open, but couldn't return to the same place"
