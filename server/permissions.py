"""Checks which macOS permissions Sidedeck has, and opens the right settings page."""

from mac import _run
from plugins.whatsapp import DATABASE

PAGE = "x-apple.systempreferences:com.apple.preference.security?Privacy_"
PAGES = {"accessibility": "Accessibility", "screen": "ScreenCapture", "files": "AllFiles"}


def can_read_notifications() -> bool:
    try:
        with DATABASE.open("rb"):
            return True
    except OSError:
        return False


def status() -> dict[str, bool]:
    import Quartz  # macOS only

    return {
        "accessibility": bool(Quartz.CGPreflightPostEventAccess()),
        "screen": bool(Quartz.CGPreflightScreenCaptureAccess()),
        "files": can_read_notifications(),
    }


def open_page(name: str) -> None:
    _run(["open", PAGE + PAGES[name]])
