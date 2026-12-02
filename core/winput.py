"""Toetsen versturen naar Windows (sneltoetsen, mediatoetsen, tekst typen).

Gebruikt de Windows-functie SendInput, dus er is geen extra library nodig.
"""
import ctypes
import sys
import time
from ctypes import wintypes

IS_WINDOWS = sys.platform == "win32"

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
INPUT_KEYBOARD = 1

ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


VK = {
    "ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "windows": 0x5B,
    "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B, "space": 0x20, "tab": 0x09,
    "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "printscreen": 0x2C, "pause": 0x13, "capslock": 0x14,
    "volumeup": 0xAF, "volumedown": 0xAE, "volumemute": 0xAD,
    "next": 0xB0, "prev": 0xB1, "stop": 0xB2, "play_pause": 0xB3,
    "plus": 0xBB, "minus": 0xBD, "comma": 0xBC, "period": 0xBE,
}
for _i in range(1, 25):
    VK[f"f{_i}"] = 0x70 + _i - 1
for _c in "abcdefghijklmnopqrstuvwxyz":
    VK[_c] = ord(_c.upper())
for _d in "0123456789":
    VK[_d] = ord(_d)
for _d in range(10):
    VK[f"num{_d}"] = 0x60 + _d

EXTENDED = {0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x26, 0x28, 0x25, 0x27, 0x5B,
            0xAF, 0xAE, 0xAD, 0xB0, 0xB1, 0xB2, 0xB3}

MEDIA_KEYS = {
    "play_pause": "play_pause", "next": "next", "prev": "prev", "stop": "stop",
    "volume_up": "volumeup", "volume_down": "volumedown", "volume_mute": "volumemute",
}


def _send(inputs):
    if not IS_WINDOWS or not inputs:
        return
    arr = (INPUT * len(inputs))(*inputs)
    ctypes.windll.user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _key(vk, up=False):
    flags = KEYEVENTF_KEYUP if up else 0
    if vk in EXTENDED:
        flags |= KEYEVENTF_EXTENDEDKEY
    return INPUT(type=INPUT_KEYBOARD, u=_INPUTUNION(ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags)))


def parse_combo(combo):
    """'ctrl+shift+f13' -> [0x11, 0x10, 0x7C]. Geeft ValueError bij een onbekende toets."""
    keys = []
    for part in combo.lower().replace(" ", "").split("+"):
        if not part:
            continue
        if part not in VK:
            raise ValueError(f"Onbekende toets: '{part}'")
        keys.append(VK[part])
    if not keys:
        raise ValueError("Geen toetsen opgegeven")
    return keys


def press_combo(combo):
    keys = parse_combo(combo)
    down = [_key(k) for k in keys]
    up = [_key(k, up=True) for k in reversed(keys)]
    _send(down)
    time.sleep(0.03)
    _send(up)


def press_media(name):
    vk = VK[MEDIA_KEYS[name]]
    _send([_key(vk), _key(vk, up=True)])


def type_text(text):
    inputs = []
    for ch in text:
        code = ord(ch)
        for up in (False, True):
            flags = KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if up else 0)
            inputs.append(INPUT(type=INPUT_KEYBOARD,
                                u=_INPUTUNION(ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=flags))))
    _send(inputs)
