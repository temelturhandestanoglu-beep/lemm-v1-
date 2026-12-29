"""Distinct clean controls for fixed Surface and Apply programs. No model or game."""
import csv
import json
from pathlib import Path
import sys

import numpy as np
from halo223 import REF, WEIGHTS, controls, program, run, sha, source, ydiff
from depth223 import programs

SEED=700327
TAGS='wire hair rim metal wet sun bloom fire neon fog smoke subtitle menu cross map stone cloth skin foliage two emissive-edit'.split()


def make():
    rng=np.random.default_rng(SEED)
    y,x=np.indices((65,97))
    for tag in TAGS:
        noise=rng.random(y.shape)
        phase=rng.uniform(0.,6.)
        for t in range(8):
            dx=x-47.4-.25*t
            dy=y-32
            d=dx-.27*np.abs(dy)+1.7*np.cos(y/11.+phase)
            f=np.where((d<0)[...,None],[.09,.14,.17],[.59,.56,.49])
            def paint(amount,rgb):
                q=np.broadcast_to(np.clip(amount,0,1),d.shape)[...,None]
                return f*(1-q)+np.array(rgb)*q
            if tag=='wire':
                f=paint(1-np.abs(dx+.38*dy),[.91,.52,.73])
            elif tag=='hair':
                strand=d+np.sin(.22*dy+.18*t)*1.6
                f=paint(.68*np.exp(-((strand%3.6-1.8)/.57)**2)*(abs(d)<11),[.95,.86,.44])
            elif tag=='rim':
                f=paint(np.exp(-((d+1.)/1.8)**2),[1.,.89,.65])
            elif tag=='metal':
                f=paint((np.cos(dx*.48+dy*.05)*.5+.5)**14*(d<0),[.89,.93,.98])
            elif tag=='wet':
                f=paint((dy>0)*np.exp(-((dx+5*np.sin(y*2.4))/6)**2)*noise,[.82,.92,.98])
            elif tag=='sun':
                f=paint(8.3-np.hypot(dx-11,dy+7),[1.,.98,.78])
            elif tag=='bloom':
                f=paint(.75*np.exp(-((dx-5)**2+(dy+8)**2)/190),[.94,.68,.22])
            elif tag=='fire':
                f=paint(np.maximum(dy+23,0)/22*np.exp(-((dx+5*np.sin(y*.27-t*.6))/9)**2)*(.4+noise),[1.,.47,.075])
            elif tag=='neon':
                f=paint(1.62-abs(np.maximum(abs(dx)*.65,abs(dy))-10),[.17,1.,.79])
            elif tag=='fog':
                f=paint(.35+.20*np.sin(y*.11+dx*.04),[.76,.81,.94])
            elif tag=='smoke':
                f=paint((.29+.49*noise)*np.exp(-((dx-6*np.sin(dy/8+t*.29))**2+dy**2)/295),[.28,.26,.24])
            elif tag=='subtitle':
                f=paint((abs(dx)<34)&(y>48)&(y<59)&((x%7==0)|(y==49)|(y==54))&(x%7<5),[.97,.97,.97])
            elif tag=='menu':
                f=paint(.90*((x<22+t*6)&(y>10)&(y<55)),[.12,.14,.24])
                f=paint((x>4)&(x<18+t*6)&(y%7<2)&(y>12)&(y<52),[.75,.86,.93])
            elif tag=='cross':
                f=paint(((x==48)&(abs(dy)<9))|((y==32)&(abs(x-48)<9)),[.68,1.,.09])
            elif tag=='map':
                r=np.hypot(x-76,y-17)
                f=paint(r<12,[.07,.22,.15])
                f=paint((abs(r-12)<1)|((r<12)&((x+y+t)%7<2)),[.89,.89,.89])
            elif tag=='stone':
                f=paint((d<0)*(.13+noise*.3+.4*((x+5*(y//9))%14==0)),[.53,.45,.39])
            elif tag=='cloth':
                f=paint((d<0)*(.52+.19*np.cos(x*np.pi)+.16*np.sin(y*2.5)),[.29,.18,.44])
            elif tag=='skin':
                f=paint((dx*dx*.7+dy*dy*.5<247)*(.84+.04*noise-.14*np.sin(dx/8)),[.88,.59,.44])
            elif tag=='foliage':
                f=paint(np.sin(dx*.64)*np.cos(dy*.51)+.26*noise,[.29,.47,.09])
            elif tag=='two':
                f=paint((d>6)&(d<27),[.16,.12,.10])
            elif tag!='emissive-edit':
                raise ValueError(tag)
            f=np.rint(f*255)/255
            c=f*np.array([1.037,1.02,.985])+[.015,.009,.017]
            if tag=='emissive-edit':
                c+=((d<0)&(d>=-4))[...,None]*np.array([.27,.25,.24])
            c=np.rint(np.clip(c,0,1)*255)/255
            yield tag,t,np.dstack((f,-np.ones_like(d))).astype('f'),np.dstack((c,((x+3*y+t)%256)/255)).astype('f')


def test(out):
    old=list(controls(22301))
    unique={sha(f.tobytes()+u.tobytes()) for _,f,c,u,*_ in old}
    raw=list(make())
    f=np.stack([r[2] for r in raw])
    u=np.stack([r[3] for r in raw])
    hashes=[sha(a.tobytes()+b.tobytes()) for _,_,a,b in raw]
    if len(unique)!=15 or len(set(hashes))!=len(raw) or unique.intersection(hashes):
        raise ValueError('duplicate source')
    meta=dict(tool=sha(Path(__file__).read_bytes()),reference=REF,seed=SEED,
              old_unique=len(unique),old_count=len(old),repeats=2,inputs=hashes,shaders={})
    product,d=programs(REF)
    if source()!=product:
        raise ValueError('different reference')
    arms={'product':product,**{a:program(a) for a in 'ABC'},'D':'#define SCREEN_RADIUS 18\n'+d}
    rows=[]
    for entry in ['Surface','Apply']:
        def pair(name,shader):
            m={}
            data=run(f,u,entry=entry,shader=shader,metadata=m)
            if not np.isfinite(data).all() or data.tobytes()!=run(f,u,entry=entry,shader=shader).tobytes():
                raise ValueError('unstable readback')
            meta['shaders'][entry+'-'+name]=m
            return data
        c=u
        if entry=='Apply':
            anchor='dot(EdgeLine(int2(id.xy),f,a.rgb,false),luma)'
            if product.count(anchor)!=1:
                raise ValueError('missing conversion')
            c=pair('conversion',product.replace(anchor,'dot(a.rgb,luma)'))
        for name,shader in arms.items():
            k=pair(name,shader)
            err=ydiff(k,c)
            for i,(tag,t,_,_) in enumerate(raw):
                changed=np.any(k[i].view('u4')!=c[i].view('u4'),axis=2)
                rows.append(dict(entry=entry,arm=name,scene=tag,frame=t,changes=int(changed.sum()),
                           alpha=int((k[i,...,3]!=u[i,...,3]).sum()),peak=float(abs(k[i]-c[i]).max()),
                           H=float(np.maximum(err[i],0).sum()),D=float(np.maximum(-err[i],0).sum()),
                           jump=float(np.abs(err[i]-err[i-1]).max()) if t else None,
                           C=sha(c[i].tobytes()),K=sha(k[i].tobytes())))
            bad=[r for r in rows if r['entry']==entry and r['arm']==name and (r['changes'] or r['alpha'])]
            print(entry,name,len(bad),'failed',sorted({r['scene'] for r in bad}),flush=True)
    out.mkdir(exist_ok=True,parents=True)
    with (out/'controls.csv').open('w',newline='') as stream:
        table=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        table.writeheader()
        table.writerows(rows)
    failed=any(r['changes'] or r['alpha'] for r in rows)
    meta.update(verdict='KALDI' if failed else 'local controls only',csv=sha((out/'controls.csv').read_bytes()))
    (out/'controls.json').write_text(json.dumps(meta,indent=2)+'\n')
    return int(failed)


if __name__=='__main__':
    raise SystemExit(test(Path(sys.argv[1])))
