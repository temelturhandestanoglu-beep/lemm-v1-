"""Audit each temporal component instead of averaging growth with decay."""
from statistics import mean
from functools import lru_cache
import json
import replay
from summary import D,E,sha,groups,read,write

def run():
    decoder=replay.records
    prior,parser=decoder.variants,decoder.parsed
    keys=('centre','jointfit','tonal','flow','band')
    try:
        decoder.variants={k:tuple(groups[k][1].split())for k in keys}
        decoder.parsed=lru_cache(None)(replay.read)
        rows,parts=decoder.gather(keys)
    finally:
        decoder.variants,decoder.parsed=prior,parser
    check=read('band_motion')
    files=[g+'-'+net+'.txt'for g in keys for net in decoder.nets]
    hashes={f:sha(E/f)for f in files}
    assert all(check['files'][f]['hash']==h for f,h in hashes.items())
    names=['V3','shield','relief','ochre','axial',*groups['band'][1].split()]
    result={}
    for name in names:
        runs=result[name]={}
        for net in decoder.nets:
            for rate in (30,45,60,90):
                k=(net,0,rate,0)
                current=rows[2][name][k]
                pairs=parts[0][net,rate,name]
                keep={m:current[m]for m in ('trail','fluct','chroma','age1','age2','age3','tail')}
                keep.update({m:pairs[m] for m in ('inner_growth','inner_decay','inner_flip','edge_growth',
                                                    'edge_decay','edge_flip','growth','decay','flip')})
                assert abs(keep['fluct']-sum(keep[m]for m in ('growth','decay','flip')))<1.e-10
                runs[net+'/'+str(rate)]=keep
        for metric in keep:
            values=[v[metric]for v in runs.values()]
            ref=[v[metric]for v in result['V3'].values()]
            items=check['scores']['dark'][name]
            if metric in items:
                expected=items[metric]['V3']['worse']
            else:
                items=check['steps']['dark'][name]
                expected=items[metric]['worse']
            assert abs(mean(values)-items[metric]['avg'])<1.e-12
            assert sum(a>b+1.e-10 for a,b in zip(values,ref))==expected
    return dict(inputs={**hashes,'bandtail.py':sha(D/'bandtail.py'),'band_motion.json':sha(E/'band_motion.json')},
                rows=result)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run()
    write('bandtail',doc)
    for n,r in doc['rows'].items():
        print(n,*[round(r['alt/90'][k],5)for k in ('age1','age2','age3','tail','growth','decay','flip')])
