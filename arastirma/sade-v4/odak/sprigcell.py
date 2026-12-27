"""Isolate the phase of the three integer channels from the learned grey shift."""
from pathlib import Path
import sys
import numpy as np
from summary import D,read,write,sha
import cell
import sprigfit as s
from arborstep import matrix,bank,v3,protect
from nullprobe import delta
from lockfit import stages,stats,margin,STAGES
from arborfit import gf,pool

RULES=('sum','split')
METHODS=('signed','linear')
def sources():
    return {**s.sources(),**{p:sha(D/p) for p in ('sprigcell.py','test_sprigcell.py','evidence/sprigfit.json',
           'evidence/sprigstep.json','cell.py','arborstep.py','nullprobe.py','test_nullprobe.py','../koruma/quiet/quiet.py')}}

def code(q,e,kind):
    if kind=='sum':return cell.nearest(255.*q+255.*e)
    if kind=='split':return cell.nearest(255.*q)+cell.nearest(255.*e)
    raise KeyError(kind)

def store(q,e,y,kind):
    lo,hi=cell.bounds(q)
    a,b=q+lo,q+hi
    target=cell.opp(code(q,e,kind))
    k=cell.joint(y*255.,cell.encode(a),cell.encode(b),target)
    k=np.where((y==q).all(-1,keepdims=True),cell.encode(q),k)
    u=cell.carry(y,k,a,b)
    assert np.all((a<=u)&(u<=b))and np.array_equal(cell.encode(u),k)
    return u,k,target

def outputs(m,x,p,q,mode,w):
    e=s.segments(p-x,mode)@w[16:]
    z=(m@w[:16])[:,None]+(e-e.mean(1,keepdims=True))
    y=q+protect(q,z)
    return e,z,y

def events(mode,w):
    pts=bank.samples()
    assert bank.digest(pts)==bank.PIN
    def evaluate(patches):
        f=patches/1020.
        x,p,q=f[:,:,1,1].transpose(1,0,2)
        e,z,y=outputs(matrix(x,p,q),x,p,q,mode,w)
        return cell.encode(v3(f)),{key:store(q,e,y,key)for key in RULES}
    ctrl,ref=evaluate(pts)
    data={}
    for key,moves in zip(bank.CASES,bank.MOVES,strict=True):
        rows={k:[]for k in RULES}
        for move in moves:
            u=pts.copy()
            u[:,1:,1,1]+=move
            v,trial=evaluate(u)
            good=delta(ctrl,v)==0
            for k in RULES:
                a,b,c=ref[k]
                x,y,z=trial[k]
                raw=delta(x,a)*255.
                ideal=abs(z-c).max(1)
                shown=delta(y,b)
                altered=((cell.opp(b)!=c)|(cell.opp(y)!=z)).any(1)
                assert np.all((shown<=1)|altered|(ideal>1))
                rows[k].append(np.stack([good,raw>1.+1.e-10,ideal>1,shown>1,altered,shown],1))
        out=data[key]={}
        for k,v in rows.items():
            g,r,i,j,a,y=np.concatenate(v).T
            out[k]=dict(n=len(g),stable=int(g.sum()),ideal_all=int(i.sum()),over=int((g*r).sum()),
             ideal=int((g*i).sum()),inexact=int((g*a).sum()),new=int((g*j).sum()),peak=int(y[g>0].max()),
             conflict=int((g*j*a).sum()),raw_at_new=int((g*r*j).sum()))
    return data

def run(folder):
    old=read('sprigfit')
    s.verify(old)
    rows=list(gf.data(folder))
    trials={}
    for mode in METHODS:
        for level in (7.46,7.43):
            t=old['experiments'][mode]['trials'][str(level)][-1]
            assert t['passed']
            w=np.asarray(t['weights'])
            scores={k:{j:[]for j in STAGES} for k in RULES}
            for m,ref in rows:
                x,p,q,n1,n3=ref
                e,z,y=outputs(m,x,p,q,mode,w)
                np.testing.assert_allclose(stats(y,x,q,n1,n3),t['measures']['projected'][len(scores['sum']['raw'])],atol=1.e-10,rtol=0.)
                for k,sc in scores.items():
                    u,b,d=store(q,e,y,k)
                    out=list(stages(q,u-q))
                    out[0]=q+z
                    np.testing.assert_array_equal(out[5],b/255.)
                    for name,v in zip(STAGES,out,strict=True):sc[name].append(stats(v,x,q,n1,n3).tolist())
            slacks={k:margin(sc,np.array([[level,14.03,1.94]]))[0].tolist()for k,sc in scores.items()}
            data=events(mode,w)
            trials[mode+'/'+str(level)]=dict(stages=scores,slack=slacks,events=data)
            for k in RULES:
                print(mode,level,k,np.round(slacks[k],5),pool(scores[k]['stored']).round(5),
                    *[(z[k]['ideal_all'],z[k]['over'],z[k]['new'])for z in data.values()],flush=True)
    return dict(pins=sources(),phase=0,tiles=96,trials=trials)

def verify(doc):
    assert doc['pins']==sources()and doc['phase']==0 and doc['tiles']==96 and len(doc['trials'])==4
    old=read('sprigfit')
    ctrl=read('gladeprobe')['ordinary']['results']
    for name,row in doc['trials'].items():
        mode,level=name.split('/')
        w=np.asarray(old['experiments'][mode]['trials'][level][-1]['weights'])
        assert row['events']==events(mode,w)
        for k in RULES:
            np.testing.assert_allclose(margin(row['stages'][k],np.array([[float(level),14.03,1.94]]))[0],row['slack'][k],atol=1.e-10,rtol=0.)
            for tag,d in row['events'].items():assert d[k]['stable']==ctrl[tag]['100']['0']['all']['stable']

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run(Path(sys.argv[1]))if len(sys.argv)>1 else read('sprigcell')
    verify(doc)
    if len(sys.argv)>1:write('sprigcell',doc)
