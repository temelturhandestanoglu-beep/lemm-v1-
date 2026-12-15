"""Held-out reuse. Synthetic material groups are hints, not UE assets."""
from collections import defaultdict
from hashlib import sha1,sha256
from pathlib import Path
from random import Random
from statistics import mean
import os

from experiment import TARGETS
from f_scenarios import setup,exam,index
from f_select import choose,require,library
from ue28 import parse
from ue_fixture import fixture
from phase6 import IDENTITY,TRAIN_SEED,catalog,stage,measure,capture,witness
from phase7 import fingerprint,make
from h_budget import POLICIES,ROUTES,allocate,pack_batch


def groups(visible,vertices,pixels,seed):
    rng=Random(seed)
    old={p for v,p,s in visible}
    labels={}
    for pool in (set(vertices)-{v for v,p,s in visible},set(pixels)-old,old):
        for i,key in enumerate(rng.sample(sorted(pool),len(pool))):
            labels[key]=i%2
    return labels


def probes(mapping,known,vs,ps,labels,seed):
    """Three different uses of the same two unobserved VS, plus a control."""
    schedule=exam(known,seed)['free']
    seen=sorted({i for i,v in known})
    absent=sorted(set(range(8))-set(seen))
    rng=Random(seed^0x879)
    for tag in ROUTES:
        pairing=list(mapping)
        if tag=='reuse-free':
            for i,p in zip(absent,rng.sample([mapping[j] for j in seen],2)):
                pairing[i]=p
        elif tag!='paired':
            for i in absent:
                pool=[mapping[j] for j in seen if
                      (labels[ps[mapping[j]]]==labels[vs[i]])==(tag=='reuse-in')]
                require(len(pool)==3,'invalid reuse population')
                pairing[i]=rng.choice(pool)
        yield tag,schedule,pairing


def simulate():
    # A second seed range. Group assignment and route sampling are independent
    # until a conditioned test explicitly requests an in/out-of-group partner.
    table=defaultdict(list)
    v=[sha1(f'v{i}'.encode()).digest() for i in range(8)]
    p=[sha1(f'p{i}'.encode()).digest() for i in range(8)]
    allowed={(a,b) for a in v for b in p}
    for k in range(1024):
        pairing,known,_=setup(150000+k)
        fixed=set(index(known,v,p,pairing))
        base=choose(fixed,(),96)
        labels=groups(fixed,v,p,210000+k)
        offers={m:allocate(base,allowed,None if m.startswith('flat') else labels,m) for m in POLICIES}
        orphan={(a,b,s) for a,b in allowed if a in labels and b not in {y for x,y,z in fixed}
                for s in range(16)}
        offers['G160']=base|orphan
        require(len(offers['G160'])==160 and all(offers['G160']<offers[m] for m in POLICIES
                                             if m.endswith('184')),'H baseline')
        for route,schedule,tr in probes(pairing,known,v,p,labels,430000+k):
            want=set(index(schedule,v,p,tr))
            for mode,offer in offers.items():
                table[route,mode].append(len(want&offer))
    for (route,mode),x in table.items():
        print('H SIM',route,mode,f'n={len(x)} mean={mean(x):.3f} min={min(x)} max={max(x)}')
    for route in ROUTES:
        for cap in (160,184):
            a,b=(table[route,kind+str(cap)] for kind in ('hint','flat'))
            d=[x-y for x,y in zip(a,b)]
            print('H DELTA',route,cap,f'mean={mean(d):.3f} win={sum(x>0 for x in d)} '
                  f'equal={d.count(0)} loss={sum(x<0 for x in d)}')


def main():
    require(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS')=='true','research branch only')
    print('H START')
    entries,v,p=catalog()
    # Reuse the recorded compatibility matrix from this run. No test route provided.
    allowed={tuple(bytes.fromhex(x) for x in row.split())
             for row in Path('g-links.txt').read_text(encoding='ascii').splitlines()}
    pairing,known,_=setup(TRAIN_SEED)
    pairs=[(v0,p[pairing[i]]) for i,v0 in enumerate(v)]
    a,b=[fixture(sorted(known),pairs,i)[0] for i in (9771,9772)]
    g=make(entries,a,b,allowed)['G160']
    proposals={'G160':g}
    local,_=library(entries,IDENTITY)
    vs,ps=([sha1(x).digest() for x in stages] for stages in [v,p])
    visible={(r.vs,r.ps,r.perm) for r in parse(a)}
    labels=groups(visible,vs,ps,20983)
    base=choose(visible,(),96)
    data={'G160':measure('f-G160',False)}
    for mode in POLICIES:
        selected=allocate(base,allowed,None if mode.startswith('flat') else labels,mode)
        proposals[mode]=pack_batch(selected,local)
        data[mode]=stage(mode,proposals[mode][0],len(selected))
        if mode.endswith('184'):
            require(g[1]<proposals[mode][1],'displaced raw record')
            for t in TARGETS:
                require(all(data['G160'][t][i]<data[mode][t][i] for i in (0,1)),'displaced AMD key or value')
    locked=fingerprint(proposals)
    print('H SEALED',locked)
    seed=int.from_bytes(sha256(('H-blind'+os.environ['GITHUB_RUN_ID']).encode()).digest()[:8],'little')
    print('H HOLDOUT seed',seed)
    for route,schedule,selected in probes(pairing,known,vs,ps,labels,seed):
        name='h-ref-'+route
        native=witness(capture(name,schedule,selected))
        actual=measure(name,True)
        for label,(_,offer) in proposals.items():
            common=len(offer&native)
            for t in TARGETS:
                k,blobs=data[label][t]
                x,y=actual[t]
                require(len(x)==38 and len(k&x)==common and len(blobs&y)==2*common,'H mismatch')
                require({r for r in blobs if r[0] in x}=={r for r in y if r[0] in k},'H payload changed')
            print(f'H COVER {route} {label} candidates={len(offer)} required=38 matched={common} '
                  f'missing={38-common} extra={len(offer)-common} families=3 values_per_family={2*common}')
        require(len(g[1]&native)==(38 if route=='paired' else 30),'H reference condition')
    require(locked==fingerprint(proposals),'H mutation')
    simulate()
    print('H PASS synthetic pairing only')


if __name__=='__main__':
    main()
