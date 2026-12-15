"""Stress limits for one 8 VS x 8 PS x 16 state fixture. No game estimates."""
from hashlib import sha256
from random import Random
from pathlib import Path
from struct import pack
import os
import time

from experiment import TARGETS,lab
from phase2 import checked
from phase4 import compile_db
from phase6 import catalog,TRAIN_SEED,IDENTITY,capture,measure,witness,digest
from f_select import materialize,require,library
from f_scenarios import setup,exam
from ue_fixture import fixture
from ue28 import parse


def sets(cache,allowed):
    seen={(r.vs,r.ps) for r in parse(cache)}
    require(len(seen)==6 and seen<=allowed and len(allowed)==64,'I linkage domain')
    v0={v for v,p in seen}
    p0={p for v,p in seen}
    require(len(v0)==len(p0)==6,'I six independent pairs')
    forward=seen|{(v,p) for v,p in allowed if v not in v0}
    both=forward|{(v,p) for v,p in allowed if p not in p0}
    require(len(forward)==22 and len(both)==34,'I fixture domain')
    return {label:{(v,p,x) for v,p in group for x in range(16)}
            for label,group in [('I352',forward),('I544',both),('I1024',allowed)]}


def stress(label,chosen,local):
    start=time.perf_counter()
    count=len(chosen)
    require(count in (352,544,1024) and label==f'I{count}','I limit')
    batch=bytearray(pack('<I',count))
    raw=set()
    for key in sorted(chosen):
        item=materialize(key,local)
        require(len(batch)+4+len(item)<=16*1024*1024,'I byte limit')
        raw.add(item[-764:])
        batch+=pack('<I',len(item))+item
    require(len(raw)==count,'matrix duplicate')
    path=Path(label+'.batch')
    with path.open('xb') as f:
        f.write(batch)
    dest=label+'.sodb'
    response=checked(lab,'i-stress',path,dest)
    require(f'I validated raw roundtrips={count}' in response,'I decode mismatch')
    print(f'I MATERIALIZE {label} bytes={len(batch)} seconds={time.perf_counter()-start:.4f} '
          f'batch_sha256={digest(path)}')
    path.unlink()
    compile_db(label,count)
    data=measure(label,False)
    for k,v in data.values():
        require(len(k)==count and len(v)==2*count,('unanticipated compiler alias',label))
    return raw,data


def holdouts(seed,mapping,known):
    rng=Random(seed)
    # Reuse the same 30 states on six supplied pairs. Only the last two
    # pairs change. Split vertices and pixels so the reverse case can
    # represent a single VS serving two different PS.
    ordinary=exam(known,seed)['free']
    base=sorted({i for i,v in known})
    hidden=sorted(set(range(8))-set(base))
    keep=[(i,mapping[i],s) for i,s in ordinary if i in base]
    rng.shuffle(base)
    for label,a,b in [('forward',hidden,base[:2]),('reverse',base[:2],hidden),
                      ('recombine',base[:2],base[2:4])]:
        extra=[(a[j],mapping[b[j]],s) for j in range(2) for s in rng.sample(range(16),4)]
        plan=keep+extra
        require(len(set(plan))==len(plan)==38,'I holdout route')
        tuples=sorted({(i,p) for i,p,v in plan})
        # Reference program takes the actual VS index, state and independent PS index.
        yield label,rng.sample(plan,38),len(tuples)


def seal(results):
    h=sha256()
    for label,(raw,_) in results.items():
        h.update(label.encode('ascii'))
        h.update(b''.join(sorted(raw)))
        for suffix in ['.sodb']+[f'-{t}.psdb' for t in TARGETS]:
            h.update(bytes.fromhex(digest(label+suffix)))
    return h.hexdigest()


def main():
    require(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS')=='true','research branch only')
    print('I START')
    entries,vs,ps=catalog()
    local,_=library(entries,IDENTITY)
    allowed={tuple(bytes.fromhex(x) for x in row.split())
             for row in Path('g-links.txt').read_text(encoding='ascii').splitlines()}
    mapping,known,_=setup(TRAIN_SEED)
    cache,_=fixture(sorted(known),[(v,ps[mapping[i]]) for i,v in enumerate(vs)],55120)
    candidates=sets(cache,allowed)
    results={k:stress(k,states,local) for k,states in candidates.items()}
    for t in TARGETS:
        for part in (0,1):
            a,b,c=[r[1][t][part] for r in results.values()]
            require(a<b<c,'I missing compiled subset')
    locked=seal(results)
    print('I SEALED',locked)
    seed=int.from_bytes(sha256(('I-matrix'+os.environ['GITHUB_RUN_ID']).encode()).digest()[:8],'little')
    print('I HOLDOUT seed',seed)
    spans=[]
    for tag,plan,pair_count in holdouts(seed,mapping,known):
        require(pair_count==8,'I holdout pairs')
        name='i-ref-'+tag
        # A slot-wise lookup is required: the same vertex may serve multiple pixel stages.
        raw=capture(name,[(i,state) for i,p,state in plan],None,
                    pixels=[p for i,p,state in plan])
        native=witness(raw)
        spans.append(native)
        reference=measure(name,True)
        for label,(offer,data) in results.items():
            match=len(native&offer)
            expected=38 if (tag=='forward' or label=='I1024' or
                            (tag=='reverse' and label=='I544')) else 30
            require(match==expected,'I intended change not observed')
            for t in TARGETS:
                k,v=data[t]
                x,y=reference[t]
                require(len(x)==38 and len(x&k)==match and len(y&v)==2*match,'I reference keys or values')
                require({r for r in v if r[0] in x}=={r for r in y if r[0] in k},'I content mismatch')
            print(f'I COVER {tag} {label} candidates={len(offer)} required=38 matched={match} '
                  f'missing={38-match} extra={len(offer)-match} families=3 values_per_family={2*match}')
    require(len(set.intersection(*spans))==30 and locked==seal(results),'I baseline or seal')
    print('I PASS finite synthetic matrix only')


if __name__=='__main__':
    main()
