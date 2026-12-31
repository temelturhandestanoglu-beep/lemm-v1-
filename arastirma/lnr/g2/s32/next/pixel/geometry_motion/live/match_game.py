"""Live and same-X offline controls. All data here are open development."""
from pathlib import Path
from types import SimpleNamespace
import tempfile,json
import numpy as np
import torch
from gprobe import (WORK,P,N,G,sha,digest,encode,proof,acquire,annotate,
                    paired,need,screen,floats,codes,g)
from wide import paired_game
import fast,spatial,pnet,radiance

def controls():
    paths={k:N/f'models/{k}.lnr' for k in ('r42','r50','r52')}
    paths.update({k:acquire.candidate(k)[1] for k in ('s32','g32')})
    paths['F']=g.ROOT/'models/fast.g2'
    need({k:sha(p) for k,p in paths.items()}==acquire.PINS,'old model pins')
    nets={k:(fast.decode if k=='F' else spatial.decode)(paths[k].read_bytes()) for k in ('s32','g32','F')}
    rr={k:radiance.load(paths[k]) for k in ('r42','r50','r52')}
    gate=P/'wide/gate.json'
    coeffs=paired_game.calibration(gate)
    p17=pnet.load(P/'models/p17.lnr')
    p07=pnet.load(P/'models/p07m.lnr')
    @torch.no_grad()
    def calc(x):
        out={k:spatial.predict(m,x[None])[0] for k,m in nets.items()}
        for k,m in rr.items():out[k]=radiance.infer(m,x)
        z,_=paired_game.predictions(p17,x,coeffs)
        out.update(p07m=pnet.infer(p07,x),p17=z['p17_py'],p20=z['p20'])
        need(all(np.isfinite(v).all() and v.min()>=0 and v.max()<=1 for v in out.values()),'control range')
        return {k:codes(v) for k,v in out.items()}
    return calc,dict(acquire.PINS,p17=sha(P/'models/p17.lnr'),p07m=sha(P/'models/p07m.lnr'),p20=sha(gate))

def score(home,folder,r,predict):
    im=acquire.images(folder,r)
    masks=screen(home,folder,r,im,compare=r['play'] in (18,26))
    paired.validate(r)
    masks.update(annotate.regions(folder,r,im['X']))
    x=floats(im['X'])
    t,l=(floats(im[k]).reshape(180,2,320,2,3).mean((1,3)) for k in 'TL')
    n=floats(im['N'])
    cap=lambda z:abs(z).max(-1)
    masks['lit']=(cap(t-l)>=.01)&(cap(l-x)<=.01)&(cap(t-n)<=.01)
    masks['neutral']=(cap(n-x)==0)&(cap(t-l)==0)
    if r['lighting']=='single':need(masks['lit'].any() and masks['neutral'].any(),'light support')
    pred=dict(predict(x),X=im['X'],Y=im['Y'])
    r['outputs']={k:digest(v.tobytes()) for k,v in pred.items()}
    r['metrics']={}
    r['regions']={k:dict(n=int(m.sum()),digest=digest(m.tobytes())) for k,m in masks.items()}
    for k,v in pred.items():
        y=floats(v)
        for j,target in dict(T=t,L=l,N=n).items():r['metrics'][k+'_'+j]=paired.avg(abs(y-target))
        r['metrics'][k+'_change']=paired.avg(abs(y-x))
        for j,m in masks.items():r['regions'][j][k]=paired.avg(abs(y-t)[m])
    return r

def compare(home,model):
    torch.set_num_threads(1)
    predict,pins=controls()
    b=SimpleNamespace(LABEL=(model.parent.name if model.name=='model.lnr' else model.stem),PINS=dict(pins,Y=sha(model)))
    schedule=[(level,both) for both in (False,True) for level in acquire.STANDARD]
    schedule.extend((level,True) for level in acquire.TRACK)
    rows,failed=[],[]
    for level,both in schedule:
        for trial in range(3):
            with tempfile.TemporaryDirectory(dir=WORK) as tmp:
                folder=Path(tmp)/'run'
                try:
                    with g.runner.g.display(g.runner.g.env(g.runner.SDK,Path(tmp)/'server'),Path(tmp)/'display',800,600) as display:
                        g.launch(home,folder,display,level,True,both)
                    captures=annotate.capture(folder,b,level,both)
                    stage=[score(home,folder,r,predict) for r in captures]
                    rows.extend(stage)
                    print(level,both,'ok',len(rows),min(r['visible_center'] for r in stage),flush=True)
                    break
                except (ValueError,FileNotFoundError) as exc:
                    why=str(exc).splitlines()[-1]
                    if '/' in why or len(why)>100:why='invalid diagnostic data'
                    record=dict(level=level,both=both,trial=trial,reason=why)
                    failed.append(record)
                    print(record,flush=True)
                    if why in ('wrong camera, presentation or model','visibility','control range'):raise
    s=paired.summary(rows)
    print(paired.thresholds(s),flush=True)
    return dict(rows=rows,failed=failed,paired=s,controls=pins,limits=paired.thresholds(s),
        live=sha(model),development=True,protocol=sha(Path(__file__)),tracks_complete=len(rows)==30)
