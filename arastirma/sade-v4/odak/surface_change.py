"""Counterfactual only. Supply a previous raw centre to jointmodel.pic, never V3."""
import sys
sys.dont_write_bytecode = True
import surface as s
import numpy as np
import jointmodel


def batch(t):
    x, p, q, unused, slot, _, past, trust, age, mv = t
    # The adapter sets these once per frame. A repeated call with another fourth field
    # reads exactly the same centre, and cannot advance the history.
    return jointmodel.pic(x, p, q, slot=slot, past=past, age=age[..., None],
                          gap=1.-np.clip(trust[..., None], 0., 1.), change=change, usable=usable)


def main():
    native_display = s.display
    last = None

    def independent(fn):
        def stream(*args):
            nonlocal last
            last = None
            return fn(*args)
        return stream

    def show(t, modules, names, verify):
        nonlocal last
        x, _, _, _, _, _, _, trust, _, mv = t
        assert len(modules) == 1 and not mv[..., 1].any()
        dx = mv[..., 0]
        valid = (s.X+dx >= 0.) & (s.X+dx <= s.W-1.) & (trust >= .999)
        if last is None:
            valid[:] = False
            distance = np.zeros_like(trust)
        else:
            warped = s.warp(last, dx)
            distance = np.max(abs(x-warped), axis=-1)
            assert np.all((distance >= 0.) & (distance <= 1.))
            np.testing.assert_array_equal(warped[dx == 0.], last[dx == 0.])
        mod = modules[0]
        mod.change = np.where(valid, distance, -1.)[..., None]
        mod.usable = valid[..., None]
        mod.change.flags.writeable = mod.usable.flags.writeable = False
        result = native_display(t, modules, names, verify)
        last = x.copy()
        return result

    s.display = show
    s.background = independent(s.background)
    s.replay = independent(s.replay)
    # Load this file once as the model so that surface.py pins the adapter itself.
    sys.argv = ["surface.py", "--candidate", "surface_change.py", "--dependency",
                "jointmodel.py", "jointfit.py", "echomodel.py", "evidence/jointweights.json",
                "evidence/weights.json", "evidence/gradweights.json",
                "--out", "evidence/surface_change.json"]
    s.main()


if __name__ == "__main__":
    main()
