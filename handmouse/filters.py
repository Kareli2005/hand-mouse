"""Jitter removal. The One Euro filter smooths hard when still and hardly at all when moving."""

import numpy as np


class OneEuro:
    """Works on a number or a whole array of points (each value is filtered on its own)."""

    def __init__(self, min_cutoff, beta, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.reset()

    def reset(self):
        self.value = self.speed = self.time = None

    @staticmethod
    def _alpha(cutoff, dt):
        return 1.0 / (1.0 + 1.0 / (2.0 * np.pi * cutoff * dt))

    def __call__(self, x, now):
        x = np.asarray(x, float)
        if self.value is None:
            self.value, self.speed, self.time = x, np.zeros_like(x), now
            return x
        dt = max(now - self.time, 1e-3)
        self.time = now
        a = self._alpha(self.d_cutoff, dt)
        self.speed = a * (x - self.value) / dt + (1 - a) * self.speed
        a = self._alpha(self.min_cutoff + self.beta * np.abs(self.speed), dt)
        self.value = a * x + (1 - a) * self.value
        return self.value
