import numpy as np
from tools.common import WORK, save, digest
from tools.play import replay, reference, difference, check_export
from tools.metrics import score


def compare(out, model, checkpoint, mode=2, vk=True):
    import torch
    from model.net import Net

    torch.set_num_threads(1)
    net = Net()
    net.load_state_dict(torch.load(checkpoint, weights_only=True)["best"])
    d = dict(np.load(WORK / "full/dev/quarry-1.npz"))
    out.mkdir(exist_ok=True)
    short = check_export(out, checkpoint, model, d, mode)
    data = {k: np.concatenate([a] * 6) for k, a in d.items()}
    # Deliberate discontinuities at loop points without reset stress the history.
    data["cut"][1:] = 0
    y = replay(out, model, data, mode, debug=True)
    result = dict(
        weights=digest(model),
        frames=len(data["x"]),
        mode=mode,
        short=short,
        torch_cpu=difference(reference(net, data, mode), y, "fp32"),
    )
    if vk:
        full = replay(out, model, data, mode, debug=True, vk=True)
        half = replay(out, model, data, mode, debug=True, vk=True, precision="fp16")
        result.update(
            cpu_vk=difference(y, full, "fp32"),
            vk_half=difference(full, half, "fp16"),
            cpu_half=difference(y, half, "fp16"),
        )
        for key, frames, fp in [("fp32", full, "fp32"), ("fp16", half, "fp16")]:
            by = replay(out, model, d, mode, twin=True, vk=True, precision=fp)
            result[key] = score(d, frames[: len(d["x"]), 0], by)
    result["passed"] = all(
        value["passed"]
        for k in ("short", "torch_cpu", "cpu_vk", "vk_half", "cpu_half")
        for value in result.get(k, {}).values()
    )
    save(out / "parity.json", result)
    return result
