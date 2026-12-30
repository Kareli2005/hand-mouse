"""State of one thumb pinch."""



from . import config as cfg


class Pinch:
    """Watches one thumb pinch. update() returns "down", "up" or None."""

    def __init__(self):
        self.armed = False       # True once the hand was seen without this pinch
        self.apart = False       # True once the fingertips were far apart
        self.last = None         # (time, finger reach) when the fingers were first seen together
        self.down = False
        self.least = 9.0         # smallest gap during this pinch
        self.open_frames = 0
        self.opened_at = 0.0

    def update(self, now, sure, gap, reach, others_open, nearest, patience=2):
        """sure: recogniser certainty; nearest: this fingertip is the one nearest the thumb."""
        if gap > cfg.PINCH_MAX_GAP or sure < cfg.PINCH_RELEASE:
            self.apart = True
        close = gap < cfg.TOUCH_GAP and nearest
        looks_like = sure > cfg.PINCH_SURE and gap < cfg.PINCH_MAX_GAP
        if others_open:
            # Contact counts by itself. A pinch that is only recognised by its look needs
            # wide-open fingers first, or half-open fingers between taps would click again.
            touching = (close and (reach > cfg.FIST_REACH or sure > cfg.PINCH_FOLDED_SURE)
                        or looks_like and self.apart)
        else:
            touching = close and sure > cfg.PINCH_FOLDED_SURE or looks_like

        if self.down:
            self.least = min(self.least, gap)
            opened = gap > max(self.least + cfg.TOUCH_REOPEN, cfg.TOUCH_GAP) or (
                not others_open and reach < cfg.FIST_REACH and sure < cfg.PINCH_RELEASE)
            # Several frames and enough time, so a badly tracked frame does not drop a drag.
            if opened and not self.open_frames:
                self.opened_at = now
            self.open_frames = self.open_frames + 1 if opened else 0
            if self.open_frames < patience or now - self.opened_at < 0.03 * (patience - 1):
                return None
            self.armed, self.last, self.down = True, None, False
            return "up"
        if not touching:
            self.last = None
            if gap > cfg.TOUCH_GAP or sure < cfg.PINCH_RELEASE:
                self.armed = True
            return None
        if not self.armed:
            return None
        if self.last is None:
            self.last = (now, reach)
        if now - self.last[0] < 0.03:          # together for too short a time to judge
            return None
        if abs(reach - self.last[1]) >= cfg.PINCH_STEADY:
            self.last = (now, reach)           # still moving: start again
            return None
        self.armed, self.last, self.down, self.least = False, None, True, gap
        self.apart, self.open_frames = False, 0
        return "down"
