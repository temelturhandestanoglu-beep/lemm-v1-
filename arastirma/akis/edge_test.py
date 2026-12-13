"""Same materials, analytic half-step targets and fixed masks as the extremes study."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import extreme_score as score
import extremes as lab
from extremes import s, mid

REGIONS = ('all','entering','revealed','moving_edge','HUD','thin','trail')


def compare(exe, tmp, raw, revised, images, truth):
    outputs = [np.stack(mid.capture(tmp,exe,images,v)).astype('i2') for v in (raw,revised)]
    assert all(len(o)==len(truth)==8 for o in outputs)
    result = {k:np.zeros(5,dtype='i8') for k in REGIONS}
    for t,(target,ids) in enumerate(truth,1):
        masks,delta=score.masks(t,ids,target,images)
        a,b=(o[t-1]-target for o in outputs)
        for key,totals in result.items():
            roi=masks[key]
            v,w=a[roi],b[roi]
            hits=lambda y:int((2*y*np.sign(delta[roi])>=np.abs(delta[roi])).sum()) if key=='trail' else 0
            totals += [v.size,np.abs(v).sum(),np.abs(w).sum(),hits(v),hits(w)]
    rows={}
    for name,(n,a,b,ha,hb) in result.items():
        assert n>0
        rows[name]=dict(n=int(n),raw=a/n,corrected=b/n,delta=(b-a)/n,raw_hits=int(ha),corrected_hits=int(hb))
        print('ROI',name,json.dumps(rows[name]),flush=True)
    return rows


def test(exe):
    images,truth=lab.prepare('materials')
    results={}
    print('Inputs',lab.digest(images),'target',lab.digest(np.stack([t for t,_ in truth])),flush=True)
    for portable in (False,True):
        with TemporaryDirectory() as d:
            tmp=Path(d)
            runner=build.build(tmp, portable=portable, edge=True)
            with (tmp/'input.bin').open('wb') as out:
                for im in images:
                    rgba=np.repeat(im[...,None],4,axis=2)
                    rgba[...,3]=255
                    rgba.tofile(out)
            for engine in (['ffx64'] if portable else ['f5','ffx']):
                print('ENGINE',engine,flush=True)
                def run(on):
                    subprocess.run([runner,tmp,str(s.W),str(s.H),str(len(images)),engine]+(['--gpu'] if on else []),
                                   check=True,timeout=500)
                    return np.fromfile(tmp/'motion.bin','<f2').reshape(len(images),s.H,s.W,2)
                off=run(False)
                raw=run(True)
                assert off.tobytes()==raw.tobytes(), 'source modified by guide'
                fixed=np.fromfile(tmp/'guide.bin','<f2').reshape(raw.shape)
                assert np.isfinite(fixed).all()
                changed=np.any(raw!=fixed,axis=3)
                assert not changed[0].any()
                for t in range(len(raw)):
                    assert not changed[t][s.labels(lab.NAME,t)==-2].any(), 'HUD vector modified'
                counts=changed.sum(axis=(1,2)).tolist()
                print('PASS unmodified engine bytes',engine,lab.digest(off),'HUD unchanged, changed',counts,flush=True)
                results[engine]=dict(changed=counts,source=lab.digest(off),guide=lab.digest(fixed),
                                     regions=compare(exe,tmp,raw,fixed,images,truth))
    Path('edge-scores.json').write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    test(Path(sys.argv[1]).resolve())
