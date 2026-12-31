"""Aligned gameplay diagnostics, never used to time the game or to train."""
from pathlib import Path
import numpy as np
import subprocess as sp
import trials,game_deps as g,game_target,resolution
from game import proof
from identity import atomic,read,sha,ROOT,candidate
import package32 as pkg

def bands(y,t):
    # Orthogonal 4x4 DC and zero-mean residual energies. No semantic attribution.
    v=(y-t).astype('d')
    h,w=v.shape[:2]
    v=v[:h//4*4,:w//4*4].reshape(h//4,4,w//4,4,3)
    dc=v.mean((1,3),keepdims=True)
    low=float((dc**2).mean())
    high=float(((v-dc)**2).mean())
    return dict(dc_mse=low,detail_mse=high,total_mse=float((v**2).mean()),
                detail_fraction=high/(low+high) if low+high else None)

def capture(name,level='easy',width=320):
    w,h={320:(320,180),1920:(1920,1080),2560:(2560,1440)}[width]
    if level not in ('easy','fence','circuit2'):raise ValueError('level')
    level='map-mym/circuit2' if level=='circuit2' else 'map-easy/'+level
    pack=pkg.location(name)
    out=pkg.new('target')
    with pkg.lock(False):
        receipt=pkg.audit(name)
        with g.display(g.env(pkg.SDK,out/'server'),out/'xvfb',max(800,w),max(600,h)) as display:
            status=trials.run(pack/'neverball-s32',pack/'weights.g2',out/'play',6,(w,h),1,
                              165 if width==320 else 26,level,sdk=pkg.SDK,private_display=display,
                              deadline=540,capture=False)
        pkg.check_run(out/'play',status,receipt)
    return out/'play'

def score(name,home):
    import score32
    home=g.private(home)
    pack=pkg.location(name)
    status=read(home/'stats.json')
    rows=proof.rows(home)
    funcs=score32.functions()
    def wrap(fn):return lambda x:score32.rgb8(resolution.tile(fn,x,64))
    controls={m:wrap(funcs[m]) for m in dict.fromkeys(['F','s32','n32','p32','A1','refit',name])}
    with pkg.lock(False):
        receipt=pkg.audit(name)
        witness=pkg.check_run(home,status,receipt)
        frames=game_target.assess(home,controls)
        for f in frames:
            if not f['valid']:continue
            w,h=f['size']
            row=rows[rows['frame']==f['frame']][0]
            x,y,z,p=(proof.load(home,row,k) for k in 'XYZP')
            t=np.fromfile(home/(str(f['frame'])+'T.rgba'),'u1').reshape(2*h,2*w,4)[::-1,:,:3]
            target=proof.floats(t).reshape(h,2,w,2,3).mean((1,3))
            linear=proof.floats(x)
            pred=sp.check_output([pack/'cpu',pack/'weights.g2',str(w),str(h)],input=linear.tobytes())
            expected=proof.codes(np.frombuffer(pred,'<f4').reshape(x.shape))
            f['expected_max']=int(abs(expected.astype('i2')-y).max())
            f['hud_composited']=int((z!=y).any(-1).sum())
            f['visible']=int(((z==y).all(-1)&(x!=y).any(-1)).sum())
            f['signal']=bool(x.max() and t.max())
            f['band_errors']={k:bands(v,target) for k,v in [('live',proof.floats(y)),('raw',linear),
                                   ('s32',controls['s32'](linear[None])[0]),('F',controls['F'](linear[None])[0])]}
            f['alpha_range']={}
            for k in 'XYZP':
                a=np.fromfile(home/(str(f['frame'])+k+'.rgba'),'u1')[3::4]
                f['alpha_range'][k]=[int(a.min()),int(a.max())]
            f['valid']=bool(f['signal'] and f['expected_max']<=1 and f['visible']>=64 and
                64<=f['edge_n']<=w*h-64 and f['rgb8_max'].get('presented')==0)
    valid=[r for r in frames if r['valid']]
    n=3 if status['run']['width']==320 else 1
    ok=bool(len(frames)==len(valid)==n and len({r['tick'] for r in valid})==n and
            len({r['hashes']['X'] for r in valid})==n)
    result=dict(identity=witness,scope='Törnek only',run=status['run'],driver=status['driver'],frames=frames,
                complete=ok,mean={k:{m:float(np.mean([r['scores'][k][m] for r in valid]))
                     for m in valid[0]['scores'][k]} for k in valid[0]['scores']} if valid else None)
    atomic(home.parent/'measurement.json',result)
    return result

def replay_transition(name,home):
    import score32
    m=read(home/'measure.json')
    if m['valid'] or m['level']!='map-mym/circuit2' or m['resolution']!=[2560,1440]:
        raise ValueError('wrong diagnostic')
    rows=proof.rows(home)
    fn=score32.functions()[name]
    frames=[]
    for f in m['frames']:
        i=f['frame']
        for k,h in f['hashes'].items():
            if sha(home/f'{i}{k}.rgba')!=h:raise ValueError('different input')
        row=rows[rows['frame']==i][0]
        x,y,z,p=(proof.load(home,row,k) for k in 'XYZP')
        if i==68 and (row['tick']!=2511 or x.max() or y.max() or not z.max()):
            raise ValueError('not the known transition')
        new=proof.codes(resolution.tile(fn,proof.floats(x)[None],64))[0]
        frames.append(dict(frame=i,tick=int(row['tick']),source=f['hashes']['X'],peak_x=int(x.max()),
                           peak_previous_y=int(y.max()),peak_z=int(z.max()),peak_replayed=int(new.max()),
                           changes=int((new!=x).any(-1).sum()),usable=bool(x.max() and f['edge_n']>=64)))
    return dict(model=candidate(name)[0]['sha256'],original_live=m['model'],level=m['level'],frames=frames,
                scope='known offline replay, previous live F; first subsequent sampled frame only')
