"""Repeat all old temporal and edge vetoes with P20 at runtime."""
from unittest.mock import patch
from assess import identity_scene as audit
from . import learn
from pnet import WORK,HERE
import numpy as np,json,pnet
from pbank import tag
from benefit import base
from sealed import digest

def run(kind):
    file=HERE/'wide/gate.json'
    w=json.loads(file.read_bytes())['weights']
    def pre(m,x,intervention='normal'):
        if intervention!='normal':raise ValueError('only P20')
        if x.ndim==3:return tuple(a[0] for a in pre(m,x[None]))
        stride=max(1,min(24,450000//((180+x.shape[1])*(180+x.shape[2]))))
        arrays=[]
        for i in range(0,len(x),stride):
            a=x[i:i+stride]
            q,local,wide=learn.parts(m,a)
            u=(q@q.new_tensor(w)).clamp(0,1)
            arrays.append((local+(u*wide)[...,None]).numpy())
        out=np.concatenate(arrays)
        return out-x,out
    with patch.object(pnet,'pre',pre):
        out=audit.run(learn.P17,kind)
    out.update(trunk=out['model'],gate=tag(file),adapter=tag(HERE/'wide/identity_test.py'))
    out['model']=out['sha256']=digest([out['trunk'],out['gate'],out['adapter']])
    return out
if __name__=='__main__':
    for k in ('temporal','geometry'):
        r=run(k)
        base.save(WORK/('wide/p20-'+k+'.json.gz'),r)
