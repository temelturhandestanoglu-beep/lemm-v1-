"""One display program with a directional crest and ranked axial response measurements."""
from pathlib import Path
from types import FunctionType
import sys

import numpy as np
import ballast37 as b
import spar36 as s
from mast35 import D, NETS, h, replace, sha, t
from pinion31 import scale

NAMES = ("plum", "keel38", "bilge", "gunwale")
AXES = "const ivec2 axial29[4]="
BEST = """precise float cost38=v4_abs(bias37);
                        if(cost38>.5/255.)continue;
                        if(cost38<best38){
                            best38=cost38;
                            gain29=g32;
                            edge29=true;
                        }"""


def pick(name, slot, x, into, fresh, axes):
    """Return one axis index, or None. Geometry and the common edge gate are preconditions.

    Each candidate supplies (post-first input, current fresh increment). In slot 0
    the equal-colour geometry fixes both network inputs to the clamped centre.
    """
    if name not in NAMES[1:] or slot not in (0, 1) or len(axes) > 4:
        raise ValueError("method, slot or axes")
    i = np.clip(x, 0., 1.) if slot == 0 else into
    best, index = np.inf, None
    for pos, (post, d) in enumerate(axes):
        j = i if slot == 0 else np.clip(post, 0., 1.)
        g = h.gain(j, d)
        if g is None:
            continue
        if name == NAMES[1]:
            return pos
        cost = np.max(np.abs(fresh-scale(i)*g))
        if cost <= .5/255. and cost < best:
            best, index = cost, pos
            if name == "bilge":
                break
    return index


def change(davit, name):
    """Rewrite source before compilation. The runtime receives just this single program."""
    if name not in NAMES[1:]:
        raise ValueError(name)
    src = s.change(davit, "spar")
    if name == NAMES[1]:
        return src
    src = b.change(src, "fender")
    if name == "bilge":
        return src
    src = replace(src, AXES, "precise float best38=1.;\n                    "+AXES)
    return replace(src, "if(v4_abs(bias37)>.5/255.)continue;\n                        "+b.GAIN, BEST)


def laws(src):
    davit = b.m.laws(src)["davit"]
    return dict(plum=src, **{name: change(davit, name) for name in NAMES[1:]})


def sources():
    own = ("KEEL38-PLAN.md", "keel38.py", "test_keel38.py")
    return {**s.sources(), **b.sources(), **{k: sha(D/k) for k in own}}


harness = FunctionType(t.harness.__code__, dict(vars(t), NAMES=NAMES))
record = h.p.h.r.c.r.l.bind(NAMES, laws, harness, sources)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    if len(sys.argv) != 3:
        raise SystemExit("original Orchard capture and new output path required")
    record(*(Path(x).resolve() for x in sys.argv[1:]))
