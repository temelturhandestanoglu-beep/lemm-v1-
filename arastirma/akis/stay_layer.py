"""Research only, numpy: what stays put on the screen while the picture behind it moves, found from the game's own frames.

marked(): the stay mask (half-size, MFG Unlocker's, MIT) says where, the pixel itself says whether: one that hardly changed
since the frame before is the thing itself, one that did shows the ground through it or beside it.

The product's "Restore opaque HUD" layer (LEMMY_HUD213) asks for the very same colour in two to four frames. A crosshair
or a letter is drawn a little transparent and smoothed at its rim, so none of its pixels passes. found() is the same rule
with a tolerance, on the frame before NR: a pixel that changed by no more than `near` steps since the frame before, twice
in a row, near a place of contrast that did the same - while at least 6 % of the picture changes."""
import cv2
import numpy as np


def found(pictures, near, need=2, contrast=40, grow=4):
    age = np.zeros(pictures[0].shape[:2], 'u1')
    out = [np.zeros(age.shape, 'f4')]
    luma = lambda p: (54*p[..., 0].astype('i4')+183*p[..., 1]+19*p[..., 2]) >> 8
    keep = np.zeros(age.shape, bool)
    for t in range(1, len(pictures)):
        change = cv2.absdiff(pictures[t], pictures[t-1]).max(-1)
        age = np.where(change <= near, np.minimum(age+1, 4), 0).astype('u1')
        still = age >= need
        if (change >= 8).mean() >= .06:
            y = luma(pictures[t]).astype('u1')
            box = np.ones((3, 3), 'u1')
            seed = (cv2.dilate(y, box).astype('i2')-cv2.erode(y, box) >= contrast) & (cv2.erode(still.astype('u1'), box) > 0)
            for _ in range(grow):
                seed = (cv2.dilate(seed.astype('u1'), box) > 0) & still
            keep = seed
        else:
            keep = keep & still
        out.append(keep.astype('f4'))
    return out


def marked(pictures, marks, near, far=None):
    """near: at most this many steps of change count as standing still; with far the share falls from one to none between."""
    out = [np.zeros(pictures[0].shape[:2], 'f4')]
    for t in range(1, len(pictures)):
        change = cv2.absdiff(pictures[t], pictures[t-1]).max(-1).astype('f4')
        on = np.repeat(np.repeat(marks[t] >= 128, 2, 0), 2, 1)
        share = (change <= near).astype('f4') if far is None else np.clip((far-change)/(far-near), 0, 1)
        out.append(np.where(on, share, 0).astype('f4'))
    return out
