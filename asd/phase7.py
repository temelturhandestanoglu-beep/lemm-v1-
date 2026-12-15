"""Signature-gated local-only candidate expansion on an extra unseen schedule."""
from hashlib import sha1,sha256
from pathlib import Path
import os

from experiment import lab,TARGETS
from phase2 import checked
from phase6 import IDENTITY,TRAIN_SEED,catalog,stage,capture,measure,witness,digest
from f_scenarios import setup,exam,stage_indices
from f_select import plan,require
from g_select import local
from ue_fixture import fixture
from ue_shaders import pixel
from packages import kits
from shaders import run

BUDGETS=(104,128,160)


def links():
    dxc,_=kits()
    src=Path('shaders/g-bad.hlsl')
    code=pixel(0)
    require('COLOR0' in code,'negative shader control')
    src.write_text(code.replace('COLOR0','NORMAL0'),encoding='ascii')
    run(dxc,['/nologo','/T','ps_6_0','/E','main'],src,src.with_suffix('.bin'))
    response=checked(lab,'g-check',dxc.parent/'dxcompiler.dll')
    allowed=set()
    for row in response.splitlines():
        if row.startswith('G LINK '):
            _,_,vs,ps=row.split()
            allowed.add((bytes.fromhex(vs),bytes.fromhex(ps)))
    require(len(allowed)==64 and 'G PAIRS compatible=64 rejected=8' in response,'reflection gate')
    return allowed


def make(entries,cache,shuffled,allowed):
    a=plan(cache,entries,IDENTITY,96)
    base=(a[0],set(a[1].values()))
    low=local(cache,entries,IDENTITY,allowed,160,3)
    require(low[:2]==base and low[2]=='pair-limit','product overflow fallback')
    low=local(cache,entries,IDENTITY,allowed,99)
    require(low[:2]==base and low[2]=='no-round','partial pairing round')
    try:
        local(cache,entries,IDENTITY,set(),160)
    except ValueError as e:
        require('compatible pairs' in str(e),'unrelated gate error')
    else:
        raise ValueError('accepted missing reflection evidence')
    print('G BOUNDS cap=3 kept=96 budget=99 kept=96 empty_evidence=rejected')
    output={'N96':base}
    for n in BUDGETS:
        batch,raw,reason=local(cache,entries,IDENTITY,allowed,n)
        require(reason=='expanded' and len(raw)==n,'budget')
        require((batch,raw,reason)==local(shuffled,list(reversed(entries)),IDENTITY,allowed,n),
                'pair expansion depends on order')
        output['G'+str(n)]=batch,raw
    return output


def fingerprint(proposals):
    packed=''.join(digest('f-'+label+suffix) for label in proposals
                   for suffix in ['.sodb']+[f'-{t}.psdb' for t in TARGETS])
    h=sha256(packed.encode('ascii'))
    for label,(batch,offer) in proposals.items():
        h.update(label.encode('ascii'))
        h.update(sha256(batch).digest())
        h.update(b''.join(sorted(offer)))
        require(Path('f-'+label+'.batch.sha256').read_text(encoding='ascii')==sha256(batch).hexdigest(),
                'compiled candidate differs from reconstructed batch')
    return h.hexdigest()


def main():
    require(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS')=='true','research branch only')
    print('G START')
    entries,vs,ps=catalog()
    allowed=links()
    expected={(sha1(v).digest(),sha1(p).digest()) for v in vs for p in ps}
    require(allowed==expected,'link ID domain')
    Path('g-links.txt').write_text(''.join(f'{a.hex()} {b.hex()}\n' for a,b in sorted(allowed)),encoding='ascii')
    pairing,known,_=setup(TRAIN_SEED)
    pairs=[(v,ps[pairing[i]]) for i,v in enumerate(vs)]
    left,right=[fixture(sorted(known),pairs,i)[0] for i in (771,772)]
    proposals=make(entries,left,right,allowed)
    # Only local shader catalog, verified linkage and the twelve supplied
    # rows went into proposals. No profile or preceding held-out trace.
    data={'N96':measure('f-N96',False)}
    for n in BUDGETS:
        label='G'+str(n)
        data[label]=stage(label,proposals[label][0],n)
    lock=fingerprint(proposals)
    print('G SEALED',lock)
    for target in TARGETS:
        for part in (0,1):
            a,b,c,d=[trial[target][part] for trial in data.values()]
            require(a<b<c<d,'new combinations displaced earlier outputs')
    seed=int.from_bytes(sha256(('G-phase'+os.environ['GITHUB_RUN_ID']).encode()).digest()[:8],'little')
    schedule=exam(known,seed)['free']
    print('G HOLDOUT seed',seed)
    seen=sorted({i for i,_ in known})
    absent=sorted(set(range(8))-set(seen))
    reference={}
    for route in ('fresh','swap','reuse'):
        pairs=stage_indices(pairing,known,route)
        if route=='reuse':
            # An important failure case. New VS stages reuse already seen PS stages.
            for i,j in zip(absent,seen):
                pairs[i]=pairing[j]
        name='g-ref-'+route
        raw=capture(name,schedule,pairs)
        native=witness(raw)
        reference[route]=native
        actual=measure(name,True)
        require(len(native)==38,'G reference count')
        for label,(_,offer) in proposals.items():
            overlap=len(offer&native)
            for t in TARGETS:
                k,v=data[label][t]
                x,y=actual[t]
                require(len(x)==38 and len(k&x)==overlap and len(v&y)==2*overlap,
                        ('G comparison',label,t))
                require({r for r in v if r[0] in x}=={r for r in y if r[0] in k},'G payload mismatch')
            print(f'G COVER {route} {label} candidates={len(offer)} required=38 matched={overlap} '
                  f'missing={len(native-offer)} extra={len(offer-native)} families=3 values_per_family={2*overlap}')
        require(len(native&proposals['N96'][1])==30,'G expected gap')
        require(len(native&proposals['G160'][1])==(30 if route=='reuse' else 38),'G scope limit')
    require(len(set.intersection(*reference.values()))==30,'G reference separation')
    require(lock==fingerprint(proposals),'G mutated after sealing')
    print('G PASS synthetic pairing experiment only')


if __name__=='__main__':
    main()
