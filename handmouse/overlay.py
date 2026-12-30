"""The transparent click-through window that shows the hand."""

import math

from PyQt5 import QtCore, QtGui, QtWidgets

from .landmarks import BONES, INDEX_TIP, MIDDLE_MCP, TIP_IDS, WRIST, clamp

from . import config as cfg


class Overlay(QtWidgets.QWidget):
    """Transparent, always-on-top, click-through window covering one display."""

    def __init__(self, disp):
        super().__init__()
        self.disp = disp
        self.pts, self.status, self.dirty = None, "", QtCore.QRect()
        self.goal = self.shown = None
        self.near = 1.0              # drawn size compared with normal distance
        flags = (QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint
                 | QtCore.Qt.Tool | QtCore.Qt.WindowTransparentForInput)
        if cfg.OVERLAY_BYPASS_WM:
            flags |= QtCore.Qt.X11BypassWindowManagerHint
        self.setWindowFlags(flags)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
        self.setGeometry(disp.x, disp.y, disp.width, disp.height)

    def move_to(self, disp):
        self.disp = disp
        self.pts, self.dirty = None, QtCore.QRect()
        self.goal = self.shown = None
        self.setGeometry(disp.x, disp.y, disp.width, disp.height)
        self.update()

    def set_state(self, pts, status):
        """The newest hand from the tracker. tick() moves the drawing towards it."""
        # Desktop -> window coordinates, using where the window really is.
        o = self.mapToGlobal(QtCore.QPoint(0, 0))
        self.goal = [(x - o.x(), y - o.y()) for x, y in pts] if pts else None
        if not pts:
            self.shown = None
        if status != self.status:
            self.status = status
            self.update(self.status_rect())

    def tick(self, dt):
        """Called RENDER_FPS times a second."""
        if self.goal is None:
            if not self.dirty.isEmpty():
                self.pts = None
                self.update(self.dirty)
                self.dirty = QtCore.QRect()
            return
        if self.shown is None:
            self.shown = self.goal
        else:
            k = 1.0 - math.exp(-dt / max(cfg.MOTION_SMOOTHING, 1e-3))
            new = [(x + (gx - x) * k, y + (gy - y) * k)
                   for (x, y), (gx, gy) in zip(self.shown, self.goal)]
            if max(math.dist(a, b) for a, b in zip(new, self.shown)) < 0.1:
                return                           # resting: nothing to repaint
            self.shown = new
        self.pts = [QtCore.QPointF(x, y) for x, y in self.shown]
        self.near = clamp(math.dist(self.shown[WRIST], self.shown[MIDDLE_MCP]) / cfg.HAND_SIZE, 0.4, 2.5)
        area = QtGui.QPolygonF(self.pts).boundingRect().toAlignedRect().adjusted(-24, -24, 24, 24)
        # Repaint only what changed; repainting the full screen each frame is slow.
        self.update(area.united(self.dirty))
        self.dirty = area

    def status_rect(self):
        return QtCore.QRect(self.width() // 2 - 330, 40, 660, 40)

    def paintEvent(self, _event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        if self.pts:
            k = self.near if cfg.HAND_DEPTH else 1.0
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
        if cfg.OVERLAY_SHOW_STATUS and self.status:
            r = self.status_rect()
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(QtGui.QColor(0, 0, 0, 170))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QtGui.QColor(0, 255, 0))
            p.setFont(QtGui.QFont("Sans", 13))
            p.drawText(r, QtCore.Qt.AlignCenter, self.status)
        p.end()
