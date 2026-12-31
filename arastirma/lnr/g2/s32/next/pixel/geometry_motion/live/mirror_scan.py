"""Post hoc same-pose controls with the extra final mirror mask enabled."""
from pathlib import Path
import argparse,tempfile
from types import SimpleNamespace
import mirror
from gprobe import WORK,sha,screen,need,read_geo,proof,save,g,np,acquire,annotate,paired

def compare_effect(home,im,before,after):
    from gprobe import floats,codes,cpu,digest
    source=floats(im['X'])
    prev=cpu(home,source,*before)
    now=cpu(home,source,*after)
    ref,alt=codes(now),codes(prev)
    actual=im['Y'].astype('i2')
    error=abs(alt-actual).max(-1)
    present=(im['Y']==im['Z']).all(-1)&(im['Z']==im['P']).all(-1)
    same=(ref==actual).all(-1)
    diff=(alt!=ref).any(-1)
    decisive=present&same&(error>1)
    return dict(cpu_after=digest(ref.tobytes()),cpu_before=digest(alt.tobytes()),
                fp_delta_max=float(abs(prev-now).max()),before_peak=int(error.max()),
                count=int(diff.sum()),on_screen=int((present&diff).sum()),
                decisive=int(decisive.sum()),first=np.argwhere(decisive)[0][::-1].tolist() if decisive.any() else None)

def run(model,out,effect=False):
    e=mirror.components()
    label=model.parent.name if model.name=='model.lnr' else model.stem
    home=e.install(model,label)
    info=e.verify(home)
    b=SimpleNamespace(LABEL=label,PINS=dict(Y=sha(model)))
    levels=['map-tones/bumperoo','map-tones/city','map-fwp/ramps']
    if effect:levels=['map-tones/bumperoo','map-tones/city','map-misc/centrifuge']
    ann=g.isolate(annotate)
    ann.a=SimpleNamespace(STANDARD=levels,base=acquire.base)
    ann.TRACK=()
    rows=[]
    failed=[]
    for level in levels:
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            root=Path(tmp)
            folder=root/'run'
            with e.g.display(e.g.env(e.SDK,root/'server'),root/'display',800,600) as display:
                g.launch(home,folder,display,level,True,True)
            try:records=ann.capture(folder,b,level,True)
            except ValueError as exc:
                failed.append(dict(level=level,reason=str(exc)))
                continue
            for r in records:
                f=r['frame']
                im=acquire.images(folder,r)
                screen(home,folder,r,im,compare=False)
                paired.validate(r)
                a,past,old,_,_=read_geo(folder,-f)
                x,prior,new,_,_=read_geo(folder,f)
                need(old['sources']['depth']==new['sources']['depth'],'depth drift')
                keep=(x[...,0]>0)
                r['before']=old
                r['rejected']=int(((a[...,0]>0)&~keep).sum())
                r['added']=int(((a[...,0]==0)&keep).sum())
                r['unequal_kept']=int((np.any(a!=x,axis=2)&keep).sum())
                print(level,r['play'],'D',old['D'],new['D'],'Derr',old['mismatch_D'],new['mismatch_D'],
                      'Verr',old['mismatch_V'],new['mismatch_V'],'delta retained',r['unequal_kept'],flush=True)
                if effect:
                    r['impact']=compare_effect(home,im,(a,past),(x,prior))
                    print('impact',r['impact']['count'],r['impact']['decisive'],r['impact']['before_peak'],flush=True)
                rows.append(r)
    need(e.verify(home)==info,'installation drift')
    save(out,dict(model=info['spec']['sha256'],package=info['package'],meta=info['spec'],
          files=info['files'],rows=rows,failed=failed,development=True,accepted=False))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('output')
    p.add_argument('--effect',action='store_true')
    a=p.parse_args()
    if not a.output.isalnum():raise ValueError('label')
    run(a.model.resolve(),WORK/(a.output+'.json.gz'),a.effect)
