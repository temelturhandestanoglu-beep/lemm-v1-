"""Independent NumPy reference for the direct, unit-scale, zero-jitter #503 tests.

Counters describe logical reads along active HLSL branches, not compiler
instruction counts, physical memory transactions or measured hardware time.
"""
import numpy as np


def _square(v):
    return v[..., 0] ** 2 + v[..., 1] ** 2


def _eps(a, b):
    return np.maximum(np.float32(2 / 65535), np.maximum(a, b) / np.float32(65536))


def _representatives(z, step):
    """First valid texel with maximum near depth in each experimental cell."""
    h, w = z.shape
    if step == 1:
        return np.indices((h, w), dtype=np.int32)
    padded = np.pad(z, ((0, -h % step), (0, -w % step)))
    cells = padded.reshape(padded.shape[0] // step, step, -1, step).transpose(0, 2, 1, 3)
    pick = cells.reshape(*cells.shape[:2], -1).argmax(axis=2).astype(np.int32)
    y, x = np.indices(pick.shape, dtype=np.int32) * step
    return y + pick // step, x + pick % step


def _age(y, x, z, mv, previous, step, limit, count, trace=None):
    """Evaluate age503 at each chosen pixel. Zero depth means unusable."""
    h, w = z.shape
    old_bits, old_flow = previous
    age = np.zeros(y.shape, np.uint32)
    depth = z[y, x]
    flow = mv[y, x]
    pos = np.stack((x, y), axis=-1).astype(np.float32)
    back = pos + flow

    def locations(point, active, key):
        px, py = np.rint(point).astype(np.int32).transpose(2, 0, 1)
        active = active & (px >= 0) & (py >= 0) & (px < w) & (py < h)
        count[key] += np.count_nonzero(active)
        # Inactive lanes use a harmless array index and cannot pass the mask.
        return active, np.where(active, py, 0), np.where(active, px, 0)

    active, qy, qx = locations(back, depth > 0, 'previous')
    if trace is not None:
        trace.read(active, qy, qx)
    packed = old_bits[qy // step, qx // step]
    old_z = (packed & np.uint32(0xfffffff8)).view(np.float32)
    old_mv = old_flow[qy // step, qx // step].astype(np.float32)
    active &= old_z > 0
    eps = _eps(depth, old_z)
    close = np.abs(depth - old_z) <= np.maximum(depth, old_z) * .05 + eps
    same_motion = _square(flow - old_mv) <= 4 * limit
    timer = packed & 7
    keep = active & same_motion & close & (timer > 1)
    age[keep] = timer[keep] - 1

    # A different motion needs a matching endpoint and a non-affine span.
    there = back - old_mv
    active, ey, ex = locations(there, active & ~same_motion, 'guide')
    end_z, end_mv = z[ey, ex], mv[ey, ex]
    active &= (end_z > 0) & (np.abs(end_z - old_z) <= old_z * .05 + eps)
    active &= _square(end_mv - old_mv) <= limit
    active, my, mx = locations((pos + there) * .5, active, 'guide')
    mid_z, mid_mv = z[my, mx], mv[my, mx]
    plane = np.abs(mid_z - (depth + end_z) * .5) <= np.maximum(depth, end_z) * .0125 + eps
    active &= (mid_z > 0) & ~(plane & (_square(mid_mv - (flow + end_mv) * .5) <= limit))

    # p is the representative in the current cell. Its previous witness
    # therefore uses the same cell index, independent of the previous pick.
    witness = active & close & (_square(old_mv) <= limit)
    count['previous'] += np.count_nonzero(witness)
    if trace is not None:
        trace.read(witness, y, x)
    consistent = (old_bits != 0) & (_square(old_flow.astype(np.float32) - flow) <= limit)
    age[active & (~witness | consistent)] = 4
    return age


def simulate(frames, step, stats=None, *, truncate=False, trace=None):
    """Return N x H x W x 4 FP16. Optional counters accumulate across clips."""
    if step not in (1, 2, 4):
        raise ValueError('unsupported step')
    count = dict(previous=0, guide=0, original=0)
    previous = None
    images = []
    for continuous, inverted, original, answer, motion, depth, *_ in frames:
        h, w = depth.shape
        gate = np.float32(max(.75, 2 * h / 1080))
        limit = gate * gate
        count['guide'] += h * w
        valid = (depth > 0) & (depth < 1)
        valid &= (np.abs(motion[..., 0]) < min(w, 65504)) & (np.abs(motion[..., 1]) < min(h, 65504))
        z = np.where(valid, depth if inverted else 1 - depth, 0).astype(np.float32)
        mv = np.where(valid[..., None], motion, 0).astype(np.float32)
        y, x = _representatives(z, step)
        if continuous:
            if previous is None:
                raise ValueError('first frame must reset history')
            age = _age(y, x, z, mv, previous, step, limit, count, trace)
        else:
            age = np.zeros(y.shape, np.uint32)
        ref_z, ref_mv = z[y, x], mv[y, x]
        previous = ((ref_z.view(np.uint32) & np.uint32(0xfffffff8)) | age,
                    ref_mv.astype(np.float16))
        if trace is not None:
            if step != 1:
                raise ValueError('storage tracking requires unscaled history')
            previous = trace.write(*previous)
        if step == 1:
            # Production computes a separate timer per pixel.
            apply = age > 0
        else:
            # Only the candidates share timers, with a full-resolution surface check.
            cy, cx = np.arange(h)[:, None] // step, np.arange(w)[None, :] // step
            age = age[cy, cx]
            picked = ref_z[cy, cx]
            apply = valid & (age > 0)
            apply &= np.abs(z - picked) <= np.maximum(z, picked) * .05 + _eps(z, picked)
            apply &= _square(mv - ref_mv[cy, cx]) <= limit
        count['original'] += np.count_nonzero(apply)
        apply &= np.isfinite(original[..., :3]).all(axis=-1)
        image = answer.copy()
        before = answer[apply, :3].astype(np.float32)
        src = original[apply, :3].astype(np.float32)
        weight = age[apply, None].astype(np.float32) * .15625
        rgb = before + weight * (src - before)
        rounded = rgb.astype(np.float16)
        if truncate:
            # Alternate conversion for typed UAV stores. Keep the original
            # nearest-even calculation available as a separate control.
            up = np.abs(rounded.astype(np.float32)) > np.abs(rgb)
            rounded[up] = np.nextafter(rounded[up], np.float16(0))
        image[apply, :3] = rounded
        images.append(image)
    if stats is not None:
        for key, value in count.items():
            stats[key] = stats.get(key, 0) + int(value)
    return np.stack(images)
