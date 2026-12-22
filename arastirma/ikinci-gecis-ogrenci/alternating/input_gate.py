"""No training. Compare B input, explicit local pass identity and masked histories.
All candidates use the original per-pass counter, reset with both evaluations.
"""

from pathlib import Path
import json
import numpy as np
from scipy.ndimage import distance_transform_edt
from .shared_inputs import coords, sampler, history
from .scenes import warp

HERE = Path(__file__).resolve().parent
K = json.loads((HERE.parent / "large/fit.json").read_text())["scalar"]
WIDTHS = (0, 4, 8)


def clip(a):
    return np.clip(a, 0, 1)


def gate(event, width):
    # Keep the entire changed core at g=0. The ramp lies in the outer band.
    if not width or not event.any():
        return (~event).astype("f")
    v = clip(distance_transform_edt(~event).astype("f") / width)
    return v * v * (3 - 2 * v)


class Motion:
    def __init__(self, x, m=None, local=None):
        self.x = x
        self.field = m
        self.local = local
        events = [np.zeros(x.shape[1:3], bool)]
        for t in range(1, len(x)):
            if local is not None:
                fresh = local["age"][t] == 1
            else:
                f = self.move(x[t - 1], t)
                fresh = (abs(f - x[t]).mean(-1) > 10 / 255) | ~self.inside(t)
            events.append(fresh)
        self.events = np.stack(events)

    def inside(self, t):
        q = coords(self.field[t])
        h, w = q.shape[:2]
        return (
            (q[..., 0] >= -0.5)
            & (q[..., 0] <= w - 0.5)
            & (q[..., 1] >= -0.5)
            & (q[..., 1] <= h - 0.5)
        )

    def move(self, a, t):
        if self.local is not None:
            return warp(a, self.local, t, t - 1)
        if not self.field[t].any():
            return a
        return np.where(
            self.inside(t)[..., None], sampler(a, coords(self.field[t])), 0.0
        )

    def align(self, h, t):
        if self.local is not None:
            return warp(h, self.local, t, max(0, t - 2))
        m = self.field[t]
        if t > 1:
            sz = np.array([h.shape[1], h.shape[0]], "f")
            m = m + sampler(self.field[t - 1], coords(m))
            m = (m / sz).astype("f2").astype("f") * sz
        return history(h, m)


def invoke(net, flow, t, inp, h, reset):
    aligned = flow.align(h, t)
    if reset:
        aligned = np.where(flow.events[t, ..., None], inp, aligned)
    return net(inp, aligned, (t + 1) // 2)


def captures(net, flow, first0, second0, reset, widths=WIDTHS):
    """Evaluate each distinct network input once. A calls never depend on B."""
    # Raw (width -1) plus hard and two soft paths. B states are independent.
    x = flow.x
    a = [first0 - x[0]]
    ha = first0
    hb = {w: second0 for w in (-1, *widths)}
    ms = {w: list(a) for w in hb}
    for t in range(1, len(x)):
        if not t % 2:
            ha = invoke(net, flow, t, x[t], ha, reset)
            a = [ha - x[t]]
            for w in ms:
                ms[w].append(a[0])
        else:
            carried = flow.move(a[0], t)
            shared = {}
            for w in hb:
                g = 1 if w < 0 else gate(flow.events[t], w)[..., None]
                inp = clip(x[t] + carried * g)
                # Exact duplicates can share a call but never share different histories.
                identity = (id(hb[w]), inp.tobytes())
                if identity not in shared:
                    shared[identity] = invoke(net, flow, t, inp, hb[w], reset)
                hb[w] = shared[identity]
                ms[w].append(hb[w] - inp)
    return {w: np.stack(v) for w, v in ms.items()}


def combine(flow, ms, width, typed):
    """g is the B fraction. A measured where g=0; continuous mix in the ramp.
    On the next even frame, never count the old A as a delayed B.
    """
    x = flow.x
    out = []
    saved = []
    weights = []
    for t, m in enumerate(ms):
        r = (
            gate(flow.events[t], width)[..., None]
            if t % 2 and width >= 0
            else np.ones_like(m[..., :1])
        )
        if t == 0:
            other = np.zeros_like(m)
        elif not typed:
            other = flow.move(ms[t - 1], t)
        elif t % 2:
            other = r * flow.move(ms[t - 1], t) + (1 - r) * (K * m)
        else:
            prev = weights[-1]
            # Warp the premultiplied label and the fallback weight separately.
            other = flow.move(prev * ms[t - 1], t) + flow.move(1 - prev, t) * (K * m)
        weights.append(r)
        saved.append(other)
        out.append(clip(x[t] + m + other))
    label = np.stack(weights)
    label[::2] = 0  # A measured everywhere in even slots
    return np.stack(out), np.stack(saved), label
