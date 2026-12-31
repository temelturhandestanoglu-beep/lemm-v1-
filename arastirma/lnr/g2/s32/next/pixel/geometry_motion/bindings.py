"""Candidate-specific plans. A plan with no eligible families is NOT an examination."""
from pathlib import Path
import json
from sealed import digest
from reference import locks,geometry,bridge
from frontier import frozen
import gmnet as g
G=g.HERE

def context(candidate):
    from audit_gm import read,sha,require,OLD
    name=candidate['name']
    target=G/'models'/f'{name}.lnr'
    index=read(G/'experiments/lineage.json')
    train=frozen(name)
    rc=train['recipe']
    require(train['task']==candidate['task'] and train['model']==sha(target) and rc['parent']==g.PARENT_SHA
            and candidate['starting_model']==g.PARENT_SHA and rc['train']==index['train']['sha']
            and rc['dev']==index['dev']['sha'],'wrong training lineage')
    files={p.relative_to(G).as_posix():sha(p) for p in G.rglob('*')
           if p.is_file() and p.suffix in ('.py','.h','.cpp','.sh')}
    def tree(prefix):return digest({k:v for k,v in files.items() if k.startswith(prefix)})
    runtime=read(G/'live'/f'{name}.json.gz')
    require(runtime['meta']['sha256']==candidate['spec']['sha256']==sha(target)
            and runtime['package']==candidate['linux'] and candidate['shader']==candidate['windows']['shader'],
            'detached execution')
    raw=read(G/'measure/open.json.gz')
    exclusions={key:sorted({row['family'] for row in index[key]['families']}) for key in ('train','dev')}
    exclusions['regression']=sorted({v for row in raw['sets'].values() for v in row['rows']})
    exclusions['game']=sorted({r['stage'] for path in (G/'live').glob('*.json.gz')
        for seq in [read(path)] for r in seq.get('rows',[])+seq.get('matches',[]) if isinstance(r,dict) and 'stage' in r})
    exclusions['train_maps']=sorted(row['level'] for row in frozen('D26b')['recipe']['source']['supplement']['train_only'])
    exclusions['scenarios']=sorted(r['name'] for r in read(G/'scenarios/sweep.json.gz')['rows']['fp32'])
    exclusions['lineage']=digest(index)
    exclusions['previous_pixel']=sha(G.parent/'lock.json')
    pins=dict(weights=sha(target),model_format=sha(G/'gmformat.py'),shader=candidate['shader'],
              precision=digest(candidate['spec']['precision']),runtime=digest(runtime['files']),
              configuration=digest(runtime['meta']),generator=tree(('scenarios/','gmbank')),
              measurement=tree(('measure/','reference/','live/','audit_gm','bindings','records')),
              source=digest(dict(code=files,old=OLD,exclusions=exclusions)),
              geometry_contract=digest([sha(G/'GIRIS.md'),geometry.CONTRACT]),
              package=candidate['windows']['zip'],dependencies=digest(rc['source']))
    require(set(pins)==set(locks.PINS),'incomplete pins')
    return dict(binding=pins,excluded=exclusions,preregistration=sha(G/'ON-KAYIT.md'),
                domains={k:dict(plan=digest([k,pins,exclusions]),families=[],seal=None,consumed=False,
                                status='blocked_unopened') for k in locks.DOMAINS})

def development(target):
    root=geometry.WORK/'dev'
    # Explicitly opt in via a list of authorized dev capture directory names.
    path=root/'authorized.json'
    names=json.loads(geometry.private(path).read_bytes()) if path.is_file() else []
    if not isinstance(names,list) or any(not isinstance(k,str) or Path(k).name!=k or k in ('','.','..') for k in names):
        raise ValueError('invalid development selection')
    return bridge.evaluate([geometry.private(root/k) for k in names],target)
