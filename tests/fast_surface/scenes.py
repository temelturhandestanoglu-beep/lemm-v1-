import numpy as np
H = 72
W = 128
F = 14
fixed_names = ['control', 'diagonal', 'thin', 'zero', 'black', 'mesh', 'collide', 'curtain', 'fog', 'flash', 'flatdepth', 'still', 'back']
cuts = np.array([6 + i % 2 for i in range(len(fixed_names))])
Y, X = np.mgrid[:H, :W]
U = X - 64
V = Y - 36


# Integer motion and visibility changes.
def fixed(i, t):
    w = t - cuts[i]
    bx, by = {1: (-1, -2), 2: (1, 0), 6: (1, -1), 8: (2, 0), 12: (-3, 1)}.get(i, (0, 0))
    ex, ey = {1: (5, 3), 2: (4, 0), 3: (6, 0), 4: (0, -4), 5: (3, 0), 6: (8, 0), 7: (0, 0), 8: (-2, -2), 9: (0, 0), 10: (3, 1), 11: (0, 0), 12: (-5, 0)}.get(i, (4, 0))
    u = X - bx * w
    v = Y - by * w
    x = X - 63 - ex * w
    y = Y - 36 - ey * w
    cover = x * x + 2 * y * y < 800
    if i == 2:
        cover = ((x + y // 4) % 16 == 0) & (abs(y) < 28)
    if i == 3:
        cover = (np.abs(x) < 13) & (np.abs(y) < 20)
    if i == 4:
        cover = y * y + x * x // 4 < 270
    if i == 5:
        cover = ((x + y * 3) % 7 == 3) | ((x - y * 3) % 8 == 0)
    if i == 6:
        cover = (abs(x) < 14) & (abs(y) < 23)
    if i == 7:
        cover = (X < 111) & (w < 0) & (Y > 6) & (Y < 65)
    if i == 8:
        cover = x * x + y * y < 425
    if i == 9:
        cover = (abs(y + x // 3) < 5) & (abs(x) < 45) & (w < 0)
    if i == 10:
        cover = (abs(x + y // 2) < 12) & (abs(y) < 22)
    if i == 11:
        cover = ((X // 18 + Y // 11) % 2 > 0) & (w < 0)
    if i == 12:
        cover = ((abs(x) < 12) | (abs(x - 23) < 6)) & (abs(y) < 24)
    b = np.stack([(u + v) % 23 + 90, (u // 4 + v // 3) % 2 * 57 + 85, (2 * u - v) % 43 + 78], -1)
    if i == 2:
        b = np.stack([110 + u // 3, 99 + v // 2, 123 + u // 4], -1)
    if i == 3:
        b[:] = [97, 119, 141]
    if i == 4:
        b = np.stack([8 + (u + v) % 3, 6 + v % 7, 13 + u % 12], -1)
    if i == 6:
        b = np.where(((u % 12 == 1) | (v % 11 == 2))[..., None], [58, 161, 240], [130, 75, 70])
    if i == 7:
        b = np.stack([71 + v, 34 + u, 73 + v // 3], -1)
    if i == 8:
        b = 110 + b // 9
    if i == 9:
        b[:] = [47, 61, 76]
    if i == 10:
        b = 94 + b // 8
    if i == 11:
        b[:] = [134, 139, 155]
    if i == 12:
        b = 90 + (np.sin(u[..., None] / 2 + v[..., None] / 11) * np.array([40, -30, 22])).astype(int)
    c = np.stack([170 + (x + y) % 37, 40 + (x // 5 + y // 2) % 2 * 66, 90 + (3 * x - 2 * y) % 19], -1)
    if i == 2:
        c[:] = [228, 190, 76]
    if i == 3:
        c[:] = [135, 113, 132]
    if i == 4:
        c[:] = [23, 30, 42]
    if i == 5:
        c[:] = [13, 18, 24]
    if i == 7:
        c[:] = [41, 126, 54]
    if i == 8:
        c = b + [5, 2, -5]
    if i == 9:
        c[:] = [254, 249, 224]
    if i == 10:
        c = b + [-8, 9, 2]
    if i == 11:
        c[:] = [140, 141, 154]
    a = np.where(cover[..., None], c, b)
    alt = np.where(cover[..., None], (3 * b + np.array([106, 116, 143])) // 4, b) if i and w < 0 else a
    assert np.array_equal(a, alt) == (w >= 0 or i == 0)
    mv = np.where(cover[..., None], [-ex, -ey], [-bx, -by]).astype('<f2')
    if not t or i in (3, 9, 11):
        mv *= 0
    z = np.where(cover, 0.18, 0.69 + u * 0.001).astype('<f4')
    if i in (10, 11):
        z[:] = 0.68
    if i == 5:
        z[cover] = 0.66
    return (a, alt, cover, mv, z, np.asarray([-bx, -by]))


# Fractional motion and hidden foreground matching the background.
stress_names = ['control', 'rotbar', 'jitter', 'speckle', 'alias', 'disk', 'thin', 'gaps', 'noise', 'cam', 'stuck', 'bands', 'sky']
rng = np.random.default_rng(84729)
tex = rng.integers(10, 233, (256, 256, 3))
noise = rng.integers(-1, 2, (H, W, 3))
jitter = rng.uniform(-0.45, 0.45, (F, 2))

def pos(i, t, fore):
    if fore:
        return (2.25 * t, np.sin(t * 0.51) * 4, 0.14 * t)
    if i in (3, 4, 7, 8, 10, 11, 12):
        return (0.0, 0.0, 0.0)
    if i in (2, 5):
        return (*jitter[t], 0.0)
    return (-1.84 * t, 0.65 * t, 0.033 * t)

def motion(i, t, fore):
    x, y, a = pos(i, t, fore)
    px, py, b = pos(i, t - 1, fore)
    u = (U - x) * np.cos(a) + (V - y) * np.sin(a)
    v = -(U - x) * np.sin(a) + (V - y) * np.cos(a)
    return (u, v, np.stack([px + u * np.cos(b) - v * np.sin(b) - U, py + u * np.sin(b) + v * np.cos(b) - V], -1))

def stress(i, f):
    t = f - cuts[i]
    x, y, m = motion(i, t, True)
    u, v, r = motion(i, t, False)
    cover = (abs(x) < 41) & (abs(y) < 7) | (abs(y) < 26) & (abs(x) < 3)
    if i == 2:
        cover = abs(np.sin(x * 0.43 + y * 0.51)) < 0.28
    if i in (3, 4, 7, 8, 10, 11, 12):
        cover = (x * x + 2 * y * y < 1439) & (t < 0)
    if i == 5:
        cover = (x * x + y * y < 790) & (x * x + y * y > 516)
    if i == 6:
        cover = (abs(y - x * 0.21) < 0.74) & (abs(x) < 57)
    if i == 9:
        cover = ((x + 32) ** 2 + (y - 5) ** 2 < 283) | (abs(y + x * 0.11) < 1.2)
    if i == 3:
        cover = cover & (tex[Y, X, 0] < 78)
    if i == 7:
        cover = cover & (X % 8 < 3)
    if i == 11:
        cover = cover & (Y % 16 < 7)
    if i == 12:
        cover = (X > 6) & (X < 121) & (t < 0)
    b = tex[np.floor(v).astype(int), np.floor(u).astype(int)]
    if i in (2, 5, 7):
        b = 130 + np.round(34 * np.sin(u[..., None] * np.array([0.51, 0.23, 0.84])) * np.cos(v[..., None] * 0.91)).astype(int)
    if i in (4, 8, 10, 12):
        b = np.full_like(b, [76, 103, 98])
    if i == 8:
        b += noise
    if i == 11:
        b = (X // 6 % 2 * 36 + 84)[..., None] + np.array([0, 9, 17])
    c = tex[np.floor(y).astype(int), np.floor(x).astype(int)]
    if i in (4, 7, 10, 11, 12):
        c = np.full_like(b, [79, 97, 95])
    if i == 8:
        c = b + np.array([1, 0, 0])
    if i in (2, 6):
        c = b + np.array([10, -4, 1])
    if i == 5:
        c = np.full_like(b, [225, 53, 100])
    if i == 9:
        c = np.full_like(b, [151, 203, 46])
    a = np.where(cover[..., None], c, b)
    alt = b if i and t < 0 else a
    if i == 10 and t < 0:
        alt = np.where(cover[..., None], c + 1, b)
    assert np.array_equal(a, alt) == (t >= 0 or i == 0)
    mv = np.where(cover[..., None], m, r)
    if i in (4, 8, 10) or f == 0:
        mv *= 0
    return (a, alt, cover, mv, np.where(cover, 0.31, 0.71), r)


def generate(path):
    """Store [suite, scene, frame, plane, y, x], with four bytes per texel."""
    masks = np.zeros((2, len(cuts), F, H, W), bool)
    with path.open('wb') as out:
        for suite, draw in enumerate((fixed, stress)):
            for i, cut in enumerate(cuts):
                for f in range(F):
                    a, b, cover, flow, depth, back = draw(i, f)
                    for rgb in (a, b):
                        assert rgb.min() >= 0 and rgb.max() <= 255
                        out.write(np.dstack([rgb, np.full_like(X, 255)]).astype('u1').tobytes())
                    out.write(flow.astype('<f2').tobytes())
                    out.write(depth.astype('<f4').tobytes())
                    # Carry the last occluded strip with the background, excluding re-occlusion.
                    if f == cut - 1:
                        old = cover
                    if i and cut <= f < cut + 4:
                        if suite:
                            xx = np.rint(X + back[..., 0]).astype(int)
                            yy = np.rint(Y + back[..., 1]).astype(int)
                            old = old[yy.clip(0, H-1), xx.clip(0, W-1)] & ~cover
                            old &= (xx >= 0) & (xx < W) & (yy >= 0) & (yy < H)
                            valid = (X > 4) & (X < W-5) & (Y > 4) & (Y < H-5)
                        else:
                            old = np.roll(old, (-back[1], -back[0]), axis=(0,1)) & ~cover
                            valid = (X >= 8) & (X < W-8) & (Y >= 7) & (Y < H-7)
                        masks[suite, i, f] = old & valid
    assert [int(m.sum()) * 6 for m in masks] == [316998, 531780]
    return masks
