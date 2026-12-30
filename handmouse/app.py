"""Startup and shutdown."""

import faulthandler
import signal
import sys
import time

import mediapipe as mp
from PyQt5 import QtCore, QtWidgets

from . import recognizer
from .camera import Camera
from .displays import choose_display, list_displays
from .instance import single_instance
from .overlay import Overlay
from .tracker import Tracker
from .tray import make_tray, tray_icon

from . import config as cfg


faulthandler.enable()            # if native code crashes, print the exact line

def fail(message):
    """Show a fatal error even when started from the app menu (no terminal)."""
    print(message, flush=True)
    if not (sys.stdout and sys.stdout.isatty()) and QtWidgets.QApplication.instance():
        QtWidgets.QMessageBox.critical(None, "Hand Mouse", message)
    sys.exit(1)

def main():
    if not hasattr(mp, "solutions"):
        sys.exit("This mediapipe version is too new. Run: pip install mediapipe==0.10.15")
    lock = single_instance()
    if lock is None:
        return
    if "--toggle" in sys.argv:
        print("Hand Mouse was not running; starting it.")
    cfg.load_settings()
    displays = list_displays()
    disp = choose_display(displays, "--choose" in sys.argv)
    print(f"\nUsing {disp.name} ({disp.width}x{disp.height} at +{disp.x}+{disp.y})")

    app = QtWidgets.QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())

    overlay = None
    if cfg.OVERLAY_ENABLED:
        overlay = Overlay(disp)
        overlay.show()
        g = overlay.geometry()
        print(f"Overlay placed at +{g.x()}+{g.y()}, size {g.width()}x{g.height()}", flush=True)

    if "--calibrate" not in sys.argv:
        recognizer.use_profile()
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
    ticked = [time.perf_counter()]

    def refresh():
        if tray is not None and tracker.paused != shown_paused[0]:
            shown_paused[0] = tracker.paused
            tray.setIcon(tray_icon(tracker.paused))
            tray.pause_action.setText("Resume" if tracker.paused else "Pause")
        if tracker.error:
            timer.stop()
            app.exit(1)
        elif overlay is not None:
            if tracker.state is not last[0]:
                last[0] = tracker.state
                pts, gesture, fps = last[0]
                overlay.set_state(pts, f"{gesture}   {fps:.0f} FPS")
            now = time.perf_counter()
            overlay.tick(min(now - ticked[0], 0.1))
            ticked[0] = now

    timer = QtCore.QTimer()
    timer.setTimerType(QtCore.Qt.PreciseTimer)
    timer.timeout.connect(refresh)
    timer.start(max(1, round(1000 / cfg.RENDER_FPS)))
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
        if getattr(tracker, "mouse", None):
            tracker.mouse.close()
        if tracker.log:
            tracker.log.close()
            print("Saved hand_log.csv")
        print("Stopped.")
    if code and tracker.error:
        fail(tracker.error)
