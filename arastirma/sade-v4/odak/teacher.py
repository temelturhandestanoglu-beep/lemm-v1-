"""Select clipped brightness terms against a per-pixel oracle. No inference-time targets."""
import sys,json
from pathlib import Path
import numpy as np
import sparsegrey as sg,roomfit as rf,lockfit as fit,greybox,rgbprojection
from summary import D,read,write,sha

WIDTHS=(8,16,32)
SCALES=(.25,1.)

def pins():
    return {**rf.pins(),**greybox.inputs(),**{k:sha(D/k)for k in
            ('teacher.py','test_teacher.py','roomfit.py','evidence/greybox.json')}}

def design(x,p,q):
    a=sg.scalar(x,p,q)
    z=np.column_stack(list(a.values()))
    u,v=rgbprojection.bounds(q)
    lo=u.max(1,keepdims=True)
    hi=v.min(1,keepdims=True)
    # Every hidden term is legal on its own. The final combination is still
    # tested unclipped, projected and after each storage stage.
    names=[f'{scale}/{k}'for scale in SCALES for k in a]
    return names,np.column_stack([np.clip(scale*z,lo,hi)for scale in SCALES])

def omp(b,n):
    path=[]
    ids=[]
    for j in range(n):
        e=b.diagonal()[:-1].copy()
        correlation=b[:-1,-1].copy()
        if ids:
            t=b[:-1,ids]
            f=b[np.ix_(ids,ids)]
            e-=np.einsum('ij,ji->i',t,np.linalg.solve(f,t.T))
            correlation-=t@np.linalg.solve(f,b[ids,-1])
        scores=np.where(e>1.e-7,correlation**2/np.maximum(e,1.e-7),-1.)
        i=int(np.argmax(scores))
        assert i not in ids and scores[i]>0.
        ids.append(i)
        v=b[ids,-1]
        error=b[-1,-1]-v@np.linalg.solve(b[np.ix_(ids,ids)],v)
        path.append(dict(id=i,error=float(error)))
    return path

def run(folder):
    source=pins()
    controls=read('greybox')
    greybox.verify(controls)
    raw,diff=greybox.load(folder)
    lo,hi=greybox.bounds5(raw)
    targets=[]
    for level in greybox.LEVELS:
        row=controls['levels'][level]
        g,den=greybox.minimum(diff.sum(2),lo,hi,row['numerators'])
        targets.append(g/den/255.)
    goals=np.column_stack(targets)
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    refs=[]
    full=None
    pos=0
    for style in sg.calibration.STYLES:
        x,p,q,n1,n3=np.stack(sg.calibration.read(folder,style,paths))/255.
        assert len(x)==373248
        np.testing.assert_array_equal(q*255.,raw[pos:pos+len(q)])
        np.testing.assert_array_equal(np.stack([a*255.-q*255. for a in (n3,n1,x)]),diff[:,pos:pos+len(q)])
        refs.append((x,q,n1,n3))
        for j in range(0,len(q),16384):
            sl=slice(j,j+16384)
            names,m=design(x[sl],p[sl],q[sl])
            if full is None:full=np.empty((len(raw),len(names)))
            full[pos:pos+len(m)]=m
            pos+=len(m)
    assert pos==len(raw)
    a=full.T@full
    b=full.T@goals
    mat=np.block([[a,b],[b.T,goals.T@goals]])*(255.**2/len(raw))
    results={}
    for index,level in enumerate(greybox.LEVELS):
        labels=list(range(len(names)))+[len(names)+index]
        path=omp(mat[np.ix_(labels,labels)],max(WIDTHS))
        rec=results[level]=dict(path=path,models={})
        for width in WIDTHS:
            ids=[k['id']for k in path[:width]]
            batch=list(zip(np.split(full[:,ids],3),refs,strict=True))
            block=np.mean([rf.gram(m,r) for m,r in batch],axis=0)
            history=rf.trial(block,batch,float(level))
            last=history[-1]
            rec['models'][str(width)]=dict(names=[names[i]for i in ids],gram=block.tolist(),attempts=history)
            print(level,width,round(path[width-1]['error']**.5,5),len(history),last['passed'],
                  np.round(history[0].get('slack',[]),6),last.get('error',''),
                  np.round(np.sqrt(np.mean(np.square(last['measures']['stored']),axis=0)),6)
                  if last['passed']else None,flush=True)
    return dict(pins=source,phase=0,tiles=96,features=names,gram=mat.tolist(),levels=results)

def verify(doc):
    assert doc['phase']==0 and doc['tiles']==96 and doc['pins']==pins()
    b=np.array(doc['gram'])
    p=len(doc['features'])
    assert p==252 and b.shape==(p+2,p+2)
    for j,level in enumerate(greybox.LEVELS):
        z=doc['levels'][level]
        ii=list(range(p))+[p+j]
        path=omp(b[np.ix_(ii,ii)],max(WIDTHS))
        assert path==z['path'] and min(r['error'] for r in path)>0.
        assert abs(np.sqrt(b[p+j,p+j])-read('greybox')['levels'][level]['certificate']['rms'][3])<1.e-8
        for width in WIDTHS:
            rec=z['models'][str(width)]
            ids=[r['id'] for r in path[:width]]
            assert rec['names']==[doc['features'][i]for i in ids]
            m=np.array(rec['gram'])
            np.testing.assert_allclose(m[:width,:width],b[np.ix_(ids,ids)],atol=1.e-9,rtol=0.)
            h=rec['attempts']
            assert 1<=len(h)<=12
            goal=np.array([float(level),14.03,1.94])
            lim=goal.copy()
            for i,r in enumerate(h):
                try:s=sg.projection(m,list(range(width)),lim)
                except ValueError as exc:
                    assert r==dict(error=str(exc),levels=lim.tolist(),passed=False) and i+1==len(h)
                    break
                assert r['solve']==s
                w=np.rint(np.array(s['weights'])*8192.)/8192.
                np.testing.assert_array_equal(r['weights'],w)
                slack=fit.margin(r['measures'],goal[None,:])[0]
                assert slack.tolist()==r['slack'] and r['passed']==bool(slack.min()>=0.)
                assert not r['passed'] or i+1==len(h)
                lim=fit.tighten(lim,slack)
            assert h[-1]['passed'] or 'error'in h[-1] or len(h)==12

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('teacher',doc)
    else:verify(read('teacher'))
