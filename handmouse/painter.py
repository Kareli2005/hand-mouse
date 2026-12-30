"""Where the drawn hand goes on the display."""

import math

from .landmarks import (INDEX_MCP, INDEX_TIP, MIDDLE_MCP, WRIST, cam_to_screen, clamp)

from . import config as cfg


class HandPainter:
    """Places the drawn hand: while pointing, its index fingertip sits on the cursor."""

    def __init__(self, disp):
        self.disp = disp
        self.reset()

    def reset(self):
        self.anchor = self.prev = self.palm = None

    def points(self, lm, cursor, pointing):
        px = [(p.x * cfg.FRAME_W, p.y * cfg.FRAME_H) for p in lm]
        # Depth included, so that tilting the hand does not look like moving it away.
        palm = math.dist(*[(lm[i].x * cfg.FRAME_W, lm[i].y * cfg.FRAME_H, lm[i].z * cfg.FRAME_W)
                           for i in (WRIST, MIDDLE_MCP)]) or 1.0
        self.palm = palm if self.palm is None else self.palm + 0.2 * (palm - self.palm)
        size = cfg.HAND_SIZE * clamp((self.palm / cfg.HAND_NORMAL_PALM) ** cfg.HAND_DEPTH, 0.4, 2.5)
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
