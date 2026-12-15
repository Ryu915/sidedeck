"""Starts Sidedeck when you log in, using launchd, the Mac's own service manager."""

import os
import plistlib
import subprocess
import sys
from pathlib import Path

from config import DATA, HERE

LABEL = "local.sidedeck"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
DOMAIN = f"gui/{os.getuid()}"  # "this user's login session"


def settings() -> dict:
    return {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(HERE / "main.py")],
        "WorkingDirectory": str(HERE),
        "RunAtLoad": True,  # start at login
        "KeepAlive": {"SuccessfulExit": False},  # restart only after a crash
        "StandardOutPath": str(DATA / "server.log"),
        "StandardErrorPath": str(DATA / "server.log"),
    }


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def install() -> None:
    DATA.mkdir(exist_ok=True)
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    _launchctl("bootout", f"{DOMAIN}/{LABEL}")  # remove an older copy, if any
    PLIST.write_bytes(plistlib.dumps(settings()))
    result = _launchctl("bootstrap", DOMAIN, str(PLIST))
    if result.returncode != 0:
        sys.exit(f"macOS couldn't start Sidedeck: {result.stderr.strip()}")


def uninstall() -> None:
    _launchctl("bootout", f"{DOMAIN}/{LABEL}")
    PLIST.unlink(missing_ok=True)


def restart_if_installed() -> None:
    if PLIST.exists():
        _launchctl("kickstart", "-k", f"{DOMAIN}/{LABEL}")
