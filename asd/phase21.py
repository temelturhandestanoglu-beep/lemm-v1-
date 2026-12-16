"""W1-W3. Historical source, trusted local receipt and simulated update matrix."""
from collections import Counter
from contextlib import closing
from dataclasses import replace
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3

from compare import ids, keys, fingerprints
from experiment import TARGETS, lab, plugin, soc, run
from phase4 import stored, values
from phase20 import original
from phase11 import BASE, check_desc, field
from u_library import digest, check
from v_source import EXE, BUILD, CACHE, LIB, DB, Blocked
from w_baseline import TAGS, ROOT, guard, input_files
from w_reuse import (CATALOG, FIXED, MARK, Device, bind, certify, identify, reuse,
                     validate, lab_build)

ALL = (*TAGS,*FIXED)


def data_paths(tag, target):
    if tag in TAGS:
        base = ROOT/('w-'+tag)
        return base/'derived.sodb',base/f'output-{target}.psdb'
    return ROOT/(tag+'.sodb'),ROOT/f'{tag}-{target}.psdb'


def original_bytes(p):
    # Closed CI products only. A previous SQLite reader can leave a shared
    # index and zero-length WAL. Never accept pending pages or journals.
    # Input folders still use v_source's stricter no-sidecar policy.
    for suffix in ('-wal','-journal'):
        side = Path(str(p)+suffix)
        check(not side.exists() or side.stat().st_size==0,'W uncheckpointed '+p.name)
    return p.read_bytes()


def device(target):
    ver,family,abi = TARGETS[target]
    return Device(target,family,abi,ver,digest(plugin(ver).read_bytes()).hex(),
                  digest(soc.read_bytes()).hex(),'lab-driver-A')


def staged_inputs(tag):
    if tag in TAGS:
        return input_files(tag)
    return {EXE:lab.read_bytes(), BUILD:MARK, DB:original(tag)}


def stage(root,files):
    root.mkdir()
    for rel,data in files.items():
        path = root/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    return root


def negative(reason,fn,*args):
    try:
        fn(*args)
    except Blocked as e:
        check(str(e)==reason,('W wrong block',reason,str(e)))
        return
    raise ValueError('W missed '+reason)


def mixtures(tmp,inputs):
    counts = Counter()
    for index,(active,m,l,c) in enumerate(product(TAGS,repeat=4)):
        f = {EXE:inputs[active][EXE],BUILD:inputs[m][BUILD],
             LIB:inputs[l][LIB],CACHE:inputs[c][CACHE]}
        root = stage(tmp/f'mix-{index}',f)
        if active==m==l==c:
            check(identify(root,active,'clear')==(active,(64,16)),'W complete')
            counts['correct']+=1
        elif m==l==c:
            negative('stale-revision',identify,root,active,'clear')
            counts['stale']+=1
        else:
            negative('no-unique-source',identify,root,active,'clear')
            counts['mixed']+=1
    check(counts==dict(correct=2,stale=2,mixed=12),'W mix counts')
    print('W1 MIX correct=2 mixed_blocked=12 rollback_blocked=2')
    cases = [
        ('wrong-exe',{EXE:inputs['u'][EXE]+b'!'}),
        ('unknown-profile',{BUILD:b'not in pinned set'}),
        ('unverified-db',{DB:inputs[FIXED[0]][DB]}),
        ('partial',{CACHE:None}),
        ('pending',{DB+'-wal':b'pending'}),
        ('cache-mutated',{CACHE:inputs['u'][CACHE][:-1]+bytes([inputs['u'][CACHE][-1]^1])})
    ]
    for name,change in cases:
        root = stage(tmp/name,{k:v for k,v in (inputs['u']|change).items() if v is not None})
        negative('no-unique-source',identify,root,'u','clear')
        print('W1 SOURCE blocked='+name)
    for tag in FIXED:
        root = stage(tmp/('same-'+tag),inputs[tag])
        other = next(k for k in FIXED if k!=tag)
        negative('stale-revision',identify,root,other,'clear')
    print('W1 DEPTH same_marker=1 stale_blocked=2')


def swapped(data,tmp,i):
    # Alter a disposable synthetic copy only. Permute two links without
    # changing the set of keys, counts, compiler identity or payloads.
    path = tmp/f'permuted-{i}.psdb'
    path.write_bytes(data)
    with closing(sqlite3.connect(path)) as db:
        pairs = db.execute('SELECT groupkeyid,valuekeyid FROM groups ORDER BY groupkeyid LIMIT 2').fetchall()
        (a,b),(c,d) = pairs
        check(a!=c and b!=d,'W permutation')
        db.execute('UPDATE groups SET valuekeyid=CASE WHEN groupkeyid=? THEN ? ELSE ? END '
                   'WHERE groupkeyid IN (?,?)',(a,d,b,a,c))
        db.commit()
    return original_bytes(path)


def compare_depth():
    a,b = FIXED
    check(fingerprints(a)==fingerprints(b) and len(fingerprints(a))==16,'W shared shaders')
    check(len(ids(a))==len(ids(b))==len(stored(a))==len(stored(b))==32 and
          len(stored(a)&stored(b))==16,'W different graphics')
    for target in TARGETS:
        check(keys(a,target)==keys(b,target) and len(keys(a,target))==32 and
              values(a,target)==values(b,target) and len(values(a,target))==64,'W compiled overlap')
        same = CATALOG['proofs'][a][target]['groups']==CATALOG['proofs'][b][target]['groups']
        print(f'W1 OVERLAP {target} shaders=16 stored=16/32 keys=32/32 values=64/64 groups_equal={int(same)}')


def scenarios(tmp):
    inputs = {tag:staged_inputs(tag) for tag in ALL}
    roots = {tag:stage(tmp/tag,f) for tag,f in inputs.items()}
    mixes = tmp/'source'
    mixes.mkdir()
    mixtures(mixes,inputs)
    compare_depth()
    devices = {t:device(t) for t in TARGETS}
    scopes,receipts,outputs = {},{},{}
    for tag,t in product(ALL,TARGETS):
        src,dst = data_paths(tag,t)
        k = (tag,t)
        scope = scopes[k] = bind(roots[tag],tag,'clear',devices[t])
        data = outputs[k] = original_bytes(dst)
        receipts[k] = certify(scope,original_bytes(src),data)
        print(f'W1 CERT {tag} {t} count={scope.graphics+scope.compute} source={scope.source} '
              f'output={receipts[k].sha256.hex()}')
    # Diagnostic only. Could the raw result distinguish the two releases
    # before we have linked a specific compilation to a source?
    for t in TARGETS:
        old,new = (FIXED[0],t),(FIXED[1],t)
        try:
            validate(scopes[new],outputs[old])
            result = 'indistinguishable'
        except Blocked as why:
            check(str(why)=='group-links','W unexpected cross-depth failure')
            result = 'distinct-groups'
        print(f'W1 CROSS {t} content_only={result}')
    # All scope choices are made from the new active release and device.
    # No candidate receipt is consulted while deriving the scope.
    hits,misses = 0,0
    for k,prior in product(scopes,repeat=2):
        if k==prior:
            check(reuse(scopes[k],receipts[prior],outputs[prior]),'W reuse')
            hits+=1
        else:
            negative('binding',reuse,scopes[k],receipts[prior],outputs[prior])
            misses+=1
    check((hits,misses)==(12,132),'W matrix')
    print('W2 MATRIX expected=12 reused=12 wrong_scope=132 stale_reused=0')
    count = Counter()
    for i,((tag,t),scope) in enumerate(scopes.items()):
        k = (tag,t)
        data,proof = outputs[k],receipts[k]
        def reject(why,fn,*args):
            negative(why,fn,*args)
            count[why]+=1
        other = next(b['exe'] for b in CATALOG['builds'].values() if b['exe'] != scope.exe)
        reject('binding',reuse,replace(scope,exe=other),proof,data)
        reject('no-receipt',reuse,scope,None,data)
        reject('changed-output',reuse,scope,proof,data[:-1])
        reject('changed-output',reuse,scope,proof,outputs[('u' if tag!='u' else 'v',t)])
        reject('source-content',certify,scope,inputs[FIXED[1] if tag==FIXED[0] else FIXED[0]][DB],data)
        reject('group-links',validate,scope,swapped(data,tmp,i))
        for attr in ('source','exe','application'):
            reject('binding',reuse,scope,replace(proof,scope=replace(scope,**{attr:'changed'})),data)
        for owner in ('existing','unknown'):
            reject('ownership',bind,roots[tag],tag,owner,devices[t])
        reject('unknown-revision',bind,roots[tag],None,'clear',devices[t])
        for attr in ('driver','target','family','abi','compiler','plugin','sdk_tool'):
            bad = replace(devices[t],**{attr:''})
            reason = ('unknown-device' if attr in ('driver','target') else
                      'tool' if attr in ('plugin','sdk_tool') else 'compiler-target')
            reject(reason,bind,roots[tag],tag,'clear',bad)
        new_driver = bind(roots[tag],tag,'clear',replace(devices[t],driver='lab-driver-B'))
        reject('binding',reuse,new_driver,proof,data)
    check(sum(count.values())==12*20,'W controls')
    print('W2 CONTROLS blocked='+str(sum(count.values())),dict(sorted(count.items())))
    for tag,f in inputs.items():
        check(all((roots[tag]/rel).read_bytes()==data for rel,data in f.items()),'W source change')
        check({p.relative_to(roots[tag]).as_posix() for p in roots[tag].rglob('*') if p.is_file()}==set(f),
              'W extra file')
    print('W2 PASS originals=4 intact=4 simulated_driver_change=12 no registration or driver calls')


def lifecycle(tmp,target):
    # A single process tests conditional recompilation on one selected target.
    # Staged SODBs come from W0. The two driver tokens are synthetic.
    from collections import Counter
    dev = device(target)
    roots = {tag:stage(tmp/tag,staged_inputs(tag)) for tag in TAGS}
    events = Counter()
    current = None

    def step(label,tag,d,forced_error=False,owner='clear'):
        nonlocal current
        try:
            active = bind(roots[tag],tag,owner,d)
        except Blocked as why:
            check(str(why)=='ownership','W3 unexpected refusal')
            return 'skip'
        if current:
            try:
                if reuse(active,*current):
                    return 'reuse'
            except Blocked as why:
                check(str(why)=='binding','W3 bad local cache')
        blob = original_bytes(data_paths(tag,target)[0])
        check(digest(blob).hex()==active.source,'W3 source')
        src,dst = tmp/(label+'.sodb'),tmp/(label+'.psdb')
        check(not dst.exists(),'W3 stale work')
        with src.open('xb') as f:
            f.write(blob)
        abi = '1' if forced_error else d.abi
        rc,out,elapsed = run(soc,'compile','--plugin',plugin(d.compiler),
                             '--adapter-family',d.family,'--abi',abi,src,dst)
        print(f'W3 COMPILE {target} {label} abi={abi} rc={rc} seconds={elapsed:.4f} file={int(dst.exists())}')
        if forced_error:
            check(rc>0 and not dst.exists() and 'ABI version is not supported' in out,
                  'W3 intentional ABI failure')
            return 'rejected'
        check(rc==0 and dst.is_file() and 'Create PSO: 80 (0 failed)' in out,'W3 compiler result')
        check_desc(out,BASE)
        check(tuple(field(out,k) for k in ('Compiler Version','Adapter Family','ABI Version'))==
              (d.compiler,d.family,d.abi),'W3 compiler fields')
        data = original_bytes(dst)
        proof = certify(active,blob,data)
        check(reuse(active,proof,data),'W3 readback')
        print(f'W3 ACCEPT {target} {label} bytes={len(data)} sha256={proof.sha256.hex()}')
        current = proof,data
        return 'prepared'

    nxt = replace(dev,driver='lab-driver-B')
    for label,tag,d,expected in [
            ('first','u',dev,'prepared'), ('same','u',dev,'reuse'),
            ('uncertain','v',dev,'skip'), ('failed-patch','v',dev,'rejected'),
            ('prior-intact','u',dev,'reuse'), ('new-content','v',dev,'prepared'),
            ('same-content','v',dev,'reuse'), ('new-driver-token','v',nxt,'prepared'),
            ('same-driver-token','v',nxt,'reuse')]:
        before = current
        action = step(label,tag,d,label=='failed-patch','unknown' if label=='uncertain' else 'clear')
        check(action==expected,('W3 unexpected action',label,action))
        if action!='prepared':
            check(before is current,'W3 unintended replacement')
        if action in ('rejected','skip'):
            negative('binding',reuse,bind(roots[tag],tag,'clear',d),*current)
        else:
            check(current[0].scope==bind(roots[tag],tag,'clear',d),'W3 stale use')
        events[action]+=1
        print(f'W3 EVENT {target} {label} {action}')
    check(events==dict(prepared=3,reuse=4,rejected=1,skip=1),'W3 totals')


def main():
    guard()
    for version, known in CATALOG['builds'].items():
        check(lab_build(known['exe']) == (version, known), 'W build pins')
    negative('unrecognized-lab-exe', lab_build, digest(lab.read_bytes()+b'!').hex())
    # Select exactly one reviewed build for the whole run, before any fixtures.
    version, active = lab_build(digest(lab.read_bytes()).hex())
    CATALOG['exe'] = active['exe']
    print('W1 START proof_run='+CATALOG['run']+' exe_run='+active['run']+
          ' msvc_profile='+version+' exe='+active['exe']+' unknown_blocked=1')
    check(digest(lab.read_bytes()).hex()==CATALOG['exe'],'W pinned EXE mismatch')
    with TemporaryDirectory(dir=ROOT) as tmp:
        scenarios(Path(tmp))
        for target in TARGETS:
            arena = Path(tmp)/target
            arena.mkdir()
            lifecycle(arena,target)
        print('W3 PASS events=27 compiled=9 reused=12 skipped=3 intentional_errors=3 stale_uses=0')
    check(not Path(tmp).exists(),'W cleanup')
    print('W3 CLEAN temporary cases removed')


if __name__=='__main__':
    main()
