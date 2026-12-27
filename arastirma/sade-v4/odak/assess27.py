"""Same-address comparison of post-freeze trials against Filament. Never substitutes control pixels."""
from pathlib import Path
import sys
import numpy as np
from summary import read,D,sha
from wirejump27 import events
from audit26 import save
import matrix26 as m
from rivetmatrix27 import better
import rerunlantern27 as r


def addresses(v3,base,new):
    a,b=events(v3,base),events(v3,new)
    return dict(added=(b&~a).sum(1).tolist(),gone=(a&~b).sum(1).tolist(),both=(a&b).sum(1).tolist(),
                clean_delta=int(np.any(base[1]!=new[1],axis=2).sum()))


def collect(root):
    compiled=read('rivet27stats')['capture']['generated']
    doc=read('fener27b_score')
    prior=read('lantern27_score')
    record=read('fener27b_record')
    pins=['assess27.py','test_assess27.py','rivetmatrix27.py','wirejump27.py','rerunlantern27.py']
    pins+=['evidence/'+s+'.json'for s in ('lantern27_score','fener27b_score','fener27b_record','rivet27stats','rb27a_matrix')]
    r.verify(doc,prior)
    m.require(doc['record_sha256']==sha(D/'evidence/fener27b_record.json'))
    m.require(record['files']==doc['files']and record['methods']==r.select(doc['methods']))
    rows=doc['records']
    ns=doc['live'][1:]
    m.require(ns==['rivet','latch','tenon'])
    for method in record['methods'][1:]:m.match(method,compiled)
    results={n:m.aggregate(rows,n,prior['records'])for n in ('V3','echo','filament',*ns)}
    changes={}
    for net in r.R.NETS:
        def blocks(folder,item,names):
            path=root/folder/'run'/(net+'.bin')
            m.require(sha(path)==item['files'][net]['trace'])
            return r.B.blocks(path,names)
        for (u,p),(v,q)in zip(blocks('lantern27a',prior,prior['names']),blocks('fener27b',doc,doc['live']),strict=True):
            m.require(u==v and np.array_equal(p[0],q[0]))
            tag=net+'/'+u
            out=changes[tag]={}
            rec=rows[tag]
            m.require(r.S.digest(p[-1])==rec['sha']['filament'])
            for name,arm in zip(ns,q[1:],strict=True):
                m.require(r.S.digest(arm)==rec['sha'][name])
                z=out[name]=addresses(q[0],p[-1],arm)
                for key,n in (('added',name),('gone','filament')):
                    m.require(sum(z[key])+sum(z['both'])==rec['regressions'][n]['new']['scene_colour'])
                z['versus_filament']=better(rec['means'][name],rec['means']['filament'])
                z['same']=np.array_equal(arm,p[-1])
    m.require(len(changes)==8)
    return dict(sources={k:sha(D/k)for k in pins},results=results,changes=changes)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    save(D/'evidence/assess27.json',collect(Path(sys.argv[1])))
