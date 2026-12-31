"""One real pre-HUD sample at natural resolution, private Xvfb only. No FPS claim."""
from pathlib import Path
import argparse,tempfile,shutil
import numpy as np
import gprobe as obs
from gprobe import g,WORK,proof,need,digest,sha,codes,floats

def test(model,out,width):
    if width not in (1920,2560):raise ValueError('natural resolution')
    h=width*9//16
    e=g.components()
    label=model.parent.name if model.name=='model.lnr' else model.stem
    home=e.install(model,label)
    info=e.verify(home)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root=Path(tmp)
        folder=root/'run'
        if shutil.disk_usage(WORK).free<width*h*56+12*1024**2:raise OSError('low space')
        with e.g.display(e.g.env(e.SDK,root/'server'),root/'display',width+32,h+32) as display:
            g.launch(home,folder,display,'map-easy/easy',ball='orange',
                     width=width,height=h,min_play=3,route=2,high=3)
        stats=proof.performance(folder)
        trace=proof.rows(folder)
        play=trace[trace['play']==1]
        row=play[2]
        f=int(row['frame'])
        r=dict(model=info['spec']['sha256'],shader=info['spec']['source']['game/filter.h'],
               files=info['files'],package=info['package'],width=width,height=h,stats=stats,
               ordinal=3,frame=f,ticks=play['tick'].astype(int).tolist(),hashes={},functional_only=True)
        need(row['applied']==1 and (width,h)==(row['w'],row['h']),'activation')
        def load(k):
            name=folder/(str(f)+k)
            r['hashes'][k]=sha(name)
            dtype,c=('u1',4) if k.endswith('.rgba') else ('<f4',4)
            return np.fromfile(name,dtype).reshape(h,width,c)[::-1]
        x,y,z,p=[load(k+'.rgba') for k in 'XYZP']
        now,prev=[load(k) for k in ('.now','.prev')]
        x3,y3=x[...,:3],y[...,:3]
        r['alpha']=bool(np.array_equal(x[...,3],y[...,3]))
        r['screen']=bool(np.array_equal(z[...,:3],p[...,:3]))
        r['black']=not bool(x3.any())
        r['validD']=int((now[...,0]>0).sum())
        r['projected']=int((now[...,3]>0).sum())
        r['visible_center']=int(((x3!=y3).any(-1)&(y3==z[...,:3]).all(-1))[h//4:3*h//4,width//4:3*width//4].sum())
        cpu=obs.cpu(home,floats(x3),now,prev)
        err=abs(codes(cpu).astype('i2')-y3).max(-1)
        r['cpu']=dict(peak=int(err.max()),mean=float(err.mean()),over1=int((err>1).sum()),
           border=int(max(err[[0,-1]].max(),err[:,[0,-1]].max())),
           corners=int(err[np.ix_([0,h-1],[0,width-1])].max()),
           seams=int(max(err[:,::32].max(),err[::32].max())),center=int(err[h//4:3*h//4,width//4:3*width//4].max()))
        r['ok']=bool(r['alpha'] and r['screen'] and not r['black'] and r['validD'] and
                     r['projected'] and r['visible_center']>=64 and r['cpu']['peak']<=1)
        need(e.verify(home)==info,'changed installation')
        obs.save(out,r)
        print({k:v for k,v in r.items() if k not in ('stats','hashes','files')},flush=True)
        return r

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('output')
    p.add_argument('width',type=int)
    args=p.parse_args()
    if not args.output.isalnum():raise ValueError('output label')
    test(args.model.resolve(),WORK/(args.output+'.json.gz'),args.width)
