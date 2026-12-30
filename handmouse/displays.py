"""Finding, choosing and remembering the display."""

import json
import sys
from collections import namedtuple

import pyautogui

from . import config as cfg
from .config import read_json


Display = namedtuple("Display", "x y width height name primary")

def list_displays():
    displays = []
    try:
        from screeninfo import get_monitors
        displays = [Display(m.x, m.y, m.width, m.height, m.name or "display", bool(m.is_primary))
                    for m in get_monitors()]
    except Exception as e:
        print(f"Could not list displays ({e}); using the whole desktop.")
    if not displays:
        w, h = pyautogui.size()
        displays = [Display(0, 0, w, h, "desktop", True)]
    return displays

def remember_display(d):
    try:
        cfg.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        cfg.STATE.write_text(json.dumps({"display": d.name}))
    except OSError as e:
        print(f"Could not save the display choice: {e}")

def choose_display(displays, ask_again=False):
    """The remembered display, else ask in the terminal, else the primary one."""
    if len(displays) == 1:
        return displays[0]
    default = next((i for i, d in enumerate(displays) if d.primary), 0)
    saved = read_json(cfg.STATE).get("display")
    if not ask_again:
        for d in displays:
            if d.name == saved:
                return d
    if not (sys.stdin and sys.stdin.isatty()):
        return displays[default]     # started from the app menu: change it in the tray
    print("\nDisplays found:")
    for i, d in enumerate(displays):
        print(f"  [{i}] {d.width}x{d.height} at +{d.x}+{d.y}  {d.name}{' (primary)' if d.primary else ''}")
    while True:
        try:
            answer = input(f"Which display should the hand control? [{default}]: ").strip()
        except EOFError:
            answer = ""
        if not answer:
            answer = str(default)
        if answer.isdigit() and int(answer) < len(displays):
            remember_display(displays[int(answer)])
            return displays[int(answer)]
        print("Please enter one of the numbers listed.")
