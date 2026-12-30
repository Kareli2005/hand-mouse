#!/usr/bin/env python3
"""
hand_mouse.py - control the mouse with one hand; the hand is drawn over your desktop.

GESTURES
  Move          Index finger only, or open hand. The index fingertip is the cursor.
  Left click    Pinch thumb + index and let go. Other fingers may be open or folded.
  Drag          Keep pinching and move your hand; let go to drop (windows, files, text).
  Double click  Two quick index pinches.
  Right click   Pinch thumb + middle.
  Scroll        Index + middle up, others folded. Move the hand up or down.
  Swipe         Same two fingers, quick sideways flick = browser back / forward.
  Zoom          Index + pinky up, middle + ring folded. Move the hand up = zoom in,
                down = zoom out (sends Ctrl + mouse wheel).
  Rest          Fist: nothing happens.

The letters I M R P at the top of the screen show which fingers are seen as open
(Index, Middle, Ring, Pinky). If a gesture does not react, look there first.

FIRST RUN:  python hand_mouse.py --calibrate
Show six hand poses for a few seconds each (about 35 seconds), following the text on
screen. It learns your hand, saves it to hand_profile.npz, and then starts normally.
Repeat it whenever you like; delete the file to go back to the built-in settings.

If it misbehaves:  python hand_mouse.py --record
saves the hand points (numbers only, no pictures) to hand_log.csv for troubleshooting.

EVERYDAY USE (after ./install.sh): start "Hand Mouse" from the app menu.
  Pause / resume   tray icon, or start "Hand Mouse" again, or push the real mouse into
                   the top-left corner (pause only). `run.sh --toggle` does the same,
                   so you can bind it to a keyboard shortcut.
  Quit             tray icon > Quit, or Ctrl+C in the terminal.
  Display          asked once and remembered; change it in the tray or with --choose.

Your own settings go in ~/.config/hand-mouse/settings.json, for example
  {"TOUCH_GAP": 0.34, "SCROLL_SENSITIVITY": 60}
so that updating the program never overwrites them.
Requires an X11 (Xorg) session.
"""

# ============================================================================
# CONFIGURATION - tune everything here
# ============================================================================
# --- Camera ---
CAMERA_INDEX = 0
FRAME_W, FRAME_H = 640, 480
CAMERA_FPS = 30

# --- Active box: the part of the camera picture that maps to the WHOLE display.
# The bottom margin is large on purpose: your palm is below your fingertip, so
# without it the hand leaves the picture before the cursor reaches the bottom.
MARGIN_LEFT = 0.20
MARGIN_RIGHT = 0.20
MARGIN_TOP = 0.12
MARGIN_BOTTOM = 0.40

# --- Cursor smoothing (EMA that speeds up when the hand moves fast) ---
SMOOTH_SLOW = 0.25               # small movements: lower = steadier
SMOOTH_FAST = 0.85               # big movements: higher = less lag
SMOOTH_FAST_DISTANCE = 220       # pixels from the target at which SMOOTH_FAST applies

# --- Finger open/closed ---
# Reach = distance wrist->fingertip divided by wrist->middle joint (3D).
# Measured on real hand photos: closed fingers are below about 1.07, open above 1.31.
FINGER_OPEN_REACH = 1.21         # opens above this; lower it if open fingers are not seen
FINGER_CLOSED_REACH = 1.15       # closes below this; raise it if closed fingers look open

# --- Pinch clicks: thumb + index = left, thumb + middle = right ---
TOUCH_GAP = 0.30                 # touching below this (gap / palm length); raise if missed
TOUCH_REOPEN = 0.10              # opening this much lets go, so small taps work
# With the other fingers folded a pinch looks a bit like a fist. A small built-in network,
# trained on photos of about 200 people's hands, tells them apart.
PINCH_FOLDED_SURE = 0.50         # certainty (0-1) a folded-finger pinch needs; lower = easier
PINCH_SURE = 0.75                # certainty at which a pinch counts even if the gap looks wider
PINCH_RELEASE = 0.40             # below this a half-open shape counts as "not pinching"
PINCH_MAX_GAP = 0.55             # fingertip distance / palm length must be below this
FIST_REACH = 0.78                # all fingers closed and index folded below this = fist
PINCH_STEADY = 0.09              # finger must stop bending; a closing fist passes through
AIM_LOCK_DROP = 0.20             # freeze the cursor once the thumb gets this much closer
AIM_REWIND = 0.10                # go back to where the cursor was this long before
CLICK_COOLDOWN = 0.15            # minimum seconds between clicks
RIGHT_CLICK_COOLDOWN = 0.70      # minimum seconds between right clicks
DOUBLE_CLICK_TIME = 0.80         # two pinches within this time...
DOUBLE_CLICK_DISTANCE = 40       # ...and this many pixels = double click

# --- Drag: keep pinching and move ---
DRAG_DELAY = 0.30                # a pinch shorter than this never drags
DRAG_START = 50                  # hand movement (screen pixels) that starts a drag
DRAG_SPEED = 1.0                 # higher = less hand movement needed while dragging

# --- Scroll / swipe (index + middle) ---
TWO_FINGER_HOLD = 0.05           # seconds the pose must be held before it scrolls
SCROLL_SENSITIVITY = -60.0        # negative = like a phone (page follows the hand); positive = like a mouse wheel
SCROLL_START = 0.012             # movement needed before scrolling starts
SWIPE_ENABLED = True
SWIPE_WINDOW = 0.35
SWIPE_MIN_DISTANCE = 0.18
SWIPE_COOLDOWN = 0.80
SWIPE_RIGHT_KEYS = ("alt", "right")   # browser forward
SWIPE_LEFT_KEYS = ("alt", "left")     # browser back
# Workspaces instead: ("ctrl", "alt", "right") / ("ctrl", "alt", "left")

# --- Zoom (index + pinky) ---
ZOOM_HOLD = 0.12                 # seconds the pose must be held before it zooms
ZOOM_SENSITIVITY = 25.0          # zoom steps per full camera height; negative = reversed

# --- Overlay ---
OVERLAY_ENABLED = True           # False = no drawing, cursor control only
OVERLAY_BYPASS_WM = True         # covers the whole display incl. panels; False if it crashes
OVERLAY_SHOW_STATUS = True
HAND_SIZE = 130                  # drawn palm length (pixels) at normal distance
HAND_DEPTH = 1.4                 # near = bigger, far = smaller; 0 = always the same size
HAND_NORMAL_PALM = 100           # your palm length in the camera picture at normal distance

MIN_DETECTION_CONF = 0.6
MIN_TRACKING_CONF = 0.5
# ============================================================================

import base64
import faulthandler
import fcntl
import json
import math
import os
import signal
import sys
import threading
import time
from collections import deque, namedtuple
from pathlib import Path

import cv2
# Some OpenCV builds point Qt at their own plugins, which crashes the overlay.
os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)
os.environ.pop("QT_QPA_FONTDIR", None)
import mediapipe as mp
import numpy as np
# Unused helper of pyautogui that exits the whole program if tkinter is missing.
sys.modules.setdefault("mouseinfo", None)
import pyautogui
from PyQt5 import QtCore, QtGui, QtWidgets

faulthandler.enable()            # if native code crashes, print the exact line
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "hand-mouse"
SETTINGS = CONFIG_DIR / "settings.json"      # your overrides of the values above
STATE = CONFIG_DIR / "state.json"            # what the program remembers (display)
LOCK = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / f"hand-mouse-{os.getuid()}.lock"


def read_json(path):
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        print(f"Ignoring {path}: {e}", flush=True)
        return {}


def load_settings():
    """Apply settings.json on top of the CONFIGURATION block."""
    for name, value in read_json(SETTINGS).items():
        old = globals().get(name)
        number = isinstance(old, (int, float)) and not isinstance(old, bool)
        fits = (name.isupper() and old is not None and
                (isinstance(value, (int, float)) and not isinstance(value, bool) if number
                 else isinstance(value, list) if isinstance(old, tuple)
                 else type(value) is type(old)))
        if fits:
            globals()[name] = value
        else:
            print(f"Ignoring unknown or wrong setting: {name}", flush=True)

Display = namedtuple("Display", "x y width height name primary")
Point = namedtuple("Point", "x y z")

# (middle joint, tip) for each finger
FINGERS = {"index": (6, 8), "middle": (10, 12), "ring": (14, 16), "pinky": (18, 20)}
THUMB_TIP = 4
TIP_IDS = {4, 8, 12, 16, 20}
WRIST, INDEX_MCP, INDEX_TIP, MIDDLE_MCP, MIDDLE_TIP = 0, 5, 8, 9, 12
PINKY_MCP = 17
BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9),
         (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16),
         (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)]


def clamp(v, lo, hi):
    return min(max(v, lo), hi)


def finger_reach(lm, joint, tip):
    """How far the fingertip reaches past its middle joint, seen from the wrist."""
    def d(i):   # x and z are fractions of the picture width, y of its height
        return math.sqrt(((lm[i].x - lm[0].x) * FRAME_W) ** 2
                         + ((lm[i].y - lm[0].y) * FRAME_H) ** 2
                         + ((lm[i].z - lm[0].z) * FRAME_W) ** 2)
    return d(tip) / (d(joint) or 1e-6)


def pinch_gap(lm, tip):
    """Distance thumb tip -> fingertip, divided by palm length."""
    def d(a, b):
        return math.hypot((lm[a].x - lm[b].x) * FRAME_W, (lm[a].y - lm[b].y) * FRAME_H)
    return d(THUMB_TIP, tip) / (d(WRIST, MIDDLE_MCP) or 1e-6)


class Pinch:
    """Watches one thumb pinch. update() returns "down", "up" or None."""

    def __init__(self):
        self.armed = False       # True once the hand was seen without this pinch
        self.apart = False       # True once the fingertips were far apart
        self.last = None         # finger reach in the previous pinching frame
        self.down = False
        self.least = 9.0         # smallest gap during this pinch
        self.open_frames = 0

    def update(self, sure, gap, reach, others_open, nearest, patience=2):
        """sure: recogniser certainty; nearest: this fingertip is the one nearest the thumb."""
        if gap > PINCH_MAX_GAP or sure < PINCH_RELEASE:
            self.apart = True
        close = gap < TOUCH_GAP and nearest
        looks_like = sure > PINCH_SURE and gap < PINCH_MAX_GAP
        if others_open:
            # Contact counts by itself. A pinch that is only recognised by its look needs
            # wide-open fingers first, or half-open fingers between taps would click again.
            touching = (close and (reach > FIST_REACH or sure > PINCH_FOLDED_SURE)
                        or looks_like and self.apart)
        else:
            touching = close and sure > PINCH_FOLDED_SURE or looks_like

        if self.down:
            self.least = min(self.least, gap)
            opened = gap > max(self.least + TOUCH_REOPEN, TOUCH_GAP) or (
                not others_open and reach < FIST_REACH and sure < PINCH_RELEASE)
            # Several frames in a row, so one badly tracked frame does not drop a drag.
            self.open_frames = self.open_frames + 1 if opened else 0
            if self.open_frames < patience:
                return None
            self.armed, self.last, self.down = True, None, False
            return "up"
        if not touching:
            self.last = None
            if gap > TOUCH_GAP or sure < PINCH_RELEASE:
                self.armed = True
            return None
        if not self.armed:
            return None
        steady = self.last is not None and abs(reach - self.last) < PINCH_STEADY
        self.last = reach
        if not steady:
            return None
        self.armed, self.last, self.down, self.least = False, None, True, gap
        self.apart, self.open_frames = False, 0
        return "down"


def cam_to_screen(nx, ny, d):
    """Camera position (0..1) -> desktop pixel. The active box covers the whole display."""
    u = (nx - MARGIN_LEFT) / (1.0 - MARGIN_LEFT - MARGIN_RIGHT)
    v = (ny - MARGIN_TOP) / (1.0 - MARGIN_TOP - MARGIN_BOTTOM)
    # 1px inside the edge so the hand cannot trigger the FAILSAFE corner
    return (d.x + clamp(u * (d.width - 1), 1, d.width - 2),
            d.y + clamp(v * (d.height - 1), 1, d.height - 2))


def load_net(data):
    """Network weights: 40 inputs -> 24 -> 7 classes."""
    w = np.frombuffer(base64.b64decode(data), "<f2").astype(np.float32)
    a, b, c, d = np.split(w, np.cumsum([40 * 24, 24, 24 * 7]))
    return a.reshape(40, 24), b, c.reshape(24, 7), d


def hand_shape(lm):
    """21 points -> 40 numbers that do not depend on hand size, tilt, or left/right."""
    z = np.array([complex(p.x * FRAME_W, p.y * FRAME_H) for p in lm])
    z = z - z[WRIST]
    z = z / (z[MIDDLE_MCP] or 1.0)
    if z[5].imag < z[17].imag:
        z = z.conj()
    return np.r_[z.real[1:], z.imag[1:]]


def class_probs(x, net):
    a, b, c, d = net
    out = np.maximum(x @ a + b, 0) @ c + d
    p = np.exp(out - out.max(-1, keepdims=True))
    return p / p.sum(-1, keepdims=True)


def pinch_certainty(lm):
    """Returns (thumb+index, thumb+middle) certainty, each 0..1."""
    x = hand_shape(lm)
    p = class_probs(x, BUILT_IN_NET)
    if NET is not BUILT_IN_NET:
        # Calibration helps, but cannot overrule: either opinion alone can reach 0.75.
        p = np.minimum((p + class_probs(x, NET)) * 0.75, 1.0)
    return float(p[1]), float(p[2])


def personalize(net, shapes, labels, steps=400):
    """Adjust the last network layer to the user's own calibration poses."""
    a, b, c, d = (w.copy() for w in net)
    rng = np.random.default_rng(0)
    shapes, labels = np.asarray(shapes, np.float32), np.asarray(labels)
    x, y = [], []
    for k in np.unique(labels):                  # same amount of every pose, plus variation
        own = shapes[labels == k][rng.integers((labels == k).sum(), size=300)]
        z = (own[:, :20] + 1j * own[:, 20:]) * np.exp(1j * rng.normal(0, 0.1, (300, 1)))
        z = z.real * rng.normal(1, 0.06, (300, 1)) + 1j * z.imag * rng.normal(1, 0.06, (300, 1))
        x.append(np.c_[z.real, z.imag] + rng.normal(0, 0.02, own.shape))
        y.append(np.full(300, k))
    x, y = np.concatenate(x), np.eye(7)[np.concatenate(y)]
    h = np.maximum(x @ a + b, 0)
    c0, d0, mc, md, vc, vd = c.copy(), d.copy(), 0, 0, 0, 0
    for t in range(1, steps + 1):                # Adam, staying close to the built-in weights
        out = h @ c + d
        p = np.exp(out - out.max(1, keepdims=True))
        e = (p / p.sum(1, keepdims=True) - y) / len(x)
        gc, gd = h.T @ e + 2e-4 * (c - c0), e.sum(0) + 2e-4 * (d - d0)
        mc, md = 0.9 * mc + 0.1 * gc, 0.9 * md + 0.1 * gd
        vc, vd = 0.99 * vc + 0.01 * gc ** 2, 0.99 * vd + 0.01 * gd ** 2
        f, g = 1 - 0.9 ** t, 1 - 0.99 ** t
        c = c - 0.02 * (mc / f) / (np.sqrt(vc / g) + 1e-8)
        d = d - 0.02 * (md / f) / (np.sqrt(vd / g) + 1e-8)
    return a, b, c, d


NET = BUILT_IN_NET = load_net(
    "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")


class GestureEngine:
    """Turns landmarks into mouse actions. `mouse` is pyautogui (or a fake for testing)."""

    def __init__(self, disp, mouse):
        self.disp, self.mouse = disp, mouse
        self.last_click = self.last_right = self.last_swipe = -1e9
        self.last_click_at = (0, 0)
        self.held = False            # True while we hold the left mouse button down
        self.reset()

    def release(self):
        """Never leave the mouse button stuck down."""
        if not self.held:
            return
        self.held = self.dragging = False
        safe = getattr(self.mouse, "FAILSAFE", None)
        if safe is not None:
            self.mouse.FAILSAFE = False      # letting go must work in the corner too
        try:
            self.mouse.mouseUp()
        finally:
            if safe is not None:
                self.mouse.FAILSAFE = safe

    def reset(self):
        self.release()
        self.dragging = False
        self.open = dict.fromkeys(FINGERS, False)
        self.cursor = None
        self.trail = deque()         # (time, x, y) recent cursor positions
        self.gaps = deque()          # (time, gap) recent thumb-index gap
        self.frozen = False
        self.left, self.right = Pinch(), Pinch()
        self.pose, self.pose_since = None, 0.0
        self.candidate = None        # a new pose waiting for confirmation
        self.zoom_from, self.zoom_acc = None, 0.0
        self.end_scroll()

    def end_scroll(self):
        self.two = deque()           # (time, x, y) of the two-finger midpoint
        self.scroll_from = None
        self.scrolling = False
        self.scroll_acc = 0.0

    def fingers(self):
        return "".join(n[0].upper() if self.open[n] else "-" for n in FINGERS)

    def update(self, lm, now):
        """lm: the 21 hand points of this frame. Returns the gesture name."""
        reach = {}
        for name, (joint, tip) in FINGERS.items():
            reach[name] = finger_reach(lm, joint, tip)
            if reach[name] > FINGER_OPEN_REACH:
                self.open[name] = True
            elif reach[name] < FINGER_CLOSED_REACH:
                self.open[name] = False
        pose = tuple(n for n in FINGERS if self.open[n])
        unclear = False
        if pose != self.pose:
            # A change must be seen in two frames in a row, so one badly tracked frame
            # does not interrupt a scroll or make the cursor jump.
            if self.pose is None or pose == self.candidate:
                self.pose, self.pose_since, self.candidate = pose, now, None
            else:
                self.candidate = pose
                pose = self.pose
                unclear = True       # do nothing on this frame
        else:
            self.candidate = None
        held = now - self.pose_since

        if pose != ("index", "middle"):
            self.end_scroll()
        if pose != ("index", "pinky"):
            self.zoom_from, self.zoom_acc = None, 0.0

        clicked = self.pinches(lm, reach, now)
        if self.held:
            return clicked or self.drag(lm, now)
        if clicked:
            return clicked
        if self.left.down or self.right.down:
            return "PINCH"           # cursor stays still until the fingers let go
        if self.left.last is not None or self.right.last is not None:
            return "..."

        if unclear:
            return "..."
        if pose == ("index",) or len(pose) == 4:
            return self.point(lm, now)
        self.stop_pointing()
        if pose == ("index", "middle"):
            return self.two_fingers(lm, held, now)
        if pose == ("index", "pinky"):
            return self.zoom(lm, held)
        return "REST"

    # ---- thumb pinches: left, right and double click -----------------------
    def pinches(self, lm, reach, now):
        sure_i, sure_m = pinch_certainty(lm)
        if not any(self.open.values()) and reach["index"] < FIST_REACH:
            sure_i = 0.0             # everything folded tightly: a fist
        gap_i, gap_m = pinch_gap(lm, INDEX_TIP), pinch_gap(lm, MIDDLE_TIP)
        ring_pinky = self.open["ring"] or self.open["pinky"]
        left = self.left.update(sure_i, gap_i, reach["index"],
                                ring_pinky or self.open["middle"], gap_i <= gap_m,
                                patience=3 if self.dragging else 2)
        if left == "up" and self.held:
            dragged = self.dragging
            self.release()
            return "DROP" if dragged else "RELEASE"
        # In the zoom pose the thumb rests on the folded middle finger: not a right click.
        zooming = (self.open["index"] and self.open["pinky"]
                   and not self.open["middle"] and not self.open["ring"])
        # Right click always needs the recogniser: a finger passing the thumb on its way
        # to a fist or a point must not open a menu.
        right = None if zooming else self.right.update(sure_m, gap_m, reach["middle"],
                                                       False, gap_m < gap_i)
        if self.held or now - self.last_click < CLICK_COOLDOWN:
            return None
        if left == "down" and not self.right.down:
            if not self.frozen:
                self.rewind(now)
            return self.left_down(lm, now)
        if right == "down" and not self.left.down:
            if now - self.last_right < RIGHT_CLICK_COOLDOWN:
                return None
            if not self.frozen:
                self.rewind(now)
            self.last_right = now
            self.mouse.click(button="right")
            return "RIGHT CLICK"
        return None

    def left_down(self, lm, now):
        gap, self.last_click = now - self.last_click, now
        here = self.cursor or self.mouse_position()
        near = math.dist(here, self.last_click_at) <= DOUBLE_CLICK_DISTANCE
        self.last_click_at = here
        name = "LEFT CLICK"
        if gap <= DOUBLE_CLICK_TIME and near:
            # Desktops only join clicks less than about 0.4 s apart. If the pinches were
            # slower than that, add the first click again right before this one.
            if gap >= 0.35:
                self.mouse.click()
            self.last_click = now - DOUBLE_CLICK_TIME    # a third pinch starts afresh
            name = "DOUBLE CLICK"
        self.mouse.mouseDown()
        self.held, self.dragging = True, False
        self.cursor = here
        self.down_at, self.down_cursor, self.down_hand = now, here, self.knuckle(lm)
        return name

    def mouse_position(self):
        where = getattr(self.mouse, "position", None)
        return tuple(where()) if where else self.last_click_at

    def knuckle(self, lm):
        """The index knuckle in screen pixels. It stays put while the fingers move."""
        d = self.disp
        return (lm[INDEX_MCP].x / (1.0 - MARGIN_LEFT - MARGIN_RIGHT) * d.width,
                lm[INDEX_MCP].y / (1.0 - MARGIN_TOP - MARGIN_BOTTOM) * d.height)

    def drag(self, lm, now):
        hand = self.knuckle(lm)
        if not self.dragging:
            if now - self.down_at < DRAG_DELAY or math.dist(hand, self.down_hand) < DRAG_START:
                return "PINCH"
            self.dragging, self.down_hand = True, hand     # start from here: no jump
        d = self.disp
        tx = clamp(self.down_cursor[0] + (hand[0] - self.down_hand[0]) * DRAG_SPEED,
                   d.x + 1, d.x + d.width - 2)
        ty = clamp(self.down_cursor[1] + (hand[1] - self.down_hand[1]) * DRAG_SPEED,
                   d.y + 1, d.y + d.height - 2)
        self.smooth_to(tx, ty)
        return "DRAG"

    # ---- index finger: move ------------------------------------------------
    def stop_pointing(self):
        self.frozen = False
        self.gaps.clear()

    def point(self, lm, now):
        gap = pinch_gap(lm, INDEX_TIP)
        self.gaps.append((now, gap))
        while now - self.gaps[0][0] > 0.4:
            self.gaps.popleft()
        if gap < max(g for _, g in self.gaps) - AIM_LOCK_DROP:
            if not self.frozen:      # thumb and index are closing: hold the aim
                self.frozen = True
                self.rewind(now)
            return "AIM LOCKED"
        self.frozen = False

        tx, ty = cam_to_screen(lm[INDEX_TIP].x, lm[INDEX_TIP].y, self.disp)
        self.smooth_to(tx, ty)
        self.trail.append((now, *self.cursor))
        while now - self.trail[0][0] > 0.5:
            self.trail.popleft()
        return "MOVE"

    def smooth_to(self, tx, ty):
        if self.cursor is None:
            self.cursor = (tx, ty)
        else:
            x, y = self.cursor
            k = min(math.hypot(tx - x, ty - y) / SMOOTH_FAST_DISTANCE, 1.0)
            alpha = SMOOTH_SLOW + (SMOOTH_FAST - SMOOTH_SLOW) * k
            self.cursor = (x + alpha * (tx - x), y + alpha * (ty - y))
        self.mouse.moveTo(round(self.cursor[0]), round(self.cursor[1]))

    def rewind(self, now):
        """Undo the small cursor drift caused by the fingers starting to move."""
        if not self.trail or now - self.trail[-1][0] > 0.3:
            return                   # the cursor was already resting
        for t, x, y in reversed(self.trail):
            if now - t >= AIM_REWIND:
                self.cursor = (x, y)
                self.mouse.moveTo(round(x), round(y))
                break
        self.trail.clear()

    # ---- index + middle: scroll and swipe ----------------------------------
    def two_fingers(self, lm, held, now):
        if held < TWO_FINGER_HOLD:
            return "SCROLL..."
        # Knuckles, not fingertips: folding the fingers must not scroll back.
        x = (lm[INDEX_MCP].x + lm[MIDDLE_MCP].x) / 2
        y = (lm[INDEX_MCP].y + lm[MIDDLE_MCP].y) / 2
        self.two.append((now, x, y))
        while now - self.two[0][0] > SWIPE_WINDOW:
            self.two.popleft()
        if self.scroll_from is None:
            self.scroll_from = (x, y)

        dx, dy = x - self.two[0][1], y - self.two[0][2]
        if not self.scrolling:
            if (SWIPE_ENABLED and abs(dx) >= SWIPE_MIN_DISTANCE and abs(dx) > 2 * abs(dy)
                    and now - self.last_swipe >= SWIPE_COOLDOWN):
                self.mouse.hotkey(*(SWIPE_RIGHT_KEYS if dx > 0 else SWIPE_LEFT_KEYS))
                self.last_swipe = now
                self.end_scroll()
                return "SWIPE RIGHT" if dx > 0 else "SWIPE LEFT"
            if abs(dy) >= SCROLL_START and abs(dy) > abs(dx):
                self.scrolling = True
                self.scroll_from = (x, y)
            return "SCROLL READY"

        self.scroll_acc += (self.scroll_from[1] - y) * SCROLL_SENSITIVITY  # direction set by the sign above
        self.scroll_from = (x, y)
        steps = int(self.scroll_acc)
        if steps:
            self.mouse.scroll(steps)
            self.scroll_acc -= steps
        return "SCROLL"

    # ---- index + pinky: zoom -----------------------------------------------
    def zoom(self, lm, held):
        if held < ZOOM_HOLD:
            return "ZOOM..."
        y = (lm[INDEX_MCP].y + lm[PINKY_MCP].y) / 2
        if self.zoom_from is None:
            self.zoom_from = y
        self.zoom_acc += (self.zoom_from - y) * ZOOM_SENSITIVITY     # hand up = zoom in
        self.zoom_from = y
        steps = int(self.zoom_acc)
        if not steps:
            return "ZOOM READY"
        self.zoom_acc -= steps
        self.mouse.keyDown("ctrl")
        try:
            self.mouse.scroll(steps)
        finally:
            self.mouse.keyUp("ctrl")     # never leave Ctrl stuck
        return "ZOOM IN" if steps > 0 else "ZOOM OUT"


class Calibration:
    """Guides the user through the poses and learns them. No mouse actions meanwhile."""
    # (class number, instruction)
    POSES = [(0, "Point: ONLY the index finger up"),
             (1, "Hold thumb + INDEX fingertips together"),
             (2, "Hold thumb + MIDDLE fingertips together"),
             (3, "Make a FIST"),
             (4, "Two fingers up: index + middle"),
             (6, "Open hand, all fingers up")]
    PREPARE, RECORD = 3.0, 2.5

    def __init__(self):
        self.step, self.began, self.taken = 0, None, 0
        self.shapes, self.labels = [], []

    def update(self, lm, now):
        """Returns the text to show, or None when finished. lm is None without a hand."""
        if self.began is None:
            self.began = now
        label, text = self.POSES[self.step]
        left = self.PREPARE - (now - self.began)
        title = f"{self.step + 1}/{len(self.POSES)}  {text}"
        if left > 0:
            return f"{title}   ...{math.ceil(left)}"
        if lm is not None:
            self.shapes.append(hand_shape(lm))
            self.labels.append(label)
            self.taken += 1
        if now - self.began > self.PREPARE + self.RECORD:
            if self.taken >= 12:
                self.step += 1
            self.began, self.taken = now, 0      # too few samples: the pose is repeated
            if self.step == len(self.POSES):
                return None
        return f"{title}   HOLD, tilt it slightly"


class HandPainter:
    """Places the drawn hand: while pointing, its index fingertip sits on the cursor."""

    def __init__(self, disp):
        self.disp = disp
        self.reset()

    def reset(self):
        self.anchor = self.prev = self.palm = None

    def points(self, lm, cursor, pointing):
        px = [(p.x * FRAME_W, p.y * FRAME_H) for p in lm]
        # Depth included, so that tilting the hand does not look like moving it away.
        palm = math.dist(*[(lm[i].x * FRAME_W, lm[i].y * FRAME_H, lm[i].z * FRAME_W)
                           for i in (WRIST, MIDDLE_MCP)]) or 1.0
        self.palm = palm if self.palm is None else self.palm + 0.2 * (palm - self.palm)
        size = HAND_SIZE * clamp((self.palm / HAND_NORMAL_PALM) ** HAND_DEPTH, 0.4, 2.5)
        s = size / self.palm
        base = px[INDEX_MCP]
        here = cam_to_screen(lm[INDEX_MCP].x, lm[INDEX_MCP].y, self.disp)
        if pointing and cursor is not None:
            tip = px[INDEX_TIP]
            self.anchor = (cursor[0] - (tip[0] - base[0]) * s, cursor[1] - (tip[1] - base[1]) * s)
        elif self.anchor is None:
            self.anchor = here
        else:
            self.anchor = (self.anchor[0] + here[0] - self.prev[0],
                           self.anchor[1] + here[1] - self.prev[1])
        self.prev = here
        return [(self.anchor[0] + (x - base[0]) * s, self.anchor[1] + (y - base[1]) * s)
                for x, y in px]


class Camera(threading.Thread):
    """Reads the camera continuously and keeps only the newest frame (no queue = no lag)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)
        self.cap.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open camera {CAMERA_INDEX}. Is another program using it?")
        self.cond = threading.Condition()
        self.frame = None
        self.running = True

    def run(self):
        while self.running:
            ok, frame = self.cap.read()
            if not ok:
                time.sleep(0.01)
                continue
            with self.cond:
                self.frame = frame
                self.cond.notify()
        self.cap.release()

    def latest(self):
        with self.cond:
            if self.frame is None:
                self.cond.wait(0.2)
            frame, self.frame = self.frame, None
            return frame


class Tracker(threading.Thread):
    """Hand tracking and mouse control, separate from drawing so neither slows the other."""

    def __init__(self, disp, camera):
        super().__init__(daemon=True)
        self.disp, self.camera = disp, camera
        self.running = True
        self.error = None
        self.log = (open(Path(__file__).resolve().with_name("hand_log.csv"), "w")
                    if "--record" in sys.argv else None)
        self.paused = False
        self.state = (None, "STARTING", 0.0)     # hand points, gesture, FPS

    def run(self):
        try:
            self.loop()
        except Exception as e:
            self.error = f"Tracking stopped: {type(e).__name__}: {e}"

    def loop(self):
        engine = GestureEngine(self.disp, pyautogui)
        painter = HandPainter(self.disp)
        self.engine = engine
        fps, prev, lost_since = 0.0, time.perf_counter(), None
        label, label_until = "", 0.0
        calibration = Calibration() if "--calibrate" in sys.argv else None
        with mp.solutions.hands.Hands(
                static_image_mode=False, max_num_hands=1, model_complexity=0,
                min_detection_confidence=MIN_DETECTION_CONF,
                min_tracking_confidence=MIN_TRACKING_CONF) as hands:
            while self.running:
                frame = self.camera.latest()
                if frame is None:
                    if time.perf_counter() - prev > 0.5:     # camera stalled
                        engine.release()
                    continue
                if self.paused:
                    engine.reset()
                    painter.reset()
                    if self.state[1] != "PAUSED":
                        self.state = (None, "PAUSED", 0.0)
                    continue
                if self.disp != engine.disp:            # display changed from the tray
                    engine.disp = painter.disp = self.disp
                    engine.reset()
                    painter.reset()
                now = time.perf_counter()
                fps += 0.1 * (1.0 / max(now - prev, 1e-6) - fps)
                prev = now
                rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                result = hands.process(rgb)

                if calibration:
                    found = result.multi_hand_landmarks
                    lm = found[0].landmark if found else None
                    text = calibration.update(lm, now)
                    if text is None:
                        np.savez(PROFILE, shapes=calibration.shapes, labels=calibration.labels)
                        use_profile()
                        calibration = None
                        engine.reset()
                        painter.reset()
                    else:
                        pts = painter.points(lm, None, False) if lm else None
                        self.state = (pts, text, fps)
                    continue

                if not result.multi_hand_landmarks:
                    # Ignore very short dropouts, so they do not cancel a click or scroll.
                    lost_since = lost_since or now
                    if now - lost_since > (0.35 if engine.held else 0.15):
                        engine.reset()
                        painter.reset()
                        self.state = (None, "NO HAND", fps)
                    continue
                lost_since = None
                lm = result.multi_hand_landmarks[0].landmark
                try:
                    gesture = engine.update(lm, now)
                except pyautogui.FailSafeException:     # real mouse in the corner
                    self.paused = True
                    print("Paused: the mouse is in the top-left corner.", flush=True)
                    continue
                if self.log:
                    self.log.write(f"{now:.4f},{gesture},{engine.fingers()}," + ",".join(
                        f"{v:.4f}" for p in lm for v in (p.x, p.y, p.z)) + "\n")
                pts = painter.points(lm, engine.cursor, gesture in ("MOVE", "DRAG"))
                if any(w in gesture for w in ("CLICK", "DROP", "SWIPE", "ZOOM IN", "ZOOM OUT")):
                    label, label_until = gesture, now + 0.4      # keep it readable
                shown = label if now < label_until else gesture
                self.state = (pts, f"{engine.fingers()}   {shown}", fps)


class Overlay(QtWidgets.QWidget):
    """Transparent, always-on-top, click-through window covering one display."""

    def __init__(self, disp):
        super().__init__()
        self.disp = disp
        self.pts, self.status, self.dirty = None, "", QtCore.QRect()
        self.near = 1.0              # drawn size compared with normal distance
        flags = (QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint
                 | QtCore.Qt.Tool | QtCore.Qt.WindowTransparentForInput)
        if OVERLAY_BYPASS_WM:
            flags |= QtCore.Qt.X11BypassWindowManagerHint
        self.setWindowFlags(flags)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
        self.setGeometry(disp.x, disp.y, disp.width, disp.height)

    def move_to(self, disp):
        self.disp = disp
        self.pts, self.dirty = None, QtCore.QRect()
        self.setGeometry(disp.x, disp.y, disp.width, disp.height)
        self.update()

    def set_state(self, pts, status):
        # Desktop -> window coordinates, using where the window really is.
        o = self.mapToGlobal(QtCore.QPoint(0, 0))
        self.pts = [QtCore.QPointF(x - o.x(), y - o.y()) for x, y in pts] if pts else None
        if pts:
            self.near = clamp(math.dist(pts[WRIST], pts[MIDDLE_MCP]) / HAND_SIZE, 0.4, 2.5)
        area = QtCore.QRect()
        if self.pts:
            area = QtGui.QPolygonF(self.pts).boundingRect().toAlignedRect().adjusted(-24, -24, 24, 24)
        # Repaint only what changed; repainting the full screen each frame is slow.
        self.update(area.united(self.dirty))
        self.dirty = area
        if status != self.status:
            self.status = status
            self.update(self.status_rect())

    def status_rect(self):
        return QtCore.QRect(self.width() // 2 - 330, 40, 660, 40)

    def paintEvent(self, _event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        if self.pts:
            k = self.near if HAND_DEPTH else 1.0
            p.setOpacity(clamp(0.25 + 0.75 * k, 0.45, 1.0))      # far away = fainter
            for color, width in ((QtGui.QColor(0, 0, 0, 120), 10), (QtGui.QColor(255, 255, 255, 230), 6)):
                p.setPen(QtGui.QPen(color, width * k, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
                for a, b in BONES:
                    p.drawLine(self.pts[a], self.pts[b])
            p.setPen(QtCore.Qt.NoPen)
            for i, pt in enumerate(self.pts):
                tip = i in TIP_IDS
                p.setBrush(QtGui.QColor(255, 60, 60) if i == INDEX_TIP
                           else QtGui.QColor(0, 200, 255) if tip else QtGui.QColor(255, 255, 255))
                r = (8 if tip else 5) * clamp(k, 0.5, 2.0)
                p.drawEllipse(pt, r, r)
            p.setOpacity(1.0)
        if OVERLAY_SHOW_STATUS and self.status:
            r = self.status_rect()
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(QtGui.QColor(0, 0, 0, 170))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QtGui.QColor(0, 255, 0))
            p.setFont(QtGui.QFont("Sans", 13))
            p.drawText(r, QtCore.Qt.AlignCenter, self.status)
        p.end()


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
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({"display": d.name}))
    except OSError as e:
        print(f"Could not save the display choice: {e}")


def choose_display(displays, ask_again=False):
    """The remembered display, else ask in the terminal, else the primary one."""
    if len(displays) == 1:
        return displays[0]
    default = next((i for i, d in enumerate(displays) if d.primary), 0)
    saved = read_json(STATE).get("display")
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


def single_instance():
    """Returns the lock file, or None if Hand Mouse already runs (it is then toggled)."""
    lock = open(LOCK, "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.seek(0)
        pid = lock.read().strip()
        if pid.isdigit():
            os.kill(int(pid), signal.SIGUSR1)
            print("Hand Mouse is already running: toggled pause.")
        lock.close()
        return None
    signal.signal(signal.SIGUSR1, signal.SIG_IGN)     # a second start during startup
    lock.seek(0)
    lock.truncate()
    lock.write(str(os.getpid()))
    lock.flush()
    return lock


def tray_icon(paused):
    """A small hand-coloured dot: green = working, grey = paused."""
    pix = QtGui.QPixmap(64, 64)
    pix.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pix)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0, 160), 4))
    p.setBrush(QtGui.QColor(150, 150, 150) if paused else QtGui.QColor(40, 200, 90))
    p.drawEllipse(6, 6, 52, 52)
    p.setPen(QtGui.QColor(255, 255, 255))
    p.setFont(QtGui.QFont("Sans", 24, QtGui.QFont.Bold))
    p.drawText(pix.rect(), QtCore.Qt.AlignCenter, "II" if paused else "H")
    p.end()
    return QtGui.QIcon(pix)


def make_tray(app, displays, tracker, overlay, toggle):
    tray = QtWidgets.QSystemTrayIcon(tray_icon(False), app)
    menu = QtWidgets.QMenu()
    pause = menu.addAction("Pause")
    pause.triggered.connect(lambda _=False: toggle())
    if len(displays) > 1:
        sub = menu.addMenu("Display")
        group = QtWidgets.QActionGroup(sub)

        def pick(d):
            tracker.disp = d
            remember_display(d)
            if overlay is not None:
                overlay.move_to(d)

        for d in displays:
            action = group.addAction(f"{d.name}  {d.width}x{d.height}")
            action.setCheckable(True)
            action.setChecked(d == tracker.disp)
            action.triggered.connect(lambda _=False, d=d: pick(d))
            sub.addAction(action)
    menu.addAction("Quit").triggered.connect(lambda _=False: app.quit())
    tray.setContextMenu(menu)
    tray.menu, tray.pause_action = menu, pause      # keep them alive
    tray.show()
    return tray


def fail(message):
    """Show a fatal error even when started from the app menu (no terminal)."""
    print(message, flush=True)
    if not (sys.stdout and sys.stdout.isatty()) and QtWidgets.QApplication.instance():
        QtWidgets.QMessageBox.critical(None, "Hand Mouse", message)
    sys.exit(1)


PROFILE = Path(__file__).resolve().with_name("hand_profile.npz")


def use_profile():
    """Load the user's calibration, if there is one."""
    global NET
    try:
        with np.load(PROFILE) as f:
            NET = personalize(BUILT_IN_NET, f["shapes"], f["labels"])
        print("Using your calibrated hand profile.", flush=True)
    except FileNotFoundError:
        print("Using built-in hand settings (optional: --calibrate).", flush=True)
    except Exception as e:
        print(f"Could not use {PROFILE.name} ({e}); using built-in settings.", flush=True)


def main():
    if not hasattr(mp, "solutions"):
        sys.exit("This mediapipe version is too new. Run: pip install mediapipe==0.10.15")
    lock = single_instance()
    if lock is None:
        return
    if "--toggle" in sys.argv:
        print("Hand Mouse was not running; starting it.")
    load_settings()
    displays = list_displays()
    disp = choose_display(displays, "--choose" in sys.argv)
    print(f"\nUsing {disp.name} ({disp.width}x{disp.height} at +{disp.x}+{disp.y})")

    app = QtWidgets.QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())

    overlay = None
    if OVERLAY_ENABLED:
        overlay = Overlay(disp)
        overlay.show()
        g = overlay.geometry()
        print(f"Overlay placed at +{g.x()}+{g.y()}, size {g.width()}x{g.height()}", flush=True)

    if "--calibrate" not in sys.argv:
        use_profile()
    try:
        camera = Camera()
    except RuntimeError as e:
        fail(str(e))
    tracker = Tracker(disp, camera)
    camera.start()
    tracker.start()
    tray = None

    def toggle():
        tracker.paused = not tracker.paused

    signal.signal(signal.SIGUSR1, lambda *_: toggle())
    if QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
        tray = make_tray(app, displays, tracker, overlay, toggle)
    else:
        print("No system tray found: use `run.sh --toggle` to pause.")
    print("Running. Press Ctrl+C here to quit.", flush=True)
    shown_paused = [False]

    last = [None]

    def refresh():
        if tray is not None and tracker.paused != shown_paused[0]:
            shown_paused[0] = tracker.paused
            tray.setIcon(tray_icon(tracker.paused))
            tray.pause_action.setText("Resume" if tracker.paused else "Pause")
        if tracker.error:
            timer.stop()
            app.exit(1)
        elif overlay is not None and tracker.state is not last[0]:
            last[0] = tracker.state
            pts, gesture, fps = last[0]
            overlay.set_state(pts, f"{gesture}   {fps:.0f} FPS")

    timer = QtCore.QTimer()
    timer.setTimerType(QtCore.Qt.PreciseTimer)
    timer.timeout.connect(refresh)
    timer.start(12)
    code = 1
    try:
        code = app.exec_()
    finally:
        tracker.running = False
        tracker.join(2)
        if getattr(tracker, "engine", None):
            tracker.engine.release()
        camera.running = False
        camera.join(2)
        if tracker.log:
            tracker.log.close()
            print("Saved hand_log.csv")
        print("Stopped.")
    if code and tracker.error:
        fail(tracker.error)


if __name__ == "__main__":
    main()
