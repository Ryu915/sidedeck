"""Reads the chip's temperature on Apple Silicon Macs, without admin rights.

Python can't do this directly, so ctypes calls functions inside macOS's own IOKit
library. Apple doesn't document these ones, so a macOS update could break them.
If anything is missing, the reading is None and the phone hides it.
"""

import ctypes
import ctypes.util
from ctypes import c_bool, c_char_p, c_double, c_int, c_int32, c_int64, c_long, c_uint32, c_void_p

UTF8 = 0x08000100
INT32 = 3  # the number type's code in CoreFoundation
TEMPERATURE = 15  # the event type we're asking for


def _function(library, name, result, *arguments):
    # ctypes must be told each function's types, or it guesses and can crash.
    function = getattr(library, name)
    function.restype, function.argtypes = result, arguments
    return function


class ChipTemperature:
    def __init__(self) -> None:
        self.sensors: list = []
        iokit, core = (ctypes.util.find_library(n) for n in ("IOKit", "CoreFoundation"))
        if not iokit or not core:
            return  # not a Mac
        try:
            self._connect(ctypes.CDLL(iokit), ctypes.CDLL(core))
        except AttributeError:
            self.sensors = []  # this macOS no longer has one of the functions

    def _connect(self, io, cf) -> None:
        ptr = c_void_p
        make_string = _function(cf, "CFStringCreateWithCString", ptr, ptr, c_char_p, c_uint32)
        make_number = _function(cf, "CFNumberCreate", ptr, ptr, c_int, ptr)
        make_dict = _function(cf, "CFDictionaryCreate", ptr, ptr, ptr, ptr, c_long, ptr, ptr)
        read_string = _function(cf, "CFStringGetCString", c_bool, ptr, c_char_p, c_long, c_uint32)
        count = _function(cf, "CFArrayGetCount", c_long, ptr)
        item = _function(cf, "CFArrayGetValueAtIndex", ptr, ptr, c_long)
        client_create = _function(io, "IOHIDEventSystemClientCreate", ptr, ptr)
        client_match = _function(io, "IOHIDEventSystemClientSetMatching", c_int, ptr, ptr)
        client_services = _function(io, "IOHIDEventSystemClientCopyServices", ptr, ptr)
        service_property = _function(io, "IOHIDServiceClientCopyProperty", ptr, ptr, ptr)
        self._release = _function(cf, "CFRelease", None, ptr)
        self._event = _function(io, "IOHIDServiceClientCopyEvent", ptr, ptr, c_int64, c_int32, c_int64)
        self._value = _function(io, "IOHIDEventGetFloatValue", c_double, ptr, c_int32)

        def string(text: bytes):
            return make_string(None, text, UTF8)

        def number(value: int):
            return make_number(None, INT32, ctypes.byref(c_int32(value)))

        # "Only devices on Apple's page 0xff00 with usage 5", which are thermometers.
        keys = (ptr * 2)(string(b"PrimaryUsagePage"), string(b"PrimaryUsage"))
        values = (ptr * 2)(number(0xFF00), number(5))
        key_rules = ctypes.addressof(ptr.in_dll(cf, "kCFTypeDictionaryKeyCallBacks"))
        value_rules = ctypes.addressof(ptr.in_dll(cf, "kCFTypeDictionaryValueCallBacks"))
        self._client = client_create(None)  # kept, because the sensors stop working without it
        client_match(self._client, make_dict(None, keys, values, 2, key_rules, value_rules))

        self._services = client_services(self._client)
        for i in range(count(self._services) if self._services else 0):
            sensor = item(self._services, i)
            name = service_property(sensor, string(b"Product"))
            buffer = ctypes.create_string_buffer(64)
            if name and read_string(name, buffer, 64, UTF8) and b"tdie" in buffer.value:
                self.sensors.append(sensor)  # "tdie" sensors sit on the chip itself

    def read(self) -> int | None:
        """The average across the chip in Celsius, or None if it can't be read."""
        readings = []
        for sensor in self.sensors:
            event = self._event(sensor, TEMPERATURE, 0, 0)
            if event:
                readings.append(self._value(event, TEMPERATURE << 16))
                self._release(event)  # C doesn't clean up for us, so this stops a memory leak
        sensible = [r for r in readings if 0 < r < 130]
        return round(sum(sensible) / len(sensible)) if sensible else None
