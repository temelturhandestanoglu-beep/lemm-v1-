"""Separate the ages, parent effects and cases with full and partial weight."""
from functools import lru_cache
from statistics import mean
from itertools import product
import replay
from summary import D, E, groups, read, sha, write
from orchardplan import PLAN
from nulllight import AGES, METRICS, SURFACES, EVENTS

NAMES = ('V3','shield','ellipse','helium','horizon','galena','umber','prizm','amber','iris','topaz','cairn','talus','mica','shale','flint','slate','jasper','chert','reed','willow','larch','alder','elm','cedar','pine','spruce','hazel','holly','aspen','rowan',*PLAN)


def load_rows():
    decoder=replay.records
    prior,parser=decoder.variants,decoder.parsed
    phases=('centre','band','nullspace','gap','spectrum','support','lock','grove','crown','glade','bough','orchard')
    try:
        decoder.variants={k:tuple(groups[k][1].split()) for k in phases}
        decoder.parsed=lru_cache(None)(replay.read)
        data=decoder.gather(phases)[0][3]
    finally:
        decoder.variants,decoder.parsed=prior,parser
    paths=[f'{k}-{net}.txt' for k in phases for net in decoder.nets]
    inputs={f:sha(E/f) for f in paths}
    rows={}
    for name in NAMES:
        row=rows[name]={}
        for k in product(decoder.nets,SURFACES,EVENTS):
            entry=data[name][k]
            assert entry['pixels']==77044 and abs(mean(entry[a] for a in AGES)-entry['first6'])<1.e-10
            row['/'.join(k)]={f:entry[f] for f in METRICS}
    return inputs,rows


def run(check):
    inputs,rows=load_rows()
    assert len(inputs)==24 and all(check['files'][k]['hash']==h for k,h in inputs.items())
    old=read('boughlight')['rows']
    for name in NAMES[:-4]:assert old[name]==rows[name]
    report={}
    for name,row in rows.items():
        stats=report[name]={}
        for k in ('first6',*AGES,'temporal','chroma','peak'):
            values={c:r[k] for c,r in row.items()}
            base=rows['V3']
            worse={c:v-base[c][k] for c,v in values.items()}
            worst=max(worse,key=worse.get)
            stats[k]=dict(avg=mean(values.values()),worse=sum(v>1.e-10 for v in worse.values()),
                          better=sum(v< -1.e-10 for v in worse.values()),worst=worst,
                          maximum=max(values.values()),delta=worse[worst])
            orig=check['scores']['light18'][name].get(k)
            if orig:
                assert orig['n']==18
                assert abs(stats[k]['avg']-orig['avg'])<1.e-12
                assert stats[k]['worse']==orig['V3']['worse']
                assert stats[k]['better']==orig['V3']['better']
        if name in PLAN:
            parent=rows['galena']
            # Galena is a comparison, not a parent.
            stats['vs_galena']={k:sum(v[k]!=parent[c][k] for c,v in row.items())for k in AGES}
            stats['groups']={surf:dict(avg=mean(v['first6'] for c,v in row.items() if c.split('/')[1]==surf),
                worse=sum(v['first6']>base[c]['first6']+1.e-10 for c,v in row.items() if c.split('/')[1]==surf))
                for surf in SURFACES}
    for plain,safe in (('olive','cherry'),('plum','quince')):
        report[safe]['difference']={k:{c:r[k]-rows[plain][c][k]for c,r in rows[safe].items()}
                                    for k in (*AGES,'first6','peak','temporal')}
    inputs.update({k:sha(D/k)for k in ('orchardlight.py','orchardplan.py','evidence/boughlight.json','nulllight.py')})
    return dict(inputs=inputs,rows=rows,report=report)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    obj=run(read('orchard_motion'))
    write('orchardlight',obj)
    for n,r in obj['report'].items():
        print(n,*[round(r[k]['avg'],6) for k in ('first6',*AGES)],
              r['first6']['worse'],r['first6']['worst'],r.get('vs_galena',{}))
