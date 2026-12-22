"""Screen-only experiment for Claude Sade 41f5f013. Requires numpy, cv2 and original sade.py.
Copy beside the pinned sade.py. SadeRenk().kare(x,mv,ag) uses 0..255 float RGB.
Only the final screen can change. The returned screen must never be fed to ag.
"""

import numpy as np
import cv2

FROZEN = "c_scale"
LW = np.array([0.2126, 0.7152, 0.0722], np.float32)
MODES = ("fill", "keep", "scale")
RULES = ("a", "b", "c", "d")


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def light_signals(x, prev, mv, prev_mv, T, slots):
    """Inputs are current and prior RGB, causal velocities, trust and prior Sade slots.
    No access to depth, disocclusion labels, references, game names or future frames.
    """
    h, w = x.shape[:2]
    yy, xx = np.indices((h, w), dtype="f")
    mx, my = xx + mv[..., 0], yy + mv[..., 1]
    valid = (mx >= -0.5) & (mx <= w - 0.5) & (my >= -0.5) & (my <= h - 0.5)

    def sample(a, mode=cv2.INTER_LINEAR, border=cv2.BORDER_REPLICATE):
        return cv2.remap(a, mx, my, mode, borderMode=border, borderValue=0)

    # Exactly the same stationary/HUD blend as Sade before its confidence pyramid.
    now, old = x / 255.0, prev / 255.0
    y = now @ LW
    p = old @ LW
    ly, lp = cv2.blur(y, (3, 3)), cv2.blur(p, (3, 3))
    still = smooth(0.0, 0.03, np.abs(ly - sample(lp)) - np.abs(ly - lp))[..., None]
    moved = []
    for slot in slots:
        m = sample(slot, border=cv2.BORDER_CONSTANT)
        moved.append(m + (slot - m) * still)
    # Compare to last frame's velocity at the previous position, not the
    # current frame's velocity at a second point on the newly visible surface.
    speed = np.hypot(mv[..., 0], mv[..., 1])
    v = sample(prev_mv, cv2.INTER_NEAREST) - mv
    discontinuity = smooth(
        0.5 + 0.05 * speed, 2 + 0.15 * speed, np.hypot(v[..., 0], v[..., 1])
    )
    q = sample(old)
    z = q @ LW
    box = lambda a: cv2.blur(a, (5, 5))
    u, v = box(y), box(z)
    sy = np.sqrt(np.maximum(box(y * y) - u * u, 0))
    sz = np.sqrt(np.maximum(box(z * z) - v * v, 0))
    corr = (box(y * z) - u * v) / np.maximum(sy * sz, 1e-7)
    texture = smooth(0.45, 0.88, corr)
    # Very flat patches have no stable correlation denominator. Require
    # low texture on both sides AND locally coherent RGB differences.
    delta = now - q
    scatter = np.sqrt(np.maximum(box(delta * delta) - box(delta) ** 2, 0).max(-1))
    flat = (1 - smooth(0.006, 0.025, np.maximum(sy, sz))) * (
        1 - smooth(0.007, 0.025, scatter)
    )
    structure = np.maximum(texture, flat)
    changed = smooth(6 / 255.0, 22 / 255.0, np.max(np.abs(delta), axis=-1))
    stable = valid * (1 - discontinuity)
    light = stable * changed * structure
    opened = (1 - stable) + stable * changed * (1 - structure)
    # Bounded multiplicative illumination change. Both maps are causal estimates.
    ratio = np.clip((u + 8 / 255.0) / (v + 8 / 255.0), 0.5, 2.0)
    return moved, light.astype("f"), opened.astype("f"), ratio.astype("f")


def correction(delta, trust, rule, axis):
    """Return the signed final term only, without changing the two Sade slots."""
    w = (1 - trust)[..., None]
    if rule == "a":
        return w * 0.6 * delta
    common = (delta @ LW)[..., None]
    if rule == "b":
        return w * 0.6 * common
    if rule == "c":
        return w * (0.6 * common + 0.3 * (delta - common))
    if rule != "d":
        raise ValueError("unknown chroma rule")
    # axis is (1-T) times the neighbour fill, without the transported centre.
    # Bound just the chromatic increment, preserving the .6 luminance term.
    chroma = axis - (axis @ LW)[..., None]
    wanted = w * 0.6 * (delta - common)
    dot = lambda u, v: np.sum(u * v, axis=-1, keepdims=True)
    factor = np.clip(dot(wanted, chroma) / np.maximum(dot(chroma, chroma), 1e-6), 0, 1)
    return w * 0.6 * common + factor * chroma


def components(x, prev, mv, prev_mv, slots, prepared, T, fresh, j):
    moved, light, opened, ratio = light_signals(x, prev, mv, prev_mv, T, slots)
    axis = prepared[1 - j] - T[..., None] * moved[1 - j]
    return x, fresh, T, prepared, moved, light, opened, ratio, axis, j


def render(parts, rule, mode):
    x, f, T, prepared, moved, light, opened, ratio, axis, j = parts
    if mode == "fill":
        shown = prepared
    elif mode in ("keep", "scale"):
        # Only a display-side reconstruction. Original pyramid values still
        # go to the second pass and to self.y, including on lighting events.
        gain = light * (1 - T) * (ratio - 1) if mode == "scale" else np.zeros_like(T)
        shown = [
            m + opened[..., None] * (v - m) + gain[..., None] * m
            for v, m in zip(prepared, moved)
        ]
    else:
        raise ValueError("unknown screen rule")
    proposed = x + f + shown[1 - j] + correction(f - shown[j], T, rule, axis)
    original = x + f + prepared[1 - j]
    return np.clip(np.where((T == 1)[..., None], original, proposed), 0, 255)


class SadeRenk:
    """Experimental only. Same call order and units as Sade. Reset by creating a new instance."""

    def __init__(self, mod=None, variant=None):
        if mod is None:
            import sade as mod
        self.mod = mod
        self.rule, self.mode = (variant or FROZEN).split("_")
        if self.rule not in RULES or self.mode not in MODES:
            raise ValueError("variant")
        self.t = 0
        self.x = self.mv = self.y = None
        self.light = self.reveal = None

    def kare(self, x, mv, ag):
        x = np.asarray(x, np.float32)
        mv = np.asarray(mv, np.float32)
        if self.t == 0:
            A = ag(x, 1) - x
            g = np.clip(x + A, 0, 255)
            B = ag(g, 2) - g
            self.y = [A, B]
            o = np.clip(x + A + B, 0, 255)
            self.light = self.reveal = np.zeros(x.shape[:2], "f")
        else:
            slots = self.y
            (A, B), T = self.mod.hazirla(x, self.x, mv, self.mv, slots)
            j = self.t % 2
            if j == 0:
                f = ag(x, 1) - x
                self.y = [f, B]
            else:
                g = np.clip(x + A, 0, 255)
                f = ag(g, 2) - g
                self.y = [A, f]
            terms = components(x, self.x, mv, self.mv, slots, (A, B), T, f, j)
            self.light = terms[5] * (1 - T)
            self.reveal = terms[6] * (1 - T)
            o = render(terms, self.rule, self.mode)
        self.x, self.mv, self.t = x, mv, self.t + 1
        return o
