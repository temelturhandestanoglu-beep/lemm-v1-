"""Independent integer checks for regional SDR corrections. Run this file to test the checker."""
import numpy as np


def _planes(image):
    # Up to RGB16, every absolute Y' second difference fits a signed 32-bit word.
    r, g, b = image.transpose(2, 0, 1).astype(np.int32, order='C', copy=False)
    return r, g, b, r - g, g - b, r - b, 2126*r + 7152*g + 722*b


def _sites(mask, dy, dx, length):
    # Sparse boundaries benefit from gathering only those points. Dense patterns
    # use slices instead of allocating several full index arrays.
    if np.count_nonzero(mask) * 16 < mask.size:
        y, x = np.nonzero(mask)
        return [(y + i*dy, x + i*dx) for i in range(length)]
    h, w = mask.shape
    return [(slice(i*dy, h+i*dy), slice(i*dx, w+i*dx)) for i in range(length)]


def _direction(shift, planes, dy, dx, threshold, row):
    direction = dy, dx
    if dx < 0:
        shift = shift[:, ::-1]
        planes = [(f[:, ::-1], a[:, ::-1], b[:, ::-1]) for f, a, b in planes]
        dx = -dx
    h, w = shift.shape
    edge = shift[:h-dy, :w-dx] != shift[dy:, dx:]
    if not edge.any():
        return
    # A triple with equal RGB translations at all three sites has unchanged curvature.
    triple = edge[dy:, dx:] | edge[:h-2*dy, :w-2*dx]
    i, j = _sites(edge, dy, dx, 2)
    u, v, z = _sites(triple, dy, dx, 3)
    for channel, (f, a, b) in enumerate(planes):
        limit = threshold * (10000 if channel == 6 else 1)
        step = a[j] - a[i]
        out = b[j] - b[i]
        ref = f[j] - f[i]
        ok = ((step == out) | ((step >= limit) & (step < out) & (out <= ref))
              | ((step <= -limit) & (step > out) & (out >= ref)))
        assert ok.all(), ('signed step', row, channel, direction)
        curve = a[u] - 2*a[v] + a[z]
        result = b[u] - 2*b[v] + b[z]
        ok = (curve == result) | ((curve > 0) & (result > curve)) | ((curve < 0) & (result < curve))
        assert ok.all(), ('second difference', row, channel, direction)


def check(f, a, b, bits=8):
    """Validate game, NR and output HxWx3 integer code arrays. Return the number of edited pixels."""
    assert isinstance(bits, (int, np.integer)) and 8 <= bits <= 16
    bits = int(bits)
    assert f.shape == a.shape == b.shape and f.ndim == 3 and f.shape[2] == 3 and f.size
    for image in (f, a, b):
        assert image.dtype.kind in 'iu' and int(image.min()) >= 0 and int(image.max()) < 1 << bits
    changed = 0
    for row in range(0, len(f), 64):
        # Two overlapping rows include every vertical and diagonal triple across a strip seam.
        rows = slice(row, row + 66)
        if np.array_equal(a[rows], b[rows]):
            continue
        planes = list(zip(_planes(f[rows]), _planes(a[rows]), _planes(b[rows])))
        for channel, (src, nr, out) in enumerate(planes):
            assert np.all(out >= np.minimum(src, nr)) and np.all(out <= np.maximum(src, nr)), (
                'pixel interval', row, channel)
        # Each signed component spans fewer than 2**(bits+1) values. The packed
        # translation is collision-free and lets all projections share a boundary mask.
        shift = np.zeros(planes[0][0].shape, np.int64)
        for _, nr, out in planes[:3]:
            shift <<= bits + 1
            shift += out - nr
        changed += np.count_nonzero(shift[:64])
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            _direction(shift, planes, dy, dx, 12 << (bits - 8), row)
    return int(changed)


def _test():
    def gray(values):
        return np.repeat(np.array(values, np.int16)[None, :, None], 3, axis=2)

    def reject(f, a, b, reason):
        try:
            check(f, a, b)
        except AssertionError as e:
            assert e.args[0][0] == reason, e
        else:
            raise AssertionError(('accepted invalid output', reason))

    a = gray([20, 32, 20])
    f = gray([20, 36, 20])
    assert check(f, a, a) == 0
    assert check(f, a, f) == 1
    assert check(f*4, a*4, f*4, 10) == 1
    reject(f, a, gray([20, 37, 20]), 'pixel interval')
    reject(gray([20, 34]), gray([20, 31]), gray([20, 32]), 'signed step')
    reject(gray([20, 36, 52]), gray([20, 32, 48]), gray([20, 36, 52]), 'second difference')
    reject(gray([20, 32, 45]), gray([20, 32, 44]), gray([20, 32, 45]), 'second difference')
    # Horizontal and vertical edges pass. Only the diagonal loses one code.
    a = gray([20, 100, 100, 21]).reshape(2, 2, 3)
    f = gray([20, 100, 100, 20]).reshape(2, 2, 3)
    reject(f, a, f, 'signed step')
    reject(f[:, ::-1], a[:, ::-1], f[:, ::-1], 'signed step')
    # The violating second difference starts on the last row of a strip.
    a = gray([20]*64 + [32, 44]).transpose(1, 0, 2)
    f = gray([20]*64 + [32, 45]).transpose(1, 0, 2)
    reject(f, a, f, 'second difference')
    # Each RGB channel passes. The first example changes tied chroma, the second flips Y'.
    reject(gray([110]), gray([100]), np.array([[[105, 104, 105]]]), 'pixel interval')
    a = np.array([[[100, 100, 100], [130, 90, 100]]])
    f = np.array([[[100, 100, 100], [140, 90, 100]]])
    reject(f, a, f, 'signed step')
    print('PASS independent regional checks')


if __name__ == '__main__':
    _test()
