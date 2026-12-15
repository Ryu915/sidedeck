"""Live CPU, temperature, memory, storage, battery and network figures."""

import time

import psutil

from plugins.base import Plugin
from temperature import ChipTemperature

# macOS keeps your files on a separate "Data" volume, so "/" alone looks too empty.
DISK = "/System/Volumes/Data" if psutil.MACOS else "/"


class Stats(Plugin):
    name = "stats"
    interval = 2.0

    def __init__(self) -> None:
        super().__init__()
        psutil.cpu_percent()  # the first reading is always 0, so use it up now
        self.last_time = time.monotonic()
        self.last_net = psutil.net_io_counters()
        self.last_state: dict = {}
        self.chip = ChipTemperature()

    def state(self) -> dict:
        # CPU and network are measured *since the last check*. If a second phone
        # connects moments later, that gap is too short to be accurate.
        elapsed = time.monotonic() - self.last_time
        if self.last_state and elapsed < 1:
            return self.last_state

        net = psutil.net_io_counters()
        battery = psutil.sensors_battery()  # None on a desktop Mac
        self.last_state = {
            "cpu": round(psutil.cpu_percent()),
            "temperature": self.chip.read(),  # Celsius, or None
            "memory": round(psutil.virtual_memory().percent),
            "disk": round(psutil.disk_usage(DISK).percent),
            "battery": round(battery.percent) if battery else None,
            "charging": bool(battery and battery.power_plugged),
            # bytes per second
            "download": self.speed(net.bytes_recv, self.last_net.bytes_recv, elapsed),
            "upload": self.speed(net.bytes_sent, self.last_net.bytes_sent, elapsed),
        }
        self.last_time += elapsed
        self.last_net = net
        return self.last_state

    @staticmethod
    def speed(now: int, before: int, seconds: float) -> int:
        # Counters can restart from zero, so never report a negative speed.
        return round(max(0, now - before) / max(seconds, 0.001))
