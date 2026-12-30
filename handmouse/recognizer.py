"""The small built-in network that recognises pinches, plus calibration fitting."""

import base64

import numpy as np

from .landmarks import MIDDLE_MCP, WRIST

from . import config as cfg


def load_net(data):
    """Network weights: 40 inputs -> 24 -> 7 classes."""
    w = np.frombuffer(base64.b64decode(data), "<f2").astype(np.float32)
    a, b, c, d = np.split(w, np.cumsum([40 * 24, 24, 24 * 7]))
    return a.reshape(40, 24), b, c.reshape(24, 7), d

def hand_shape(lm):
    """21 points -> 40 numbers that do not depend on hand size, tilt, or left/right."""
    z = np.array([complex(p.x * cfg.FRAME_W, p.y * cfg.FRAME_H) for p in lm])
    z = z - z[WRIST]
    z = z / (z[MIDDLE_MCP] or 1.0)
    if z[5].imag < z[17].imag:
        z = z.conj()
    return np.r_[z.real[1:], z.imag[1:]]

def class_probs(x, net):
    a, b, c, d = net
    out = np.maximum(x @ a + b, 0) @ c + d
    p = np.exp(out - out.max(-1, keepdims=True))
    return p / p.sum(-1, keepdims=True)

def pinch_certainty(lm):
    """Returns (thumb+index, thumb+middle) certainty, each 0..1."""
    x = hand_shape(lm)
    p = class_probs(x, BUILT_IN_NET)
    if NET is not BUILT_IN_NET:
        # Calibration helps, but cannot overrule: either opinion alone can reach 0.75.
        p = np.minimum((p + class_probs(x, NET)) * 0.75, 1.0)
    return float(p[1]), float(p[2])

def personalize(net, shapes, labels, steps=400):
    """Adjust the last network layer to the user's own calibration poses."""
    a, b, c, d = (w.copy() for w in net)
    rng = np.random.default_rng(0)
    shapes, labels = np.asarray(shapes, np.float32), np.asarray(labels)
    x, y = [], []
    for k in np.unique(labels):                  # same amount of every pose, plus variation
        own = shapes[labels == k][rng.integers((labels == k).sum(), size=300)]
        z = (own[:, :20] + 1j * own[:, 20:]) * np.exp(1j * rng.normal(0, 0.1, (300, 1)))
        z = z.real * rng.normal(1, 0.06, (300, 1)) + 1j * z.imag * rng.normal(1, 0.06, (300, 1))
        x.append(np.c_[z.real, z.imag] + rng.normal(0, 0.02, own.shape))
        y.append(np.full(300, k))
    x, y = np.concatenate(x), np.eye(7)[np.concatenate(y)]
    h = np.maximum(x @ a + b, 0)
    c0, d0, mc, md, vc, vd = c.copy(), d.copy(), 0, 0, 0, 0
    for t in range(1, steps + 1):                # Adam, staying close to the built-in weights
        out = h @ c + d
        p = np.exp(out - out.max(1, keepdims=True))
        e = (p / p.sum(1, keepdims=True) - y) / len(x)
        gc, gd = h.T @ e + 2e-4 * (c - c0), e.sum(0) + 2e-4 * (d - d0)
        mc, md = 0.9 * mc + 0.1 * gc, 0.9 * md + 0.1 * gd
        vc, vd = 0.99 * vc + 0.01 * gc ** 2, 0.99 * vd + 0.01 * gd ** 2
        f, g = 1 - 0.9 ** t, 1 - 0.99 ** t
        c = c - 0.02 * (mc / f) / (np.sqrt(vc / g) + 1e-8)
        d = d - 0.02 * (md / f) / (np.sqrt(vd / g) + 1e-8)
    return a, b, c, d

NET = BUILT_IN_NET = load_net(
    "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")

PROFILE = cfg.ROOT / "hand_profile.npz"

def use_profile():
    """Load the user's calibration, if there is one."""
    global NET
    try:
        with np.load(PROFILE) as f:
            NET = personalize(BUILT_IN_NET, f["shapes"], f["labels"])
        print("Using your calibrated hand profile.", flush=True)
    except FileNotFoundError:
        print("Using built-in hand settings (optional: --calibrate).", flush=True)
    except Exception as e:
        print(f"Could not use {PROFILE.name} ({e}); using built-in settings.", flush=True)
