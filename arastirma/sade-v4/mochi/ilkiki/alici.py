"""Conservative two-frame NR display correction. NumPy reference only.

Motion points to the preceding raw frame, in pixels. Depth, if present,
is standard Z in [0, 1] with lower values nearer. No forward reads, no
clean twin, no changes to the network, its input or its temporal state.
"""
import numpy as np

_Y = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def _step(rgb, guide, flow, z, stable, active, newly, toward):
    """Bound the luma residual using reliable current-frame background."""
    h, w = active.shape
    dy, dx = np.nonzero(active)
    out = np.zeros((h, w), np.int8)
    if not dx.size:
        return out
    p = np.column_stack((dx, dy)).astype(np.float32)
    d = toward[dy, dx]
    norm = np.linalg.norm(d, axis=1, keepdims=True)
    u = d / np.maximum(norm, 1.e-5)
    normal = np.stack((-u[:, 1], u[:, 0]), axis=1)
    # The second frame moves the exposed patch further from settled pixels.
    scale = np.clip(norm, 2.0, 12.0)
    offset = np.where(newly[dy, dx, None], 0, 1)
    y0 = (guide - rgb) @ _Y
    at = rgb[dy, dx]
    motion = flow[dy, dx]
    values, weights = [], []
    for ring in (0.60, 1.30, 2.10, 2.85):
        for side in (-2, 0, 2):
            # Follow the foreground's relative backward flow onto the wall.
            q = np.rint(p + (ring + offset)*scale*u + side*normal).astype(np.int32)
            x, y = q[:, 0], q[:, 1]
            live = (x >= 0) & (x < w) & (y >= 0) & (y < h)
            x = x.clip(0, w-1)
            y = y.clip(0, h-1)
            m = np.max(np.abs(flow[y, x] - motion), axis=1)
            diff = np.max(np.abs(rgb[y, x] - at), axis=1)
            keep = live & stable[y, x] & (m <= 0.75) & (diff < 32)
            if z is not None:
                keep &= np.abs(z[y, x] - z[dy, dx]) < 0.018
            weights.append(np.where(keep, 1.0/(1.0 + (diff/13.0)**2), 0))
            values.append(y0[y, x])
    a = np.column_stack(values)
    weight = np.column_stack(weights)
    total = weight.sum(axis=1)
    n = np.count_nonzero(weight, axis=1)
    # Median is less sensitive than a mean to one contaminated neighbour.
    def weighted_median(samples):
        order = samples.argsort(axis=1)
        ww = np.take_along_axis(weight, order, axis=1)
        cut = np.argmax(ww.cumsum(axis=1) >= 0.5*total[:, None], axis=1)
        return samples[np.arange(n.size), order[np.arange(n.size), cut]]
    target = weighted_median(a)
    spread = weighted_median(np.abs(a - target[:, None]))
    discrepancy = target - y0[dy, dx]
    enough = (n >= 4) & (total >= 1.5)
    # Protect an existing ridge or trough in the raw luminance image.
    y = rgb @ _Y
    y_p = y[dy, dx]
    for a0, b0 in ((1, 0), (0, 1)):
        lo = y[(dy-b0).clip(0, h-1), (dx-a0).clip(0, w-1)]
        hi = y[(dy+b0).clip(0, h-1), (dx+a0).clip(0, w-1)]
        enough &= (y_p >= np.minimum(lo, hi)-5) & (y_p <= np.maximum(lo, hi)+5)
    # Keep the network's small detail. Intervene only on a clear outlier.
    gate = np.where(newly[dy, dx], 1.10, 1.55) + 1.5 * spread
    step = np.where(enough & (np.abs(discrepancy) > gate), np.sign(discrepancy), 0)
    out[dy, dx] = step.astype(np.int8)
    return out


def repair(raw, v3, motion, depth=None):
    """Return corrected uint8 RGB and age 1/2 only at modified pixels."""
    raw, v3, motion = map(np.asarray, (raw, v3, motion))
    if (raw.ndim != 4 or raw.shape[-1] != 3 or v3.shape != raw.shape
            or raw.dtype != np.uint8 or v3.dtype != np.uint8
            or motion.shape != raw.shape[:3] + (2,)):
        raise ValueError('Need matching uint8 [frames,h,w,3] and flow [frames,h,w,2]')
    if depth is not None:
        depth = np.asarray(depth, dtype=np.float32)
        if depth.shape != raw.shape[:3]:
            raise ValueError('Need standard Z with shape [frames,h,w]')
    frames, h, w, _ = raw.shape
    out = v3.copy()
    age = np.zeros(raw.shape[:3], np.uint8)
    y, x = np.indices((h, w), dtype=np.int32)
    previous_first = np.zeros_like(x, bool)
    previous_direction = np.zeros((h, w, 2), np.float32)
    previous_step = np.zeros((h, w), np.int8)
    for t in range(1, frames):
        rgb = raw[t].astype(np.float32)
        flow = motion[t].astype(np.float32)
        valid = np.isfinite(flow).all(-1) & (np.abs(flow) <= max(h, w)).all(-1)
        flow[~valid] = 0
        qx = x + np.rint(flow[..., 0]).astype(np.int32)
        qy = y + np.rint(flow[..., 1]).astype(np.int32)
        valid &= (qx >= 0) & (qx < w) & (qy >= 0) & (qy < h)
        qx = qx.clip(0, w-1)
        qy = qy.clip(0, h-1)
        diff = np.max(np.abs(rgb - raw[t-1, qy, qx]), axis=2)
        tracked, changed = valid & (diff <= 14), valid & (diff >= 32)
        z = None
        if depth is not None:
            z, prior = depth[t], depth[t-1, qy, qx]
            good = (z >= 0) & (z <= 1) & (prior >= 0) & (prior <= 1)
            tracked &= good & (np.abs(z - prior) < 0.018)
            changed &= good & (z - prior > 0.025)
        # Do not classify a cut or invalid field as many disocclusions.
        if np.count_nonzero(tracked) < 0.55*h*w:
            previous_first = np.zeros_like(x, bool)
            continue
        # A currently tracked surface must still map to the old colour.
        # Invalid or unclaimed addresses are never allowed to seed a repair.
        witness = np.full((h, w), -1, np.int32)
        yy, xx = np.nonzero(tracked)
        witness[qy[yy, xx], qx[yy, xx]] = yy*w + xx
        index = witness[qy, qx]
        relative = flow.reshape(-1, 2)[np.maximum(index, 0)] - flow
        first = changed & (index >= 0) & (np.max(np.abs(relative), axis=2) >= 1.0)
        second = tracked & previous_first[qy, qx]
        previous_flow = motion[t-1, qy, qx]
        second &= np.max(np.abs(previous_flow-flow), axis=2) <= 0.75
        active = first | second
        direction = np.where(second[..., None], previous_direction[qy, qx], relative)
        donors = tracked & ~second
        delta = _step(rgb, v3[t], flow, z, donors, active, first, direction)
        # No immediate reversal. No clipping or channel-dependent gain.
        delta[second & (delta * previous_step[qy, qx] < 0)] = 0
        base = v3[t].astype(np.int16)
        adjusted = base + delta[..., None]
        delta[np.any((adjusted < 0) | (adjusted > 255), axis=-1)] = 0
        apply = delta != 0
        age[t, apply] = np.where(first[apply], 1, 2)
        out[t, apply] = adjusted[apply].astype(np.uint8)
        previous_first = first
        previous_direction, previous_step = direction, delta
    return out, age
