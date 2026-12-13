"""Same materials, analytic half-step targets and fixed masks as the extremes study."""
import importlib.util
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


def controls(runner,tmp):
    # Known fields. Keep a good camera majority for the edge cases. Destroy
    # the majority on the reversal pair so only a new image search can help.
    w,h=1024,576
    rng=np.random.default_rng(408)
    ref=rng.integers(12,228,(h,w),dtype='u1')
    raw=np.zeros((h,w,2),'<f2')
    raw[64:160,64:160,0]=-400
    raw[230:234,230:234,0]=-400
    age=np.zeros((h//2,w//2),'u1')
    hud=np.zeros_like(ref)
    keys=['edge','hud','age','cut','still','reverse','unrelated']
    expected=[]
    with (tmp/'fixture.bin').open('wb') as out:
        for key in keys:
            flow=raw.copy()
            mask=hud.copy()
            ages=age.copy()
            current=ref+5
            if key=='hud': mask[64:160,64:160]=255
            if key=='age': ages[32:80,32:80]=8
            if key=='still': current=ref
            if key in ('reverse','unrelated'):
                flow[:]=rng.integers(-190,191,flow.shape,dtype='i2')
                current=np.roll(ref,-32,axis=1) if key=='reverse' else rng.integers(12,228,ref.shape,dtype='u1')
            for frame in (ref,current):
                rgba=np.repeat(frame[...,None],4,axis=2)
                rgba[...,3]=255
                for plane in (rgba,flow,ages,mask,np.array([key=='cut',0],'<u4')):
                    plane.tofile(out)
            expected.append(flow)
    subprocess.run([runner,tmp,str(w),str(h),str(2*len(keys)),'fixture'],check=True,timeout=180)
    with (tmp/'checked.bin').open('rb') as src:
        for key,flow in zip(keys,expected):
            revised=np.fromfile(src,'<f2',flow.size).reshape(flow.shape)
            model=np.fromfile(src,'<f4',12)
            n=int(np.fromfile(src,'<u8',1)[0])
            changed=np.any(revised!=flow,axis=2)
            print('CONTROL',key,'counter',n,'observed',int(changed.sum()),'support',float(model[10]),
                  'source',int(model[11]),flush=True)
            assert n==changed.sum() and np.isfinite(revised).all()
            if key=='edge':
                assert n==92*92 and changed[66:158,66:158].all() and not changed[230:234,230:234].any()
            elif key=='reverse':
                assert model[11]==2 and model[10]>=.55 and n>0
                delta=np.linalg.norm(revised[changed].astype('f')-[32,0],axis=1)
                assert np.percentile(delta,99)<1.5
            else:
                assert n==0


def test(exe,engine):
    spec=importlib.util.spec_from_file_location("original",Path("baseline/arastirma/akis/build.py").resolve())
    original=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    images,truth=lab.prepare('materials')
    results={}
    print('Inputs',lab.digest(images),'target',lab.digest(np.stack([t for t,_ in truth])),flush=True)
    portable=engine=="ffx64"
    with TemporaryDirectory() as prev:
        with TemporaryDirectory() as d:
            tmp=Path(d)
            runner=build.build(tmp, portable=portable, edge=True)
            if engine=="f5": controls(runner,tmp)
            with (tmp/'input.bin').open('wb') as out:
                for im in images:
                    rgba=np.repeat(im[...,None],4,axis=2)
                    rgba[...,3]=255
                    rgba.tofile(out)
            baseline=original.build(Path(prev), portable=portable)
            print('ENGINE',engine,flush=True)
            def run(on,program=runner):
                subprocess.run([program,tmp,str(s.W),str(s.H),str(len(images)),engine]+(['--gpu'] if on else []),
                               check=True,timeout=500)
                return np.fromfile(tmp/'motion.bin','<f2').reshape(len(images),s.H,s.W,2)
            before=run(False,baseline)
            off=run(False)
            assert np.array_equal(before.view('u2'),off.view('u2')), 'disabled differs from SDR'
            print('PASS baseline vs disabled',engine,lab.digest(before),flush=True)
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
    test(Path(sys.argv[1]).resolve(),sys.argv[2])
