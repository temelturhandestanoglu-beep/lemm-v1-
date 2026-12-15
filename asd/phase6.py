"""Incomplete catalog experiment. All data synthetic, Windows CI only."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import os

from compare import keys,rows
from experiment import lab,TARGETS
from phase2 import recording,checked
from phase4 import compile_db
from f_scenarios import METHODS,setup,exam,stage_indices,simulation
from f_select import library,plan,require
from ue_fixture import fixture
import f_recipe


IDENTITY=sha256(b'ASD-lab-v1 synthetic renderer, revision 1, Windows SM6').digest()
TRAIN_SEED=108163
TARGETS_ORDER=tuple(TARGETS)


def witness(raw):
    require(len(raw)%764==0,'G width')
    return {raw[i:i+764] for i in range(0,len(raw),764)}


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def capture(name,schedule,pairing,*,pixels=None):
    """Independent WARP caller. The raw witness is written after each success."""
    path=Path(name+'.txt')
    require((pairing is None)!=(pixels is None),'one PS source required')
    if pixels is None:
        pixels=[pairing[v] for v,_ in schedule]
    require(len(pixels)==len(schedule),'pixel schedule count')
    lines=[f'{len(schedule)} 24']+[f'{v} {state} {p}' for (v,state),p in zip(schedule,pixels)]
    path.write_text('\n'.join(lines)+'\n',encoding='ascii')
    db=Path(name+'.sodb').resolve()
    require(not db.exists(),'stale capture')
    with recording(db):
        response=checked(lab,'f-ref',path)
    require(f'D REFERENCE count={len(schedule)} depthBits=24' in response,'capture incomplete')
    raw=Path(name+'.txt.raw').read_bytes()
    require(len(raw)==764*len(schedule) and len(witness(raw))==len(schedule),'repeated reference')
    compile_db(name,len(schedule)+2,True)
    return raw


def catalog():
    entries=[]
    vs=[]
    ps=[]
    for i in range(8):
        root=Path(f'shaders/d{i}.rs').read_bytes()
        for stage,dest in [('vs',vs),('ps',ps)]:
            data=Path(f'shaders/d-{stage}{i}.bin').read_bytes()
            dest.append(data)
            entries.append((stage,data,root))
    require(len({r for s,b,r in entries})==1,'one shared signature required')
    return sorted(entries,key=lambda t:sha256(t[1]).digest()),vs,ps


def controls(cache,entries,profile,approved,known):
    def reject(label,*args):
        try:
            plan(*args)
        except ValueError as e:
            print('F REJECT',label,str(e))
            return
        raise ValueError('failed to reject '+label)
    reject('stale revision',cache,entries,sha256(b'other version').digest(),32,profile,approved)
    reject('unapproved',cache,entries,IDENTITY,32,profile,bytes(32))
    reject('absent profile',cache,entries,IDENTITY,32,None,approved)
    reject('missing both',None,entries,IDENTITY,12)
    reject('duplicate shader',cache,entries+[entries[0]],IDENTITY,32)
    reject('undersized exact budget',cache,entries,IDENTITY,31,profile,approved)
    reject('changed catalog',cache,entries[1:],IDENTITY,32,profile,approved)
    reject('bad cache',cache[:-1],entries,IDENTITY,32,profile,approved)
    reject('oversize',cache,entries,IDENTITY,129)
    # An independently trusted digest must reject even a coherent alternative profile.
    _,build=library(entries,IDENTITY)
    altered=f_recipe.dump(b''.join(known),build)
    reject('other well-formed profile',cache,entries,IDENTITY,32,altered,approved)
    # With an insufficient reserve no speculative subset is silently installed.
    a=plan(cache,entries,IDENTITY,32)
    b=plan(cache,entries,IDENTITY,39,profile,approved,32)
    require(a==b,'reserve fallback changed base')
    print('F FALLBACK baseline=32 limit=39 identical_batch=1')


def candidates(entries,cache,reordered,profile):
    approved=sha256(profile).digest()
    print('F PROFILE bytes',len(profile),'sha256',approved.hex())
    require(all(blob not in profile and root not in profile for _,blob,root in entries),
            'unexpected payload')
    result={}
    for label,limit in METHODS.items():
        has_profile=label[0] in 'TUP'
        def make(data,local):
            return plan(None if label[0]=='T' else data,local,IDENTITY,limit,
                        profile if has_profile else None,approved if has_profile else None,
                        limit-8 if label[0]=='P' else None)
        batch,bodies=make(cache,entries)
        require((batch,bodies)==make(reordered,list(reversed(entries))),'input-order dependence')
        require(len(bodies)==len(set(bodies.values()))==limit,(label,'size'))
        result[label]=batch,set(bodies.values())
    controls(cache,entries,profile,approved,result['S12'][1])
    require(result['U32'][1]==result['S12'][1]|result['T26'][1],'union')
    require(result['P104'][1]==result['N96'][1]|result['T26'][1],'protected union')
    print('F PLAN order_invariant=14, no reference schedule provided to selector')
    return result


def measure(name,reference):
    data={}
    for target in TARGETS_ORDER:
        raw=keys(name,target)
        baseline=keys('f-empty',target)
        require((baseline<=raw if reference else not raw&baseline),('baseline',name,target))
        normalized=raw-baseline
        vals=rows(f'{name}-{target}.psdb',
                  'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON v.keyid=k.keyid')
        vals=[(k,t,b) for k,t,b in vals if k not in baseline]
        require(all(b for k,t,b in vals) and len({(k,t) for k,t,b in vals})==len(vals)
                and Counter(k for k,t,b in vals)==Counter({k:2 for k in normalized}),
                (name,target,'empty, duplicate or missing value'))
        payloads={(k,t,sha256(b).digest()) for k,t,b in vals}
        require(len(payloads)==2*len(normalized) and {k for k,_,_ in payloads}==normalized,
                (name,target,'payload coverage'))
        data[target]=(normalized,payloads)
    return data


def stage(label,batch,count):
    name='f-'+label
    path=Path(name+'.batch')
    with path.open('xb') as stream:
        stream.write(batch)
    output=checked(lab,'d-import',path,name+'.sodb')
    require(f'D IMPORT count={count}' in output and output.count('roundtrip=ok')==count,label)
    Path(name+'.batch.sha256').write_text(digest(path),encoding='ascii')
    path.unlink()
    compile_db(name,count)
    data=measure(name,False)
    require(all(len(k)==count for k,v in data.values()),(name,'unexpected compiler alias'))
    return data


def seal(candidate):
    h=sha256()
    for label in sorted(METHODS):
        h.update(label.encode('ascii'))
        h.update(sha256(candidate[label][0]).digest())
        h.update(b''.join(sorted(candidate[label][1])))
        for suffix in ['.sodb']+[f'-{t}.psdb' for t in TARGETS_ORDER]:
            h.update(bytes.fromhex(digest('f-'+label+suffix)))
    return h.hexdigest()


def score(route,schedule,mapping,candidate,actual):
    name='f-probe-'+route
    raw=capture(name,schedule,mapping)
    native=witness(raw)
    ref=measure(name,True)
    require(len(native)==38 and all(len(k)==38 for k,v in ref.values()),'expected 38 distinct keys')
    first={raw[i:i+764] for i in range(0,8*764,764)}
    initial=candidate['S12'][1]
    require(len(initial&native)==12,'supplied set changed')
    for label,(_,offer) in candidate.items():
        matched=native&offer
        for target,(wanted,v) in ref.items():
            provided,b=actual[label][target]
            common=wanted&provided
            require(len(common)==len(matched) and len(v&b)==2*len(common),
                    (name,label,target,'count or content did not track raw witness'))
            # Per-key check. Two opaque values must agree for each matched key.
            require({z for z in v if z[0] in common}=={z for z in b if z[0] in common},
                    (name,label,target,'value differs'))
        print(f'F COVER {route} {label} candidates={len(offer)} required=38 matched={len(matched)} '
              f'new={len(matched-initial)} missing={len(native-offer)} extra={len(offer-native)} '
              f'first8={len(first&offer)} families=3 values_per_family={2*len(matched)}')
    require(len(native&candidate['N96'][1])==30,'known pairs only')
    require(len(native&candidate['U128'][1])==(30 if route=='swap' else 38),'upper bound')


def main():
    require(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS')=='true','research branch only')
    print('F START')
    f_recipe.selftest()
    entries,vs,ps=catalog()
    pairing,known,teacher=setup(TRAIN_SEED)
    pairs=[(v,ps[pairing[i]]) for i,v in enumerate(vs)]
    require(pairing!=list(range(8)),'ordered shader pair leak')
    print('F INPUT seed',TRAIN_SEED,'visible=6 hidden=2 known=12 training=26 overlap=6')
    cache,_=fixture(sorted(known),pairs,60001)
    reordered,_=fixture(sorted(known),pairs,60002)
    capture('f-empty',[],pairing)
    # The only independent trace permitted before sealing is the training trace.
    raw=capture('f-training',sorted(teacher),pairing)
    _,build=library(entries,IDENTITY)
    profile=f_recipe.dump(raw,build)
    require(f_recipe.dump(raw+raw,build)==profile,'training deduplication')
    candidate=candidates(entries,cache,reordered,profile)
    require(candidate['T26'][1]==witness(raw),'training route reconstruction')
    actual={tag:stage(tag,batch,len(bodies)) for tag,(batch,bodies) in candidate.items()}
    require(actual['T26']==measure('f-training',True),'teacher transfer mismatch')
    for target in TARGETS_ORDER:
        for axis in [0,1]:
            get=lambda tag:actual[tag][target][axis]
            require(get('S12')<get('N24')<get('N32')<get('N40')<get('N48')<get('N96'),'baseline subset')
            require(get('N32')<get('P40')<get('P104') and get('N96')<get('P104'),'displacement')
            require(get('N96')|get('T26')==get('P104'),'reserve content')
            require(get('S12')|get('T26')==get('U32'),'combined content')
    print('F TRANSFER raw=26 keys_per_target=26 values_per_target=52 verified=3')
    locked=seal(candidate)
    print('F SEALED candidate_sets',len(candidate),'digest',locked)
    # Only now derive the holdout from the workflow run ID. It cannot
    # influence the selector, which does not use the environment or files.
    seed=int(os.environ['GITHUB_RUN_ID'])
    print('F HOLDOUT seed',seed)
    for tag,schedule in exam(known,seed).items():
        score(tag,schedule,stage_indices(pairing,known,tag),candidate,actual)
    require(seal(candidate)==locked,'candidates modified during holdout')
    print('F IMMUTABLE',locked)
    simulation()
    print('F PASS synthetic coverage, no driver cache lookup or frame measurement')


if __name__=='__main__':
    main()
