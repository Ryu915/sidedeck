"""Decides what each key means while you're typing on the phone.

This has no macOS code, so it can be tested anywhere. Key numbers are positions
on the keyboard, and are the same on every Mac.
"""

SHIFT, CONTROL, OPTION, COMMAND = 1 << 17, 1 << 18, 1 << 19, 1 << 20

ESCAPE = 53
TEXT = {36: "\n", 76: "\n", 48: "\t"}  # Return, Enter and Tab
DELETE = {51: "backward", 117: "forward"}
MOVE = {123: ("backward", "character"), 124: ("forward", "character"),
        126: ("backward", "line"), 125: ("forward", "line")}
ENDS = {115: "backward", 119: "forward"}  # Home and End
SWITCHERS = {48, 49, 50}  # with Command: Tab, Space and `, which all leave for another app
F_KEYS = {122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111, 105, 107, 113, 106, 64, 79, 80, 90}
COMMANDS = {"a": "all", "c": "copy", "x": "cut", "v": "paste"}


def read_key(code: int, flags: int, text: str) -> dict | str:
    """Return a message for the phone, or one of these words:

    "stop"   give the keyboard back to the Mac, and drop this key
    "leave"  give the keyboard back, and let the Mac have this key too
    "pass"   let the Mac have this key, and carry on
    "drop"   ignore it
    """
    shift, option, command = flags & SHIFT, flags & OPTION, flags & COMMAND
    if code == ESCAPE:
        return "stop"
    if flags & CONTROL or code in F_KEYS:
        return "pass"  # such as Control-arrow, which changes desktop
    if code in MOVE or code in ENDS or code in DELETE:
        if code in DELETE:
            way, unit = DELETE[code], "character"
        elif code in ENDS:
            way, unit = ENDS[code], "documentboundary"
        else:
            way, unit = MOVE[code]
        if unit == "line" and (command or option):
            unit = "documentboundary" if command else "paragraphboundary"
        elif unit == "character" and (command or option):
            unit = "lineboundary" if command else "word"
        key = "delete" if code in DELETE else "move"
        return {"key": key, "way": way, "unit": unit, "select": bool(shift)}
    if command:
        if code in SWITCHERS:
            return "leave"
        letter = text.lower()
        if shift and letter in "345#$%" and letter:
            return "pass"  # the Mac's own screenshot keys
        if letter == "z":
            return {"key": "redo" if shift else "undo"}
        return {"key": COMMANDS[letter]} if letter in COMMANDS else "drop"
    if code in TEXT:
        return {"key": "text", "text": TEXT[code]}
    if not text:
        return "drop"
    if "" <= text[0] <= "":
        return "pass"  # F keys, which macOS gives private letters
    return {"key": "text", "text": text} if text.isprintable() else "drop"
