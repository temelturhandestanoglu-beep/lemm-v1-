"""How many previous excess jumps disappear, and how many new ones appear?"""
from pathlib import Path
import sys
import numpy as np
from summary import D,read,sha
from audit26 import save
import blind26 as b
import phaseveilscore as s
from wirejump27 import events
from rivet27 import NAMES


def count(before,after,mask):
    pair={'before':before,'after':after,'old_only':before&~after,'added':after&~before}
    return {k:z[:,mask].sum(1).tolist()for k,z in pair.items()}


def collect(root):
    files=('rb26d_record','rb26d_score','rb27a_record','rb27a_score','wirejump27')
    paths=['evidence/'+p+'.json'for p in files]+['rivetsteps27.py','test_rivetsteps27.py','wirejump27.py','blind26.py']
    out={'sources':{k:sha(D/k)for k in paths},'records':{}}
    a,d=map(read,('rb26d_score','rb27a_score'))
    assert a['live']==['V3','pike','crest','filament']and d['live']==['V3',*NAMES[1:]]
    for folder,doc in [('rb26d',a),('rb27a',d)]:
        assert doc['record_sha256']==out['sources'][f'evidence/{folder}_record.json']
    for net in ('base','alt'):
        def blocks(folder,doc):
            source=root/folder/'run'/(net+'.bin')
            assert sha(source)==doc['files'][net]['trace']
            return b.blocks(source,doc['live'])
        for (case,p),(tag,q)in zip(blocks('rb26d',a),blocks('rb27a',d),strict=True):
            assert case==tag and np.array_equal(p[0],q[0])
            key=net+'/'+case
            row=out['records'][key]={}
            mask=b.groups(case)
            before=events(p[0],p[-1])
            assert s.digest(p[-1])==a['records'][key]['sha']['filament']
            assert before.sum()==a['records'][key]['regressions']['filament']['new']['scene_colour']
            for method,arm in zip(NAMES[1:],q[1:],strict=True):
                assert s.digest(arm)==d['records'][key]['sha'][method]
                after=events(q[0],arm)
                assert after.sum()==d['records'][key]['regressions'][method]['new']['scene_colour']
                row[method]={k:count(before,after,mask[k])for k in ('flat','wire','gaps','blue','red')}
    assert len(out['records'])==16
    return out


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    save(D/'evidence/rivetsteps27.json',collect(Path(sys.argv[1])))
