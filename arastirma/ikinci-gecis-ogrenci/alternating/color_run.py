"""Run the frozen screen once. Sade independently recomputes every network input,
sharing the exact same answer only after an equality check. No teacher calls for the mirror.
"""

from pathlib import Path
import json, time
import numpy as np
import torch
from .gate_run import arguments, inputs, save_private, SILVER
from .capture import Masked
from .sade_run import external, backward, SHA
from .sade_renk import SadeRenk, FROZEN


def run(mod, f, net, cache):
    s, ref = SadeRenk(mod), mod.Sade()
    slots, counts = [None, None], [0, 0]
    max_drift = {k: 0.0 for k in ("A", "B", "screen")}
    out, light, reveal = [], [], []
    for t, x in enumerate(f.x):
        calls = []

        def ag(girdi, gecis):
            j = gecis - 1
            h = f.align(slots[j], t) if slots[j] is not None else None
            y = net(girdi / 255.0, h, counts[j])
            slots[j] = y
            counts[j] += 1
            calls.append((gecis, girdi.copy(), y * 255.0))
            return calls[-1][2].copy()

        def mirror(girdi, gecis):
            expected, rgb, y = calls.pop(0)
            if expected != gecis or not np.array_equal(rgb, girdi):
                raise ValueError("network input changed")
            return y

        mv = backward(f, t)
        rgb = x * 255.0
        candidate = s.kare(rgb, mv, ag)
        if [r[0] for r in calls] != ([1, 2] if t == 0 else [1 + t % 2]):
            raise ValueError("network call order")
        original = ref.kare(rgb, mv, mirror)
        if calls or any(not np.array_equal(a, b) for a, b in zip(s.y, ref.y)):
            raise ValueError("Sade slot mismatch")
        if not t and not np.array_equal(candidate, original):
            raise ValueError("startup")
        for key, v in zip(("A", "B", "screen"), (*ref.y, original)):
            max_drift[key] = max(
                max_drift[key], float(np.max(np.abs(v / 255.0 - cache[key][t])))
            )
        out.append(candidate / 255.0)
        light.append(s.light)
        reveal.append(s.reveal)
    return dict(
        screen=np.stack(out),
        light=np.stack(light),
        reveal=np.stack(reveal),
        counts=counts,
        drift=[max_drift[k] for k in ("A", "B", "screen")],
        slot_checks=2 * len(out),
        variant=FROZEN,
    )


def main():
    p = arguments()
    for k in ("source", "weights", "cache", "candidate"):
        p.add_argument("--" + k, required=True, type=Path)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--accelerated", action="store_true")
    p.add_argument("--shard", type=int, choices=(0, 1))
    a = p.parse_args()
    record = json.loads(Path(__file__).with_name("color_training.json").read_text())
    if not FROZEN or FROZEN != record["selected"] or SHA != record["sade_sha"]:
        raise ValueError("missing training lock")
    torch.set_num_threads(a.threads)
    if a.accelerated:
        from . import blocked

        blocked.install(64)
    mod = external(a.source)
    net = Masked(a.weights)
    if net.sha != SILVER:
        raise ValueError("teacher")
    a.candidate.mkdir(exist_ok=True, parents=True)
    for i, (name, f, _) in enumerate(inputs(a)):
        if a.shard is not None and i % 2 != a.shard:
            continue
        path = a.candidate / (name + ".npz")
        if path.exists():
            raise FileExistsError(path)
        start = time.monotonic()
        with np.load(a.cache / path.name, allow_pickle=False) as z:
            data = run(mod, f, net, {k: z[k] for k in ("screen", "A", "B")})
        save_private(path, **data)
        print(
            name,
            data["counts"],
            data["drift"],
            round(time.monotonic() - start, 2),
            flush=True,
        )


if __name__ == "__main__":
    main()
