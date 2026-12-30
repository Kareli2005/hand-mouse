"""The 21 hand points and the geometry computed from them."""

import math
from collections import namedtuple

from . import config as cfg


Point = namedtuple('Point', 'x y z')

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
        return math.sqrt(((lm[i].x - lm[0].x) * cfg.FRAME_W) ** 2
                         + ((lm[i].y - lm[0].y) * cfg.FRAME_H) ** 2
                         + ((lm[i].z - lm[0].z) * cfg.FRAME_W) ** 2)
    return d(tip) / (d(joint) or 1e-6)

def pinch_gap(lm, tip):
    """Distance thumb tip -> fingertip, divided by palm length."""
    def d(a, b):
        return math.hypot((lm[a].x - lm[b].x) * cfg.FRAME_W, (lm[a].y - lm[b].y) * cfg.FRAME_H)
    return d(THUMB_TIP, tip) / (d(WRIST, MIDDLE_MCP) or 1e-6)

def cam_to_screen(nx, ny, d):
    """Camera position (0..1) -> desktop pixel. The active box covers the whole display."""
    u = (nx - cfg.MARGIN_LEFT) / (1.0 - cfg.MARGIN_LEFT - cfg.MARGIN_RIGHT)
    v = (ny - cfg.MARGIN_TOP) / (1.0 - cfg.MARGIN_TOP - cfg.MARGIN_BOTTOM)
    # 1px inside the edge so the hand cannot trigger the FAILSAFE corner
    return (d.x + clamp(u * (d.width - 1), 1, d.width - 2),
            d.y + clamp(v * (d.height - 1), 1, d.height - 2))
