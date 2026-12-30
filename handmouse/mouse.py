"""The real mouse. Cursor moves glide at MOTION_HZ, much faster than the camera delivers."""

import math
import threading
import time

import pyautogui

from . import config as cfg

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0


class SmoothMouse:
    """Looks like pyautogui to the gesture engine."""

    def __init__(self, backend=pyautogui):
        self.backend = backend
        self.lock = threading.RLock()        # one thread at a time talks to X
        self.target = self.wanted = self.pos = None
        self.tripped = False                 # the glide thread hit the failsafe corner
        self.running = False
        self.thread = None

    # ---- glide thread -------------------------------------------------------
    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def close(self):
        self.running = False
        if self.thread:
            self.thread.join(1)

    def _run(self):
        prev = time.perf_counter()
        while self.running:
            time.sleep(1.0 / cfg.MOTION_HZ)
            now = time.perf_counter()
            self.step(now - prev)
            prev = now

    def step(self, dt):
        """One small movement towards the target."""
        with self.lock:
            if self.target is None:
                return
            k = 1.0 - math.exp(-dt / max(cfg.MOTION_SMOOTHING, 1e-3))
            x = self.pos[0] + (self.target[0] - self.pos[0]) * k
            y = self.pos[1] + (self.target[1] - self.pos[1]) * k
            if math.dist((x, y), self.target) < 0.7:
                (x, y), self.target = self.target, None
            self.pos = (x, y)
            try:
                self.backend.moveTo(round(x), round(y))
            except pyautogui.FailSafeException:
                self.tripped, self.target, self.wanted = True, None, None

    # ---- what the gesture engine uses ---------------------------------------
    @property
    def FAILSAFE(self):
        return self.backend.FAILSAFE

    @FAILSAFE.setter
    def FAILSAFE(self, value):
        self.backend.FAILSAFE = value

    def _check_corner(self):
        points = getattr(self.backend, "FAILSAFE_POINTS", [(0, 0)])
        if self.tripped or (self.backend.FAILSAFE and tuple(self.backend.position()) in
                            [tuple(p) for p in points]):
            self.tripped = False
            self.stop()
            raise pyautogui.FailSafeException("mouse in the failsafe corner")

    def moveTo(self, x, y):
        with self.lock:
            self._check_corner()
            if (x, y) == self.wanted:
                return              # hand is still: leave the real mouse free
            if self.target is None:
                self.pos = tuple(self.backend.position())    # it may have been moved
            self.target = self.wanted = (x, y)

    def stop(self):
        with self.lock:
            self.target = self.wanted = None

    def flush(self):
        """Arrive now, so that a click lands exactly where it was aimed."""
        with self.lock:
            if self.target is not None:
                target, self.target = self.target, None
                self.pos = target
                self.backend.moveTo(round(target[0]), round(target[1]))

    def position(self):
        with self.lock:
            return self.target or tuple(self.backend.position())

    def _do(self, name, *args, **kwargs):
        with self.lock:
            self.flush()
            getattr(self.backend, name)(*args, **kwargs)

    def click(self, **kwargs):
        self._do("click", **kwargs)

    def mouseDown(self):
        self._do("mouseDown")

    def mouseUp(self):
        self._do("mouseUp")
        self.wanted = None

    def scroll(self, steps):
        self._do("scroll", steps)

    def hotkey(self, *keys):
        self._do("hotkey", *keys)

    def keyDown(self, key):
        self._do("keyDown", key)

    def keyUp(self, key):
        self._do("keyUp", key)
