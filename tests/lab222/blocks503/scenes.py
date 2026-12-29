"""Deterministic visibility fixtures. No network, upscaler or frame generator.

Each integer displacement maps texel centres exactly. Labels come from layer
visibility in world coordinates, independent of the shader's depth/motion rules.
"""
import numpy as np


def clean(original):
    """Synthetic target without ghosting. Keep the intended colour edit and alpha."""
    result = original.copy()
    rgb = original[..., :3].astype(np.float32)
    result[..., :3] = rgb * np.array([1.06, .97, 1.04], np.float32) + np.array([.013, .019, .007], np.float32)
    return result


def _cover(x, y, shape, w, h):
    # Local coordinates of a tracked subject. x and y may lie outside the viewport.
    c = w // 2
    edge = c + 1
    span = (y >= 7) & (y < h - 7)
    if shape == 'aligned':
        return (x >= c - 32) & (x < c) & (y >= 8) & (y < h - 8)
    if shape == 'diagonal':
        d = x - (y - h // 2) // 3
        return span & (d >= edge - 29) & (d < edge)
    if shape == 'wire':
        return span & (x == edge + (y - 7) // 5)
    if shape == 'foliage':
        d = x - edge + (y // 4) % 3
        return span & ((d == 0) | ((abs(d) < 16) & ((y + abs(d) // 2) % 6 < 2)))
    if shape == 'bench':
        return ((x >= w // 4) & (x < c + y // 5) & (y >= h // 8) & (y < 7 * h // 8))
    if shape == 'wall':
        return np.zeros((y.shape[0], x.shape[1]), bool)
    if shape != 'box':
        raise ValueError(shape)
    return span & (x >= edge - 31) & (x < edge)


def _render(w, h, poses, *, shape='box', inverted=False, ground=.19, cut=-1, dark=False, flash=False):
    """poses[t] = (background x, background y, foreground x, foreground y)."""
    x = np.arange(w, dtype=np.int32)[None, :]
    for t, (bx, by, fx, fy) in enumerate(poses):
        start = cut if 0 <= cut <= t else 0
        continuous = t > start
        # The first sample already has motion, unless the fixture starts at rest.
        a = t - 1 if continuous else t
        b = a + 1
        vx, vy, ox, oy = (u - v for u, v in zip(poses[a], poses[b]))
        original = np.empty((h, w, 4), np.float16)
        nr = np.empty_like(original)
        motion = np.empty((h, w, 2), np.float16)
        depth = np.empty((h, w), np.float32)
        truth = np.zeros((h, w), bool)
        control = np.ones((h, w), bool)
        # Bound 4K temporaries. Discard each frame after streaming it to disk.
        for j in range(0, h, 128):
            rows = slice(j, min(j + 128, h))
            y = np.arange(j, rows.stop, dtype=np.int32)[:, None]
            covered = _cover(x - fx, y - fy, shape, w, h)
            motion[rows, :, 0] = np.where(covered, ox, vx)
            motion[rows, :, 1] = np.where(covered, oy, vy)
            near = np.where(covered, np.float32(.41), np.float32(ground))
            depth[rows] = near if inverted else 1 - near

            # Material detail moves with each layer. A flash changes radiance only.
            u = np.where(covered, x - fx, x - bx)
            v = np.where(covered, y - fy, y - by)
            fine = ((u * 7 + v * 13) % 17).astype(np.float32) / 320
            tiles = (((u // 7 + v // 5) & 1) * .035).astype(np.float32)
            light = .12 if dark else 1.
            if flash and t in (3, 4):
                light *= 2.35
            if start:
                light *= .57
            for k, (fg, bg) in enumerate(((.68, .17), (.39, .24), (.24, .34))):
                original[rows, :, k] = light * (np.where(covered, fg, bg) + tiles + fine)
            original[rows, :, 3] = np.where(covered, .625, .875)
            nr[rows] = clean(original[rows])

            # Track this patch of background through the whole shot, not a fixed
            # screen coordinate. Controls exclude even occlusions in future frames.
            eligible = ~covered
            stop = cut if cut > t else len(poses)
            for prev in range(start, stop):
                px, py, sx, sy = poses[prev]
                qx, qy = x - bx + px, y - by + py
                hidden = _cover(qx - sx, qy - sy, shape, w, h)
                control[rows] &= ~hidden
            # Looking backwards, only the nearest occlusion contributes. A newly
            # entered viewport pixel cannot inherit the off-screen object's colour.
            for age in range(1, min(4, t - start) + 1):
                px, py, sx, sy = poses[t - age]
                qx, qy = x - bx + px, y - by + py
                eligible &= (qx >= 0) & (qy >= 0) & (qx < w) & (qy < h)
                hit = eligible & _cover(qx - sx, qy - sy, shape, w, h)
                if age == 1:
                    truth[rows] = hit
                colour = nr[rows, :, :3]
                residual = np.array([.21, .09375, -.065], np.float32)
                colour[hit] = colour[hit].astype(np.float32) + residual * (light * .5 ** (age - 1))
                eligible &= ~hit
        yield continuous, inverted, original, nr, motion, depth, truth, control


def _track(dx, dy=0, n=8):
    return [(i * dx, i * dy, 0, 0) for i in range(n)]


def scenes():
    """Short clips include aligned/partial blocks, depth order and a hard cut."""
    tests = [
        ('aligned', _track(4), dict(shape='aligned'), 128, 64),
        ('unaligned', _track(4), {}, 131, 63),
        ('reverse_z', _track(4), dict(inverted=True), 131, 63),
        ('equal_depth', _track(7), dict(ground=.41), 131, 63),
        ('near_road', _track(16), dict(ground=.6, inverted=True), 131, 63),
        ('diagonal', _track(7, 3), dict(shape='diagonal'), 131, 63),
        ('wire', _track(-5), dict(shape='wire'), 131, 63),
        ('foliage', _track(6, -2), dict(shape='foliage', inverted=True), 131, 63),
        ('slow', _track(1), {}, 131, 63),
        ('direction_change', [(x, 0, 0, 0) for x in (0, 6, 12, 18, 12, 6, 0, -6)], {}, 131, 63),
        ('moving_object', [(0, 0, 6 * i - 12, 0) for i in range(8)], {}, 131, 63),
        ('start_from_rest', [(0, 0, x, 0) for x in (0, 0, 0, 5, 10, 15, 20, 25)], dict(ground=.41), 131, 63),
        ('dark_flash', _track(-8), dict(dark=True, flash=True, shape='diagonal'), 131, 63),
        ('cut', _track(5, 0, 4) + [(0, i * 6, 29, 0) for i in range(4)], dict(cut=4), 131, 63),
        ('wall_flash', _track(6), dict(shape='wall', flash=True), 131, 63),
    ]
    for name, poses, opts, w, h in tests:
        yield name, list(_render(w, h, poses, **opts))


def bench(w, h):
    """Five synthetic frames at the requested raster. No model inference."""
    yield from _render(w, h, _track(max(8, h // 60), n=5), shape='bench', inverted=True)
