"""Predeclared material interventions and screen-space temporal diagnostics."""
from pathlib import Path
import argparse,gzip,tempfile,shutil
import numpy as np
import torch,game_target
from client import exclusive
from identity import sha,encode
from game.proof import floats
from . import acquire as a,annotate,paired,review


def lumfit(x,t):
    u,v=map(game_target._luma,(x,t))
    x0=u-paired.avg(u)
    y0=v-paired.avg(v)
    scale=paired.avg(x0*y0)/max(1e-8,paired.avg(x0*x0))
    bias=paired.avg(v)-scale*paired.avg(u)
    grad=lambda q:float(np.mean([paired.avg(abs(np.diff(q-v,axis=i))) for i in (0,1)]))
    return dict(scale=scale,bias=bias,before=grad(u),after=grad(u*scale+bias))


class Inspector:
    def __init__(self,movie):
        self.movie=movie
        self.prev=None

    def add(self,r,rgb,target,gate):
        pred={k:floats(v) for k,v in rgb.items()}
        y,x=pred['Y'],pred['X']
        lum=game_target._luma(x)
        edge=np.lib.stride_tricks.sliding_window_view(np.pad(lum,1,mode='edge'),(3,3))
        self.masks['edge']=np.ptp(edge,axis=(-1,-2))>=.1
        if self.prev:
            old,t,play,tm=self.prev
            if play+1==r['play']:
                r['dt']=r['time']-tm
                r['screen_motion']={k:paired.avg(abs((v-target)-(old[k]-t))) for k,v in pred.items()}
                change=np.abs(old['X']-x).max(-1)
                self.masks.update(moving=change>.025,still=change==0)
        self.prev=pred,target,r['play'],r['time']
        for k,m in self.masks.items():
            ob=paired.region_scores(m,y,x,target)
            ob.update(enough=ob['n']>=64,mae={q:paired.avg(abs(v-target)[m]) for q,v in pred.items()},
                gate=paired.avg(gate[m]),decision_effect=paired.avg(abs(pred['cpu']-pred['mean'])[m]))
            r['regions'][k]=ob
        r['unavailable']=[k for k in r['unavailable'] if k not in self.masks]
        r['tonediag']={k:lumfit(v,target) for k,v in pred.items()}
        if self.movie:
            self.movie.add(r,rgb,target,gate)


def run(model,label,out,probe=False,viewer=None):
    torch.set_num_threads(1)
    a.WORK.mkdir(parents=True,exist_ok=True)
    if out.exists() or out.is_symlink() or out.parent.resolve()!=a.WORK.resolve():
        raise ValueError('new private output required')
    movie=review.Movie(viewer,model,label) if viewer else None
    schedule=[(k,mode) for mode in (False,True) for k in a.STANDARD]+[(k,True) for k in a.TRACK]
    if probe:schedule=[('map-fwp/atrium',True)]
    rows=[]
    if shutil.disk_usage(a.WORK).free<100*1024**2:raise OSError('low space')
    with tempfile.TemporaryDirectory(dir=a.WORK) as d:
        home=Path(d)
        b=annotate.build(home,model.resolve(),label)
        predict=paired.references(home,b)
        print('built',flush=True)
        for level,both in schedule:
            inspect=Inspector(movie)
            with tempfile.TemporaryDirectory(dir=home) as tmp:
                folder=Path(tmp)
                with exclusive(timeout=480):
                    with a.base.g.display(a.base.g.env(a.base.SDK,folder/'server'),folder/'display',800,600) as display:
                        b.launch(home,folder,display,level,both)
                for row in annotate.capture(folder,b,level,both):
                    images=a.images(folder,row)
                    inspect.masks=annotate.regions(folder,row,images['X'])
                    rows.append(paired.measure(row,images,predict,inspect))
                r=rows[-1]
                if len(rows)==18:
                    s=paired.summary(rows)
                    partial=dict(meta=b.meta,rows=rows,summary=s,limits=paired.thresholds(s),
                        open_development=True,acceptance=False,visible=all(row['valid'] for row in rows),
                        script=sha(__file__),paired=sha(paired.__file__),plan=sha(a.HERE/'PLAN.md'),
                        mask=sha(a.HERE/'MASK.md'),tracks=False,subset='base')
                    with out.with_name('base-'+out.name).open('xb') as f:
                        f.write(gzip.compress(encode(partial),mtime=0))
                    print('base',partial['limits'],flush=True)
                print(level,r['lighting'],len(rows),r['metrics']['Y_T'],
                    {k:r['regions'][k]['n'] for k in annotate.TAGS},flush=True)
    s=paired.summary(rows) if not probe else None
    result=dict(meta=b.meta,rows=rows,summary=s,limits=paired.thresholds(s) if s else None,
        probe=probe,open_development=True,acceptance=False,visible=all(r['valid'] for r in rows),
        script=sha(__file__),paired=sha(paired.__file__),plan=sha(a.HERE/'PLAN.md'),
        mask=sha(a.HERE/'MASK.md'),keyframes=review.keyframes(rows),tracks=True)
    with out.open('xb') as f:f.write(gzip.compress(encode(result),mtime=0))
    print(result['limits'],flush=True)
    if movie:movie.save()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('label')
    p.add_argument('output',type=Path)
    p.add_argument('--probe',action='store_true')
    p.add_argument('--viewer',type=Path)
    args=p.parse_args()
    run(args.model,args.label,args.output,args.probe,args.viewer)
