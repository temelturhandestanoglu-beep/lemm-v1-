"""Replay the frozen 3.00 stress scenes, keeping both centre observations separate."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import unseen_scene as u
import numpy as np
import surface as s
import jointmodel
import tonalmodel

D = u.D
Q = u.q
RECORD = D/"evidence/unseen.json"
SOURCES = {"odak/unseen_scene.py":"2cfaee9833a3fa4e8eb7cd6b7d129483788bb5770c8eea3f1c7e46ce148db119",
           "odak/surface_metrics.py":"a72ee9482937ca38a7e4df7693030864ef3f70ffe4ab3663fa74140a9ddc09a9"}
INPUTS = "1ff22a92f3dccca38956df97b01e7d40fcf1669e709bdefd4769668ddf2f5e7b"
CURRENT = ["relief", "timbre", "ochre", "vellum", "agate"]
NAMES = [*s.CONTROLS, *CURRENT, *("centre_"+key for key in CURRENT)]


def pins():
    files = ["unseen.py","unseen_scene.py","jointmodel.py","jointfit.py","evidence/jointweights.json",
             "tonalmodel.py","tonaltrain.py","evidence/tonalfit.json","evidence/tonalanchor.json"]
    values = {**s.sources(), **{"odak/"+k:s.blind.sha(D/k) for k in files}}
    assert all(values[k] == v for k,v in SOURCES.items())
    return values


def recent(t, before):
    x, p, q, _, slot, _, past, trust, age, mv = t
    dx = mv[...,0]
    ok = (trust >= .999) & (u.X+dx >= 0.) & (u.X+dx <= u.W-1.)
    if before is None:
        ok[:] = False
        change = np.full_like(x[...,:1], -1.)
    else:
        old = u.warp(before, dx)
        assert ok[u.CORE].all()
        change = np.where(ok[...,None], abs(old-x).max(-1,keepdims=True), -1.)
    opts = dict(slot=slot, past=past, age=age[...,None], gap=1.-trust[...,None],
                usable=ok[...,None], change=change)
    return {"relief":jointmodel.pic(x,p,q,**opts)["relief"], **tonalmodel.pic(x,p,q,**opts)}


def candidates(t):
    return dict(shield=s.blind.axis.batch(t)["shield"], track=s.gradmodel.batch(t)["track"],
                settle=s.recoverymodel.batch(t)["settle"], combined=s.invariantmodel.batch(t)["combined"],
                relief=jointmodel.batch(t)["relief"], **tonalmodel.batch(t))


def v3_batch(t):
    return t[2]+Q.boost(*t[:3])


def display(t, previous, check):
    assert t[3] is None and all(not a.flags.writeable for a in t if isinstance(a,np.ndarray))
    key = s.digest(t)
    fitted = candidates(t)
    if check:
        other = candidates((*t[:3],np.broadcast_to([.05,-.09,.038],t[0].shape),*t[4:]))
        assert list(other) == list(fitted)
        for name in other:
            np.testing.assert_array_equal(fitted[name],other[name])
    previous_mode = recent(t, previous)
    assert list(previous_mode) == CURRENT and ["V3",*fitted] == NAMES[:10]
    assert s.digest(t) == key
    rgb = np.stack([v3_batch(t), *fitted.values(), *previous_mode.values()],axis=2)
    assert rgb.shape == (u.H,u.W,len(NAMES),3) and np.isfinite(rgb).all()
    assert rgb.min() >= -u.EPS and rgb.max() <= 1.+u.EPS
    return key, rgb


def static(op):
    # Both states are steady from the first frame. Verify both phase slots with
    # and without the previous raw centre before caching the empty sequence.
    cache = {}
    base = u.wall()
    state = previous = None
    for slot in (0,1,0,1):
        t, state, _ = u.step(base, slot, op, np.zeros((u.H,u.W)), state)
        key, rgb = display(t, previous, True)
        if slot in cache:
            assert cache[slot][0] == key
            np.testing.assert_array_equal(cache[slot][1], rgb)
        cache[slot] = key, rgb
        previous = base
    return cache


def measure(frames, dx, layout, op, phase, empty, case_id, groups, scene, guide):
    seq = []
    state = previous = independent = None
    inputs, control, outputs = [hashlib.sha256() for _ in range(3)]
    for i,(frame,vector) in enumerate(zip(frames,dx,strict=True)):
        slot = (i+phase)%2
        t,state,target = u.step(frame,slot,op,vector,state)
        if scene == "shadow":
            expected, independent = s.blind.d.step(frame,op,slot,0.,independent)
            assert np.array_equal(state,independent)
            assert all(np.array_equal(t[j], expected[j]) for j in (0,1,2,5,6))
        key, rgb = display(t,previous,i in (u.WARM+2,u.WARM+3))
        before, blank = empty[slot]
        if i < u.WARM or i == len(frames)-1:
            assert before == key
            np.testing.assert_array_equal(rgb,blank)
        inputs.update(key+before)
        control.update(s.digest((rgb[:,:,:6],blank[:,:,:6],target)))
        outputs.update(s.digest((rgb,blank)))
        seq.append(np.concatenate((rgb,blank,target[:,:,None]),axis=2))
        previous = frame
    seq = np.stack(seq)
    m = len(NAMES)
    value = (seq[...,:m,:],seq[...,m:2*m,:],seq[...,-1:,:],layout)
    stats = u.surface_metrics.score(value,case_id,groups,scene,guide)
    return dict(frames=len(seq), inputs=inputs.hexdigest(),controls=control.hexdigest(),
                outputs=outputs.hexdigest(),summary=stats)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    hashes = pins()
    assert u.check() == INPUTS
    groups, cases = {}, {}
    blank = {op:static(op) for op in Q.MODELS}
    for hz in u.RATES:
        for scene in u.SCENES:
            frames, vectors, layout = u.draw(scene,hz)
            for guide, dx in vectors.items():
                for op in Q.MODELS:
                    for phase in (0,1):
                        label = f"{scene}/{hz}/{op}/{phase}/{guide}"
                        cases[label] = measure(frames,dx,layout,op,phase,blank[op],len(cases),groups,scene,guide)
            print("complete",hz,scene,flush=True)
    assert len(cases) == 120 and sum(v["frames"] for v in cases.values()) == 4720
    doc = dict(names=NAMES, sha256=hashes, geometry=INPUTS, frames=4720, numpy=np.__version__,
               cases=cases, groups=u.surface_metrics.finish(groups))
    assert hashes == pins() and u.check() == INPUTS
    RECORD.write_text(json.dumps(doc,allow_nan=False,separators=(",",":"))+"\n")
    print("complete",RECORD)


if __name__ == "__main__":
    main()
