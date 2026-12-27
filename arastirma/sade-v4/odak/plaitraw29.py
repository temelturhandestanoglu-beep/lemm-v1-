"""Diagnostic scores only. The original support gate is separate and remains binding."""
import json,sys
from pathlib import Path
import numpy as np
import phaseveilscore as s
import wallreader as wr
import plait29 as p
import blockrisk25 as b
from audit26 import save
from matrix26 import require,SHADERS
from summary import read,D,sha

def collect(original,new):
    cap=json.loads((new/'record.json').read_bytes())
    require(cap['sources']==p.sources())
    for key in p.NAMES:
        for leaf in ('v.comp',*SHADERS):
            k=key+'/'+leaf
            require(sha(new/k)==cap['generated'][k])
    old=read('surface_orchard')
    ref=read('shuttle28_old')['records']
    result={}
    for net in wr.NETS:
        def raw(path,doc,n):
            q=wr.checked((path/(net+'.bin')).read_bytes(),doc['files'][net]['trace'])
            return wr.blocks(q,n)
        for (case,prev),(name,a) in zip(raw(original,old['capture'],7),raw(new,cap,4),strict=True):
            tag=net+'/'+case
            require(name==case and np.array_equal(prev[4],a[0]))
            require(all(np.array_equal(x[1],a[0,1]) for x in a))
            require(s.digest(prev[0])==ref[tag]['sha']['V3'])
            sample={'V3':prev[0],**dict(zip(p.NAMES,a,strict=True))}
            record=s.analyse(b.cs.old.coordinates(case),sample)
            require(record['means']['V3']==ref[tag]['means']['V3'])
            result[tag]=record
            print(tag,[record['regressions'][n]['new']['scene_colour']for n in p.NAMES[1:]],flush=True)
    require(result.keys()==ref.keys())
    return dict(design='diagnostic only, original support test failed for the batch',strength=3.,
                sources={k:sha(D/k)for k in ('plaitraw29.py','phaseveilscore.py','wallreader.py','plait29.py',
                         'evidence/surface_orchard.json','evidence/shuttle28_old.json')},
                capture=cap,records=result)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    save(D/'evidence/plaitraw29.json',collect(*map(Path,sys.argv[1:])))
