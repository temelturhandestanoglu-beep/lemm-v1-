"""Second experiment. Learn one common RGB gain per pixel, never three free color offsets.

Defined after the initial holdout. Use only new, unseen sources for a clean test.
"""

from pathlib import Path
import numpy as np
from student import load

HERE = Path(__file__).parent


def scale(src, first, k):
    return np.clip(first + k * (first - src), 0, 1)


def adaptive(src, first, model):
    if src.shape != first.shape or src.ndim != 3 or src.shape[-1] != 3:
        raise ValueError("expected HxWx3")
    for a in (src, first):
        if a.dtype != np.float32 or not (a.min() >= 0 and a.max() <= 1):
            raise ValueError("expected normalized float32 inputs")
    d = first - src
    x = np.stack(
        [
            first.mean(-1) - 0.5,
            first.max(-1) - first.min(-1),
            d.mean(-1) * 16,
            abs(d).max(-1) * 16,
            (d.max(-1) - d.min(-1)) * 16,
        ],
        -1,
    )
    w, b, v, c = [np.array(model[k], dtype="f") for k in ("w", "b", "v", "c")]
    gain = np.clip(np.maximum(x @ w + b, 0) @ v + c, 0.45, 1.1)
    return scale(src, first, gain)


def train(root, prior=None):
    from fit import training, SEED
    import torch
    from torch import nn

    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = training(root)
    p = data[..., :3] / 2 + 0.45
    d = data[..., 3:6]
    x = torch.stack(
        [
            p.mean(-1) - 0.5,
            p.amax(-1) - p.amin(-1),
            d.mean(-1),
            d.abs().amax(-1),
            d.amax(-1) - d.amin(-1),
        ],
        -1,
    )
    target = data[..., 15:]
    net = nn.Sequential(nn.Linear(5, 8), nn.ReLU(), nn.Linear(8, 1))
    if prior is None:
        prior = load(HERE / "fit.json")["scalar"]
    nn.init.zeros_(net[2].weight)
    nn.init.constant_(net[2].bias, prior)
    opt = torch.optim.AdamW(net.parameters(), lr=0.005)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, 1600, eta_min=0.00025)
    for _ in range(1600):
        ix = torch.randint(len(data), (192,))
        gain = net(x[ix]).clamp(0.45, 1.1)
        err = 2 * d[ix] * gain - target[ix]
        loss = (
            torch.sqrt(err.square() + 0.001).mean()
            + 0.08 * (gain - prior).square().mean()
        )
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        schedule.step()
    return dict(
        w=net[0].weight.T.tolist(),
        b=net[0].bias.tolist(),
        v=net[2].weight.T.tolist(),
        c=net[2].bias.tolist(),
    )


def glsl(model):
    """Emit both scalar and learned versions with the same interface as student.comp."""
    s = """#version 450
layout(local_size_x=8,local_size_y=8) in;
layout(std430,binding=0) readonly buffer Source { vec4 src[]; };
layout(std430,binding=1) readonly buffer First { vec4 p1[]; };
layout(std430,binding=2) writeonly buffer Target { vec4 dst[]; };
layout(push_constant) uniform Size { uint w,h; };
float high(vec3 x){ return max(max(x.r,x.g),x.b); }
float span(vec3 x){ return high(x)+high(-x); }
void main(){
    uvec2 p=gl_GlobalInvocationID.xy;
    if(p.x>=w||p.y>=h) return;
    uint i=p.y*w+p.x;
    vec3 f=p1[i].rgb, d=f-src[i].rgb;
"""
    if not isinstance(model, dict):
        s += f"    float gain={model};\n"
    else:
        s += """    vec4 x=vec4(dot(f,vec3(1./3.))-.5,span(f),dot(d,vec3(16./3.)),high(abs(d))*16.);
    float y=span(d)*16.;
"""
        s += f"    float gain={model['c'][0]};\n"
        for j, bias in enumerate(model["b"]):
            w = ",".join(str(row[j]) for row in model["w"][:4])
            s += f"    gain+={model['v'][j][0]}*max(0.,dot(x,vec4({w}))+({model['w'][4][j]})*y+({bias}));\n"
        s += "    gain=clamp(gain,.45,1.1);\n"
    return s + """    dst[i]=vec4(clamp(f+gain*d,0.,1.),p1[i].a);
}
"""


if __name__ == "__main__":
    import sys
    from fit import dump

    root, out = map(Path, sys.argv[1:])
    net = train(root)
    out.mkdir(exist_ok=True, parents=True)
    dump(out / "gain.json", net)
    (out / "gain.comp").write_text(glsl(net))
    (out / "scalar.comp").write_text(glsl(load(HERE / "fit.json")["scalar"]))
