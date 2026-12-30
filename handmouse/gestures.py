"""Turns hand landmarks into mouse actions."""

import math
from collections import deque

from .landmarks import (FINGERS, INDEX_MCP, INDEX_TIP, MIDDLE_MCP, MIDDLE_TIP, PINKY_MCP,
                        cam_to_screen, clamp, finger_reach, pinch_gap)
from .pinch import Pinch
from .recognizer import pinch_certainty

from . import config as cfg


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
        stop = getattr(self.mouse, "stop", None)
        if stop:
            stop()                   # forget any cursor glide still under way
        self.dragging = False
        self.open = dict.fromkeys(FINGERS, False)
        self.cursor = None
        self.trail = deque()         # (time, x, y) recent cursor positions
        self.gaps = deque()          # (time, gap) recent thumb-index gap
        self.frozen = False
        self.left, self.right = Pinch(), Pinch()
        self.pose, self.pose_since = None, 0.0
        self.candidate, self.seen = None, 0.0    # a new pose waiting for confirmation
        self.zoom_from, self.zoom_acc = None, 0.0
        self.end_scroll()

    def end_scroll(self):
        self.two = deque()           # (time, x, y) of the two-finger midpoint
        self.scroll_from = None
        self.scrolling = False
        self.scroll_acc = 0.0

    def fingers(self):
        return "".join(n[0].upper() if self.open[n] else "-" for n in FINGERS)

    def update(self, lm, now, steady=None):
        """lm: the 21 hand points of this frame, used to recognise the gesture.
        steady: the same points with jitter removed, used for positions. Returns the name."""
        self.steady = steady if steady is not None else lm
        reach = {}
        for name, (joint, tip) in FINGERS.items():
            reach[name] = finger_reach(lm, joint, tip)
            if reach[name] > cfg.FINGER_OPEN_REACH:
                self.open[name] = True
            elif reach[name] < cfg.FINGER_CLOSED_REACH:
                self.open[name] = False
        pose = tuple(n for n in FINGERS if self.open[n])
        unclear = False
        if pose != self.pose:
            # A change must be seen in two frames in a row, so one badly tracked frame
            # does not interrupt a scroll or make the cursor jump.
            if self.pose is None or (pose == self.candidate and now - self.seen >= 0.03):
                self.pose, self.pose_since, self.candidate = pose, now, None
            else:
                if pose != self.candidate:
                    self.candidate, self.seen = pose, now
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
        lm, raw = self.steady, lm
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
            return self.point(raw, now)
        self.stop_pointing()
        if pose == ("index", "middle"):
            return self.two_fingers(lm, held, now)
        if pose == ("index", "pinky"):
            return self.zoom(lm, held)
        return "REST"

    # ---- thumb pinches: left, right and double click -----------------------
    def pinches(self, lm, reach, now):
        sure_i, sure_m = pinch_certainty(lm)
        if not any(self.open.values()) and reach["index"] < cfg.FIST_REACH:
            sure_i = 0.0             # everything folded tightly: a fist
        gap_i, gap_m = pinch_gap(lm, INDEX_TIP), pinch_gap(lm, MIDDLE_TIP)
        ring_pinky = self.open["ring"] or self.open["pinky"]
        left = self.left.update(now, sure_i, gap_i, reach["index"],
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
        right = None if zooming else self.right.update(now, sure_m, gap_m, reach["middle"],
                                                       False, gap_m < gap_i)
        if self.held or now - self.last_click < cfg.CLICK_COOLDOWN:
            return None
        if left == "down" and not self.right.down:
            if not self.frozen:
                self.rewind(now)
            return self.left_down(lm, now)
        if right == "down" and not self.left.down:
            if now - self.last_right < cfg.RIGHT_CLICK_COOLDOWN:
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
        near = math.dist(here, self.last_click_at) <= cfg.DOUBLE_CLICK_DISTANCE
        self.last_click_at = here
        name = "LEFT CLICK"
        if gap <= cfg.DOUBLE_CLICK_TIME and near:
            # Desktops only join clicks less than about 0.4 s apart. If the pinches were
            # slower than that, add the first click again right before this one.
            if gap >= 0.35:
                self.mouse.click()
            self.last_click = now - cfg.DOUBLE_CLICK_TIME    # a third pinch starts afresh
            name = "DOUBLE CLICK"
        self.mouse.mouseDown()
        self.held, self.dragging = True, False
        self.cursor = here
        self.down_at, self.down_cursor, self.down_hand = now, here, self.knuckle(self.steady)
        return name

    def mouse_position(self):
        where = getattr(self.mouse, "position", None)
        return tuple(where()) if where else self.last_click_at

    def knuckle(self, lm):
        """The index knuckle in screen pixels. It stays put while the fingers move."""
        d = self.disp
        return (lm[INDEX_MCP].x / (1.0 - cfg.MARGIN_LEFT - cfg.MARGIN_RIGHT) * d.width,
                lm[INDEX_MCP].y / (1.0 - cfg.MARGIN_TOP - cfg.MARGIN_BOTTOM) * d.height)

    def drag(self, lm, now):
        hand = self.knuckle(lm)
        if not self.dragging:
            if now - self.down_at < cfg.DRAG_DELAY or math.dist(hand, self.down_hand) < cfg.DRAG_START:
                return "PINCH"
            self.dragging, self.down_hand = True, hand     # start from here: no jump
        d = self.disp
        tx = clamp(self.down_cursor[0] + (hand[0] - self.down_hand[0]) * cfg.DRAG_SPEED,
                   d.x + 1, d.x + d.width - 2)
        ty = clamp(self.down_cursor[1] + (hand[1] - self.down_hand[1]) * cfg.DRAG_SPEED,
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
        if gap < max(g for _, g in self.gaps) - cfg.AIM_LOCK_DROP:
            if not self.frozen:      # thumb and index are closing: hold the aim
                self.frozen = True
                self.rewind(now)
            return "AIM LOCKED"
        self.frozen = False

        tip = self.steady[INDEX_TIP]
        tx, ty = cam_to_screen(tip.x, tip.y, self.disp)
        self.smooth_to(tx, ty)
        self.trail.append((now, *self.cursor))
        while now - self.trail[0][0] > 0.5:
            self.trail.popleft()
        return "MOVE"

    def smooth_to(self, tx, ty):
        """Jitter is already filtered out; only ignore tremor around a resting cursor."""
        if self.cursor is None or math.dist((tx, ty), self.cursor) > cfg.CURSOR_DEADZONE:
            self.cursor = (tx, ty)
        self.mouse.moveTo(round(self.cursor[0]), round(self.cursor[1]))

    def rewind(self, now):
        """Undo the small cursor drift caused by the fingers starting to move."""
        if not self.trail or now - self.trail[-1][0] > 0.3:
            return                   # the cursor was already resting
        for t, x, y in reversed(self.trail):
            if now - t >= cfg.AIM_REWIND:
                self.cursor = (x, y)
                self.mouse.moveTo(round(x), round(y))
                break
        self.trail.clear()

    # ---- index + middle: scroll and swipe ----------------------------------
    def two_fingers(self, lm, held, now):
        if held < cfg.TWO_FINGER_HOLD:
            return "SCROLL..."
        # Knuckles, not fingertips: folding the fingers must not scroll back.
        x = (lm[INDEX_MCP].x + lm[MIDDLE_MCP].x) / 2
        y = (lm[INDEX_MCP].y + lm[MIDDLE_MCP].y) / 2
        self.two.append((now, x, y))
        while now - self.two[0][0] > cfg.SWIPE_WINDOW:
            self.two.popleft()
        if self.scroll_from is None:
            self.scroll_from = (x, y)

        dx, dy = x - self.two[0][1], y - self.two[0][2]
        if not self.scrolling:
            if (cfg.SWIPE_ENABLED and abs(dx) >= cfg.SWIPE_MIN_DISTANCE and abs(dx) > 2 * abs(dy)
                    and now - self.last_swipe >= cfg.SWIPE_COOLDOWN):
                self.mouse.hotkey(*(cfg.SWIPE_RIGHT_KEYS if dx > 0 else cfg.SWIPE_LEFT_KEYS))
                self.last_swipe = now
                self.end_scroll()
                return "SWIPE RIGHT" if dx > 0 else "SWIPE LEFT"
            if abs(dy) >= cfg.SCROLL_START and abs(dy) > abs(dx):
                self.scrolling = True
                self.scroll_from = (x, y)
            return "SCROLL READY"

        self.scroll_acc += (self.scroll_from[1] - y) * cfg.SCROLL_SENSITIVITY  # direction set by the sign above
        self.scroll_from = (x, y)
        steps = int(self.scroll_acc)
        if steps:
            self.mouse.scroll(steps)
            self.scroll_acc -= steps
        return "SCROLL"

    # ---- index + pinky: zoom -----------------------------------------------
    def zoom(self, lm, held):
        if held < cfg.ZOOM_HOLD:
            return "ZOOM..."
        y = (lm[INDEX_MCP].y + lm[PINKY_MCP].y) / 2
        if self.zoom_from is None:
            self.zoom_from = y
        self.zoom_acc += (self.zoom_from - y) * cfg.ZOOM_SENSITIVITY     # hand up = zoom in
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
