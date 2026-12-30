"""The tracking thread: camera frame in, mouse actions and drawn hand out."""

import sys
import threading
import time

import cv2
import mediapipe as mp
import numpy as np
import pyautogui

from . import recognizer
from .calibration import Calibration
from .filters import OneEuro
from .gestures import GestureEngine
from .landmarks import Point
from .mouse import SmoothMouse
from .painter import HandPainter

from . import config as cfg


class Tracker(threading.Thread):
    """Hand tracking and mouse control, separate from drawing so neither slows the other."""

    def __init__(self, disp, camera):
        super().__init__(daemon=True)
        self.disp, self.camera = disp, camera
        self.running = True
        self.error = None
        self.log = (open(cfg.ROOT / "hand_log.csv", "w")
                    if "--record" in sys.argv else None)
        self.paused = False
        self.state = (None, "STARTING", 0.0)     # hand points, gesture, FPS

    def run(self):
        try:
            self.loop()
        except Exception as e:
            self.error = f"Tracking stopped: {type(e).__name__}: {e}"

    def loop(self):
        mouse = SmoothMouse()
        mouse.start()
        engine = GestureEngine(self.disp, mouse)
        jitter = OneEuro(cfg.STEADY_CUTOFF, cfg.STEADY_BETA)
        painter = HandPainter(self.disp)
        self.engine = engine
        fps, prev, lost_since = 0.0, time.perf_counter(), None
        was_lost = True
        label, label_until = "", 0.0
        self.mouse = mouse
        calibration = Calibration() if "--calibrate" in sys.argv else None
        with mp.solutions.hands.Hands(
                static_image_mode=False, max_num_hands=1, model_complexity=0,
                min_detection_confidence=cfg.MIN_DETECTION_CONF,
                min_tracking_confidence=cfg.MIN_TRACKING_CONF) as hands:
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
                        np.savez(recognizer.PROFILE, shapes=calibration.shapes, labels=calibration.labels)
                        recognizer.use_profile()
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
                        was_lost = True
                        self.state = (None, "NO HAND", fps)
                    continue
                lost_since = None
                lm = result.multi_hand_landmarks[0].landmark
                if was_lost:
                    jitter.reset()
                    was_lost = False
                smooth = jitter([(p.x, p.y, p.z) for p in lm], now)
                steady = [Point(*p) for p in smooth.tolist()]
                try:
                    gesture = engine.update(lm, now, steady)
                except pyautogui.FailSafeException:     # real mouse in the corner
                    self.paused = True
                    print("Paused: the mouse is in the top-left corner.", flush=True)
                    continue
                if self.log:
                    self.log.write(f"{now:.4f},{gesture},{engine.fingers()}," + ",".join(
                        f"{v:.4f}" for p in lm for v in (p.x, p.y, p.z)) + "\n")
                pts = painter.points(steady, engine.cursor, gesture in ("MOVE", "DRAG"))
                if any(w in gesture for w in ("CLICK", "DROP", "SWIPE", "ZOOM IN", "ZOOM OUT")):
                    label, label_until = gesture, now + 0.4      # keep it readable
                shown = label if now < label_until else gesture
                self.state = (pts, f"{engine.fingers()}   {shown}", fps)
