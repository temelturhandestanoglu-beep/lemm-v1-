"""Rank complete open-suite trials before generating Cut. No raw Cut or Drift input is used."""
import argparse
from pathlib import Path
import review31 as base
from audit26 import save
from summary import D,sha,read
from matrix26 import require,SHADERS
from progress28 import KEYS,steps,stat,total

PLAN='58bba254795cb0eff18ced2ad2300b5515720f24cdb57d5cc902acb84a4084b7'
ARMS={'pawl33':('pawl','ratchet','axle'),'rudder34':('rudder','skeg','tiller')}
ORDER=sum(ARMS.values(),())

def rank(values):
    require(tuple(values)==ORDER and all(len(v)==4 and all(type(x)is int and x>=0 for x in v)for v in values.values()))
    return min(ORDER,key=values.get)

def rows(doc):
    require(tuple(doc['groups'])==base.GROUPS and doc['strength']==3. and doc['scope']=='development')
    require(tuple(len(g['records'])for g in doc['groups'].values())==base.COUNTS)
    return {kind+'/'+label:r for kind,g in doc['groups'].items()for label,r in g['records'].items()}

def assess(doc,n):
    group=rows(doc)
    raw=list(group.values())
    x=doc['totals'][n]
    require(sum(r['n']for r in raw)==x['centres']==613080)
    require(steps(raw,n)==x['steps'] and total(raw,n,'halo')==x['halo'])
    require(all(x['means'][k]==stat(raw,n,k)for k in KEYS))
    require(x['loss']==[tag for tag,r in group.items()if any(
        r['values'][n]['means'][k]>r['values']['V3']['means'][k] for k in KEYS)])
    return base.order(x,max(g['results'][n]['worst_step']['pixel']['delta']for g in doc['groups'].values()))

def selection(root):
    require(sha(D/'SELECT34.md')==PLAN)
    pins={k:sha(D/k)for k in ('SELECT34.md','select34.py','test_select34.py','CUT33-PLAN.md','cut33.py','test_cut33.py')}
    def get(k):
        path='evidence/'+k+'.json'
        pins[path]=sha(D/path)
        return read(k)
    scores={}
    programs={}
    common=None
    for family,names in ARMS.items():
        trial=get(family+'_review')
        part=get(family+'_44')
        for doc in (trial,part):
            require(all(sha(D/k)==v for k,v in doc['sources'].items()))
        require(trial['original44']==part['original44'] and
                tuple(part['groups'])==base.GROUPS[:4] and
                all(trial['groups'][k]==g for k,g in part['groups'].items()))
        stats=get(family+'stats')
        require(stats['strength']==3. and stats['frames']==768 and len(stats['differences'])==8)
        for result in stats['differences'].values():
            require(tuple(result)==names and all(v['outside']==v['bare']==0 for v in result.values()))
        ids=stats['capture']['generated']
        fields={key:(r['n'],r['values']['V3'],r['values']['shuttle'])for key,r in rows(trial).items()}
        if common is None:common=fields
        require(common==fields)
        for n in names:
            scores[n]=assess(trial,n)
            raw={k:ids[n+'/'+k]for k in ('v.comp',*SHADERS)}
            require(all(sha(root/family/n/k)==v for k,v in raw.items()))
            programs[n]=dict(family=family,source_sha256=raw['v.comp'],spv_sha256={k:raw[k]for k in SHADERS})
    pick=rank(scores)
    return dict(scope='Cut selection only',strength=3.,sources=pins,ranking=scores,
                programs=programs,selected=pick,selected_program=programs[pick])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    doc=selection(parser.parse_args().root)
    print(doc['ranking'],doc['selected'])
    save(D/'evidence/selection34.json',doc)
