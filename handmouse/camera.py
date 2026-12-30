"""Webcam capture."""

import threading
import time

import cv2

from . import config as cfg


class Camera(threading.Thread):
    """Reads the camera continuously and keeps only the newest frame (no queue = no lag)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.cap = cv2.VideoCapture(cfg.CAMERA_INDEX, cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.FRAME_W)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.FRAME_H)
        self.cap.set(cv2.CAP_PROP_FPS, cfg.CAMERA_FPS)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open camera {cfg.CAMERA_INDEX}. Is another program using it?")
        self.cond = threading.Condition()
        self.frame = None
        self.running = True

    def run(self):
        count, since = 0, None
        while self.running:
            ok, frame = self.cap.read()
            if not ok:
                time.sleep(0.01)
                continue
            if count is not None:             # measure once, over 3 seconds
                since = since or time.perf_counter()
                count += 1
                if time.perf_counter() - since >= 3.0:
                    print(f"Camera delivers {count / 3.0:.0f} frames per second "
                          f"(asked for {cfg.CAMERA_FPS}).", flush=True)
                    count = None
            with self.cond:
                self.frame = frame
                self.cond.notify()
        self.cap.release()

    def latest(self):
        with self.cond:
            if self.frame is None:
                self.cond.wait(0.2)
            frame, self.frame = self.frame, None
            return frame
