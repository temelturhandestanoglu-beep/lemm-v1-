"""Offline, post-interpolation research. No labels or reference midpoint used for detection."""
import numpy as np
from extreme_score import spread


def opaque_overlay(src, t, history):
    a = src[t]
    b = src[t-1]
    same = a == b
    if t < 2:
        return np.zeros_like(a, dtype=bool)
    for prev in src[max(0,t-4):t-1]:
        same &= a == prev
    moving = np.abs(a.astype('i2')-b) >= 8
    if moving.mean() < .06:
        return history & same
    # A stationary edge must be present in both real images. Only expand
    # through identical pixels, never across a moving edge or by extrapolation.
    mx = spread(np.where(same, a, 0), 1, np.maximum)
    mn = spread(np.where(same, a, 255), 1, np.minimum)
    found = spread(same, 1, np.minimum) & (mx.astype('i2')-mn >= 40)
    for _ in range(4):
        found = same & spread(found, 1, np.maximum)
    return found


def restore(inputs, generated, masks):
    out = generated.copy()
    for t, mask in enumerate(masks, 1):
        out[t-1, mask] = inputs[t, mask]
    return out
