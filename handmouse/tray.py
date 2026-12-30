"""Tray icon and its menu."""

from PyQt5 import QtCore, QtGui, QtWidgets

from .displays import remember_display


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
