"""All settings. Override them in ~/.config/hand-mouse/settings.json."""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent     # the project folder

# ============================================================================
# CONFIGURATION - tune everything here
# ============================================================================
# --- Camera ---
CAMERA_INDEX = 0
FRAME_W, FRAME_H = 640, 480
CAMERA_FPS = 60                  # asked for; many webcams only deliver 30

# --- Active box: the part of the camera picture that maps to the WHOLE display.
# The bottom margin is large on purpose: your palm is below your fingertip, so
# without it the hand leaves the picture before the cursor reaches the bottom.
MARGIN_LEFT = 0.20
MARGIN_RIGHT = 0.20
MARGIN_TOP = 0.12
MARGIN_BOTTOM = 0.40

# --- Stability and smoothness ---
STEADY_CUTOFF = 1.0              # hand-jitter filter: lower = steadier, but slower to follow
STEADY_BETA = 10.0               # higher = less filtering (less lag) while the hand moves fast
CURSOR_DEADZONE = 3              # cursor ignores movements smaller than this (pixels)
MOTION_SMOOTHING = 0.030         # glide time of cursor and drawn hand, seconds; 0 = none
MOTION_HZ = 120                  # cursor updates per second
RENDER_FPS = 60                  # overlay redraws per second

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
