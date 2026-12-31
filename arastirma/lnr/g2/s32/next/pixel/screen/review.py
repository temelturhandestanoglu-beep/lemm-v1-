"""Standalone, private review pages. Raw game data never leave the local folder."""
from pathlib import Path
import argparse,base64,json,math,shutil,zlib
import numpy as np
from . import acquire as a
from identity import sha

DISPLAY=('X','r42','r50','r52','Y','s32','g32','F','mean','zero','one','shuffle','center','nores','R')


def pack(array):
    return base64.b64encode(zlib.compress(np.ascontiguousarray(array).tobytes(),3)).decode('ascii')


def keyframes(records):
    paired=[i for i,r in enumerate(records) if r['lighting']=='single']
    choices=paired or list(range(len(records)))
    def order(i):
        r=records[i]
        return r['level'],r['play']
    def gain(i,suffix):
        m=records[i]['metrics']
        return m['X_'+suffix]-m['Y_'+suffix]
    sort=sorted(choices,key=lambda i:(gain(i,'T'),*order(i)))
    turns=[]
    for j in range(1,len(records)):
        p,q=records[j-1:j+1]
        if (p['level'],p['lighting'])!=(q['level'],q['lighting']):continue
        if not (p.get('camera') and q.get('camera')):continue
        v,w=[np.subtract(k['camera'][3:6],k['camera'][:3]) for k in (p,q)]
        dt=q['time']-p['time']
        if dt<=0:continue
        length=np.linalg.norm(v)*np.linalg.norm(w)
        if length<=1e-12:continue
        angle=math.acos(np.clip(float(v@w)/length,-1,1))
        turns.append((-angle/dt,*order(j),j))
    return dict(best=sort[-1],middle=sort[len(sort)//2],worst=sort[0],
                disputed=min(paired,key=lambda i:(-abs(gain(i,'T')-gain(i,'L')),*order(i))) if paired else None,
                turn=min(turns)[-1] if turns else None)


def trace_data(d,y,y0):
    from measure2 import _carry,_timeline
    age,old=_carry(d,_timeline(d),True)
    direction=old-d['t0']
    norm=np.linalg.norm(direction,axis=-1)
    stable=~d['changed'].astype(bool)&(abs(d['t']-d['t0']).max(-1)<=1e-5)
    valid=stable&(age>0)&(norm>=.02)
    weight=((y-y0)*direction).sum(-1)/np.maximum(norm,.02)
    return np.where(valid,weight,np.nan).astype('<f4')


class Movie:
    def __init__(self,path,model,label):
        self.path=Path(path).absolute()
        if self.path.parent.resolve()!=a.WORK.resolve() or self.path.suffix!='.html':
            raise ValueError('private .work HTML only')
        if self.path.exists() or self.path.is_symlink():raise FileExistsError(self.path)
        self.records=[]
        self.frames=[]
        self.model=sha(model)
        self.label=label

    def add(self,rec,images,t,gate,traces=None):
        h,w=t.shape[:2]
        if any(v.dtype!=np.uint8 or v.shape!=(h,w,3) for v in images.values()):
            raise ValueError('aligned RGB8 required')
        self.records.append(rec)
        view={key:pack(images[key]) for key in DISPLAY if key in images}
        self.frames.append(dict(w=w,h=h,views=view,
            target=pack(t.astype('<f4')),gate=pack(gate.mean(-1).astype('<f4')),
            maps={k:pack(v) for k,v in (traces or {}).items()},
            level=rec['level'],mode=rec['lighting'],play=int(rec['play']),tick=int(rec['tick'])))

    def save(self):
        payload=dict(frames=self.frames,labels=keyframes(self.records),model=self.model,label=self.label)
        data=json.dumps(payload,ensure_ascii=True,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
        base=(a.HERE/'review.html').read_text()
        if base.count('__BUNDLE__')!=1:raise ValueError('viewer template')
        doc=base.replace('__BUNDLE__',data).encode()
        if shutil.disk_usage(a.WORK).free<len(doc)+60*1024**2:raise OSError('low space')
        with self.path.open('xb') as f:f.write(doc)


def synthetic(movie,path,index):
    from field import stage
    import torch,pnet,radiance,fast,spatial
    from game.proof import codes,floats
    torch.set_num_threads(1)
    if index not in range(8):raise ValueError('development indices 0..7')
    d=stage.sequence('dev',index)
    m=pnet.load(path)
    x=floats(codes(np.concatenate([d['x'],d['x0']])))
    n=len(x)//2
    q=pnet.maps(m,x)
    methods=dict(X=x,Y=(x+q['delta']).clip(0,1))
    for op in ('mean','zero','one','shuffle','center'):
        methods[op]=pnet.infer(m,x,op)
    if m.version>=20:methods['nores']=pnet.infer(m,x,'nores')
    for k in ('r42','r50','r52','s32','g32','F'):
        if k in ('r42','r50','r52'):p=a.ROOT/f's32/next/models/{k}.lnr'
        elif k=='F':p=a.ROOT/'models/fast.g2'
        else:p=a.candidate(k)[1]
        if sha(p)!=a.PINS[k]:raise ValueError('wrong comparison weight')
        if k.startswith('r'):methods[k]=radiance.infer(radiance.load(p),x)
        else:methods[k]=spatial.predict((fast.decode if k=='F' else spatial.decode)(p.read_bytes()),x)
    encoded={k:codes(v) for k,v in methods.items()}
    traces={k:trace_data(d,floats(v[:n]),floats(v[n:])) for k,v in encoded.items()}
    for j,t in enumerate(d['t']):
        scores={k+'_T':float(np.abs(floats(encoded[k][j])-t).mean()) for k in ('X','Y')}
        scores.update(X_L=scores['X_T'],Y_L=scores['Y_T'])
        rec=dict(level='field/'+stage.p.recipe('dev',index)['family'],lighting='physical',play=j,tick=j,metrics=scores)
        movie.add(rec,{k:v[j] for k,v in encoded.items()},t,q['gate'][j],{k:v[j] for k,v in traces.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--index',type=int,default=0)
    args=p.parse_args()
    a.WORK.mkdir(exist_ok=True,parents=True)
    page=Movie(args.output,args.model,args.model.stem)
    synthetic(page,args.model,args.index)
    page.save()
