"""Eight procedural holdouts for alternating.scenes, with paired and twin inputs."""
import numpy as np

KEYS = tuple(range(40, 48))
LENGTH = 10
SIZE = 256
# Camera step, object centre in background coordinates (initial + seven steps).
# These paths are independent of the rendered colours and of any network output.
_TRACKS = (
    ((0, 0),  (53, 72, 91, 110, 129, 148, 167, 186), (147,) * 8),
    ((2, 1),  (199, 173, 149, 127, 107, 89, 73, 59), (172, 165, 158, 151, 144, 137, 130, 123)),
    ((-2, 1), (118, 122, 125, 127, 127, 125, 122, 118), (110, 122, 134, 146, 158, 170, 182, 194)),
    ((1, -2), (52, 68, 98, 128, 158, 188, 166, 144), (168, 174, 168, 155, 144, 141, 149, 163)),
    ((-1, 0), (210, 202, 194, 186, 178, 170, 162, 154), (141, 144, 146, 147, 146, 144, 141, 138)),
    ((0, 1),  (61, 72, 87, 106, 129, 156, 187, 209), (117, 124, 131, 138, 145, 152, 159, 166)),
    ((2, -1), (193, 164, 135, 106, 77, 99, 121, 143), (127, 132, 144, 156, 161, 166, 178, 187)),
    ((-1, -2), (149, 139, 129, 119, 109, 99, 89, 79), (189, 178, 167, 156, 145, 134, 123, 112)),
)


def _shift(a, dx, dy):
    return np.roll(a, (dy, dx), axis=(0, 1))


def _material(i, x, y, rng):
    """From low contrast/shadow to coloured strips and fine achromatic detail."""
    a, b = rng.uniform(0, 2 * np.pi, 2)
    wave = np.sin(x / 29 + a) * np.cos(y / 24 + b)
    r = np.hypot(x - 107, y - 157)
    if i == 0:
        z = .4 + .15 * wave + .27 * (np.sin(.39 * x + 2 * np.cos(.08 * y)) > 0)
    elif i == 1:
        z = .45 + .34 * np.cos(r * .48 + 1.7 * wave)
    elif i == 2:
        z = .62 + .11 * wave - .42 * ((x + 3 * y) % 22 < 3)
    elif i == 3:
        z = .35 + .09 * wave + .04 * np.sin(.1 * (x - y))
    elif i == 4:
        z = .12 + .1 * wave + .58 * ((x // 8 + y // 8) % 2)
    elif i == 5:
        z = .2 + .6 * (np.sin(.09 * y + .004 * x * y) > .5)
    elif i == 6:
        z = .48 + .22 * np.cos(.06 * y + 3 * wave) + .18 * np.sin(.15 * x - .11 * y)
    else:
        z = .07 + .065 * wave + .5 * ((x - y) % 37 < 2)
    if i == 5:
        rgb = np.eye(3)[(x // 22 + y // 32) % 3] * .78 + z[..., None] * .2
    else:
        rgb = z[..., None] * rng.uniform(.65, 1.15, 3)
    return np.clip(rgb + rng.normal(0, .018, (*x.shape, 1)), 0, 1).astype('f')


def _shape(i, x, y):
    if i == 0:
        return (abs(x) < 34) & (abs(y) + abs(x) // 2 < 57)
    if i == 1:
        return (x / 38)**2 + (y / 51)**2 < 1
    if i == 2:
        return (abs(y) < 28) & (abs(x) < 64) & ((abs(y) < 14) | (x % 18 < 11))
    if i == 3:
        return (abs(x) + abs(y) * .65 < 38) & (x*x + y*y > 13**2)
    if i == 4:
        return (abs(x) < 32) & (abs(y) < 56) & ((x % 12 < 6) | (abs(y) < 8))
    if i == 5:
        return (abs(x - y // 4) < 24) & (abs(y) < 43)
    if i == 6:
        return (x*x + (abs(y) - 19)**2 < 32**2)
    return (abs(x) < 31) & (abs(y) < 44) & ((x < 0) | (y > 0))


def scene(k, empty=False, twin=False):
    """twin keeps the object at its t=3 world pose during the warm-up."""
    if k not in KEYS or (empty and twin):
        raise ValueError('use k in 40..47 and one of normal, empty, twin')
    i = k - 40
    rng = np.random.default_rng(20261222 + k)
    y, x = np.mgrid[:SIZE, :SIZE]
    (dx, dy), px, py = _TRACKS[i]
    bg = _material(i, x, y, rng)
    light = (x - (57 + 17 * i))**2 + (y - 31)**2 < 19**2
    tint = rng.uniform(.03, .27, 3)
    tint[i % 3] = .92 if i % 2 == 0 else .42
    frames, fg, path, exposed, fast, age = [], [], [], [], [], []
    for t in range(LENGTH):
        u = max(int(twin), t - 2)
        bx, by = t * dx, t * dy
        cx, cy = px[u] + bx, py[u] + by
        path.append([[bx, by], [cx, cy]])
        frame = bg.copy()
        if t >= 4:
            colour = (.71, .38, .04) if t < 7 else (.03, .25, .79) if t < 9 else (.10, .06, .04)
            frame[light] = frame[light] * .18 + colour
        frame = _shift(frame, bx, by)
        xx, yy = x - cx, y - cy
        mask = _shape(i, xx, yy)
        if empty:
            mask.fill(False)
        else:
            stripe = ((xx[mask] + 2 * yy[mask]) % (9 + i) < 2)
            frame[mask] = tint * .8 + .2 * stripe[:, None]
        new = np.zeros_like(mask)
        change = np.zeros_like(mask)
        ages = np.zeros_like(mask, dtype='u1')
        if t >= 3:
            old = _shift(fg[-1], dx, dy)
            new = old & ~mask
            delta = abs(frame - _shift(frames[-1], dx, dy)).max(axis=-1)
            change = ~old & ~mask & (delta > 24 / 255)
            prev = _shift(age[-1], dx, dy)
            # Match alternating.scenes' six-frame label. Geometric ages 1..7
            # are computed separately from exposure and visibility by the scorer.
            ages = np.where((prev > 0) & (prev < 6) & ~mask, prev + 1, 0).astype('u1')
            ages[new | change] = 1
        frames.append(frame)
        fg.append(mask)
        exposed.append(new)
        fast.append(change)
        age.append(ages)
    return dict(x=np.stack(frames), fg=np.stack(fg), path=np.array(path),
                exposed=np.stack(exposed), fast=np.stack(fast), age=np.stack(age))


def _test():
    for k in KEYS:
        obj, empty, twin = scene(k), scene(k, empty=True), scene(k, twin=True)
        for key in ('x', 'path', 'fg'):
            assert np.array_equal(obj[key][3:], twin[key][3:])
        assert not twin['exposed'][:4].any() and not empty['fg'].any()
        assert not obj['exposed'][:3].any() and obj['exposed'][3:].any(axis=(1, 2)).all()
        assert np.array_equal(obj['fast'], empty['fast'])
        assert np.flatnonzero(obj['fast'].any(axis=(1, 2))).tolist() == [4, 7, 9]
        for c in (obj, twin):
            assert c['x'].shape == (10, 256, 256, 3) and c['x'].dtype == np.float32
            assert 0 <= c['x'].min() <= c['x'].max() <= 1
            assert np.array_equal(c['x'][~c['fg']], empty['x'][~c['fg']])
            assert np.array_equal(c['x'][:3], np.stack([
                _shift(c['x'][0], *p) for p in c['path'][:3, 0]]))
        def world(key):
            return np.stack([_shift(a, *-p) for a, p in zip(obj[key], obj['path'][:, 0])])
        shape, rgb = world('fg'), world('x')
        assert not (shape.any(0) & world('fast').any(0)).any()
        persist = world('exposed')[3] & ~shape[3:].any(0)
        assert persist.any() and (rgb[3:, persist] == rgb[3, persist]).all()
    print('40..47 OK')


if __name__ == '__main__':
    _test()
