"""Independent full-vs-center and deliberately cropped counterexample for R15."""
import hashlib
from pathlib import Path
import numpy as np

if __package__:
    from . import global_panel as meter
else:
    import global_panel as meter


def challenge(home):
    rng=np.random.default_rng(2027)
    local=rng.random((168,168,3),dtype=np.float32)
    lo,hi=.02,.92
    # Only synthetic context diagnostics. Never select a scene-dependent gain for the game.
    observed=[]
    for _ in range(16):
        r=(lo+hi)/2
        field=np.full((233,311,3),r,dtype=np.float32)
        field[32:200,71:239]=local
        ratio,y=meter.predict(home,field)
        observed.append([r,ratio])
        if .25<=ratio<=.75:
            break
        if ratio<.25:
            lo=r
        else:
            hi=r
    else:
        raise ValueError('No fractional mixture')
    full=meter.predict(home,field,full=True)
    partial=meter.predict(home,local,full=True)
    if not np.array_equal(y,full) or np.array_equal(y,partial):
        raise ValueError('Broken context control')
    return dict(frame=[311,233],same_center=[168,168],input_sha=hashlib.sha256(field.tobytes()).hexdigest(),
                linear_output_sha=hashlib.sha256(full.tobytes()).hexdigest(),
                trajectory=observed,ratio=ratio,max_error=float(np.abs(full-y).max()),
                cropped_max_error=float(np.abs(full-partial).max()),
                changed_pixels=int(np.any(full!=partial,axis=-1).sum()))


if __name__=='__main__':
    import argparse
    import json
    import tempfile
    import high_probe
    parser=argparse.ArgumentParser()
    parser.add_argument('installation',type=Path)
    args=parser.parse_args()
    pack=high_probe.g.private(args.installation.resolve())
    with tempfile.TemporaryDirectory(dir=high_probe.ROOT/'.work/lumen') as root:
        tmp=Path(root)
        identity=high_probe.build(pack,tmp)
        if identity['spec']['version']!=13:
            raise ValueError('Expected LNG3 version 13')
        print(json.dumps(challenge(tmp),indent=2,allow_nan=False))
