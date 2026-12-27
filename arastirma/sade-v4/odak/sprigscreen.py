"""Stress the final, jointly optimized trials at the same centres and amplitudes."""
import sys
import numpy as np
from summary import D,sha,read,write
from sprigcarry import bank,cell,v3,delta,matrix,sc,carry
import sprigjoint

def measure(a,b,x,y):
    p,q=cell.encode(x),cell.encode(y)
    ok=delta(a,b)==0
    rows={}
    for k,mask,arr in (('raw',ok,delta(x,y)*255.),('colour',ok,delta(p,q)),
                       ('rgb',(a==b).all(-1),abs(q-p).max(-1))):
        val=arr[mask]
        bad=val>1.+1.e-10
        rows[k]=dict(stable=len(val),over=bad.sum(0).tolist(),peak=val.max(0).tolist(),
            worst=np.flatnonzero(mask)[np.argmax(val,0)].tolist())
    return rows

def run():
    joint=read('sprigjoint')
    sprigjoint.verify(joint)
    laws={'original':('base',sprigjoint.sc.weight())}
    for label,trial in joint['trials'].items():
        t=trial[-1]
        laws[label]=(label.split('/')[0],np.array(t['weights']))
    p=bank.samples()
    assert bank.digest(p)==bank.PIN
    def evaluate(pts):
        z=pts/1020.
        x,p,q=z[:,:,1,1].transpose(1,0,2)
        m=matrix(x,p,q)
        out=[]
        for k,w in laws.values():
            e,_,y=sc.outputs(m,x,p,q,'signed',w)
            out.append(carry(q,e,y,k))
        return cell.encode(v3(z)),np.stack(out,1)
    first,base=evaluate(p)
    data={}
    for tag,moves in zip(bank.CASES,bank.MOVES,strict=True):
        values=[]
        for move in moves:
            u=p.copy()
            u[:,1:,1,1]+=move
            values.append(evaluate(u))
        b,y=map(np.concatenate,zip(*values,strict=True))
        data[tag]=measure(np.tile(first,(6,1)),b,np.tile(base,(6,1,1)),y)
        old=read('sprigcarry')['events'][tag]
        for k,t in data[tag].items():
            assert t['stable']==old[k]['stable']and t['over'][0]==old[k]['over'][0]
    return dict(inputs={k:sha(D/k)for k in ('sprigscreen.py','test_sprigscreen.py','sprigjoint.py','evidence/sprigjoint.json')},
                names=list(laws),results=data)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run()
    if '--rerun'in sys.argv:write('sprigscreen',doc)
    else:assert doc==read('sprigscreen')
    print(doc['names'])
    for k,t in doc['results'].items():
        for f,row in t.items():print(k,f,row['over'],np.round(row['peak'],4))
