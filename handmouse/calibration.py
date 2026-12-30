"""Guided calibration poses."""

import math

from .recognizer import hand_shape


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
