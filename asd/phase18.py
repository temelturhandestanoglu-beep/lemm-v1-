"""T. Match exact fixed states as well as opaque compiler outputs. Synthetic only."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import pack_into, unpack_from
import os

from compare import ids, rows
from experiment import TARGETS, lab, config
from f_select import require
from phase2 import checked, recording
from phase4 import compile_db
from phase6 import digest, measure, witness
from phase15 import inputs
from s_plan import plan, packet
import t_routes


def expand(source):
    # Independent check of the Win64 records written by the C++ generator.
    result=set()
    for body in source:
        active=bool(body[496])
        require(unpack_from('<I',body,456)==(1,) and
                unpack_from('<I',body,504)==(4 if active else 8,) and
                unpack_from('<I',body,744)==(45 if active else 0,),'T input layout')
        for cull in (1,3):
            for depth in ((45,20) if active else (0,)):
                for comparison in ((4,7) if active else (8,)):
                    x=bytearray(body)
                    for off,val in ((456,cull),(504,comparison),(744,depth)):
                        pack_into('<I',x,off,val)
                    result.add(bytes(x))
    require(len(result)==4800 and set(source)<result,'T independent expansion')
    return result


def seal(labels):
    h=sha256()
    for name in labels:
        for suffix in ['.sodb']+[f'-{t}.psdb' for t in TARGETS]:
            h.update(bytes.fromhex(digest(name+suffix)))
    return h.hexdigest()


def inputs_and_outputs():
    source=plan(inputs()[0])['formats']
    batch=packet('formats',source)
    path=Path('t-source.batch')
    with path.open('xb') as stream:
        stream.write(batch)
    name='t-all'
    response=checked(lab,'t-expand',path,name+'.sodb')
    require('D IMPORT count=4800' in response,'T incomplete import')
    raw=Path(str(path)+'.raw').read_bytes()
    expanded=expand(source)
    require(len(raw)==4800*764 and witness(raw)==expanded,'T record set mismatch')
    print(f'T EXPANDED input=960 wire_bytes={len(batch)} batch_sha256={digest(path)} '
          f'exact=4800 unique=4800 raw_bytes={len(raw)} raw_sha256={sha256(raw).hexdigest()}')
    path.unlink()
    compile_db(name,4800)
    base='s-db-formats'
    require(ids(base)<ids(name),'T SODB baseline lost')
    small,full=measure(base,False),measure(name,False)
    for t in TARGETS:
        require(all(small[t][j]<=full[t][j] for j in (0,1)),('T lost compiled baseline',t))
        counts=Counter(n for n, in rows(name+'-'+t+'.psdb',
                          'SELECT count(*) FROM groups GROUP BY valuekeyid'))
        require(sum(k*v for k,v in counts.items())==4800 and
                sum(counts.values())==len(full[t][0]),'T fan-in')
        print(f'T COMPILED target={t} source=4800 keys={len(full[t][0])} '
              f'values={len(full[t][1])} same_set={int(small[t]==full[t])} '
              f'groups_per_key={sorted(counts.items())}')
    return {base:(set(source),small),name:(expanded,full)}


def capture(label,bits,plan):
    name='t-ref-'+label
    path=Path(name+'.txt')
    with path.open('x',encoding='ascii') as f:
        f.write(f'{len(plan)} {bits}\n')
        for v,p,s,fmt,cull,rev in plan:
            f.write(f'{v} {s} {p} {fmt} {cull} {rev}\n')
    db=Path(name+'.sodb').resolve()
    require(not db.exists(),'T stale recording')
    print(f'T REQUEST {label} bits={bits} rows={len(plan)} sha256={digest(path)}')
    with recording(db):
        response=checked(lab,'t-ref',path)
    require(f'D REFERENCE count={len(plan)} depthBits={bits}' in response,'T capture')
    raw=Path(str(path)+'.raw').read_bytes()
    records=witness(raw)
    require(len(records)==len(plan)==len(raw)//764,'T duplicated request')
    for i,(_,_,s,fmt,cull,rev) in enumerate(plan):
        body=raw[764*i:764*(i+1)]
        read=lambda at:unpack_from('<I',body,at)[0]
        require((read(456),read(504),read(712),read(744),read(748),read(128))==
                (cull,(7 if rev else 4) if s&8 else 8,fmt,
                 (45 if bits==24 else 20) if s&8 else 0,4 if s&2 else 1,int(bool(s&4))),
                'T reference projection')
    compile_db(name,len(plan)+2,True)
    observed=measure(name,True)
    grouped={}
    for t,(keys,values) in observed.items():
        links=rows(name+'-'+t+'.psdb',
                   'SELECT g.groupkeyid,k.key FROM groups g JOIN keys k ON k.keyid=g.valuekeyid')
        # The SDK stores a group for each input. Several groups may point
        # to one compiled key. Account for the two WARP-only groups separately.
        counts=Counter(key for _,key in links if key in keys)
        require(len(links)==len({i for i,key in links})==len(plan)+2 and
                set(counts)==keys and sum(counts.values())==len(plan) and
                len({key for _,key in links if key not in keys})==2,'T reference group accounting')
        print(f'T GROUPS {label} {t} requested={len(plan)} keys={len(keys)} '
              f'values={len(values)} multiplicities={sorted(Counter(counts.values()).items())}')
        grouped[t]=counts
    return records,observed,grouped


def main():
    require(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS')=='true' and
            Path.cwd()==Path(os.environ['RUNNER_TEMP'])/'asd','research runner only')
    print('T START')
    offered=inputs_and_outputs()
    locked=seal(offered)
    print('T SEALED',locked)
    seed=int.from_bytes(sha256(('T-v1-'+os.environ['GITHUB_RUN_ID']).encode()).digest()[:8],'little')
    require(t_routes.selftest()==14,'T matching domain')
    for trial,number in (('replay',3774484567874326635),('fresh',seed)):
        probes=t_routes.routes(number)
        require(set(probes)=={'mixed24','mixed32','outside'},'T scenario domain')
        print(f'T HOLDOUT seed={number} matchings=14 routes=3 trial={trial}')
        evaluate(trial,probes,offered)
    require(locked==seal(offered),'T changed candidates')
    require('<no apps>' in checked(config,'apps'),'T incomplete cleanup')
    print('T IMMUTABLE',locked)
    print('T PASS synthetic combined states, no hardware timing or registration')


def evaluate(trial,probes,offered):
    for route,(bits,first,later) in probes.items():
        seen=set()
        for suffix,requests in [('first',first),('later',later)]:
            label=trial+'-'+route+'-'+suffix
            raw,compiled,groups=capture(label,bits,requests)
            require(seen.isdisjoint(raw),'T duplicate across waves')
            seen.update(raw)
            for source,(proposed,outputs) in offered.items():
                exact=len(raw&proposed)
                if source=='t-all':
                    require(exact==(0 if route=='outside' else len(raw)),('T exact control',label,exact))
                counts=[]
                for t in TARGETS:
                    k,v=outputs[t]
                    x,y=compiled[t]
                    shared=k&x
                    covered=sum(groups[t][key] for key in shared)
                    require(covered>=exact and len(v&y)==2*len(shared),('T content',t,label,source))
                    if exact==len(raw):
                        require(x<=k and y<=v,'T missing key or compiled value for exact route')
                    if trial=='replay' and route=='mixed24' and suffix=='later':
                        require(len(x)==23 and len(raw)==24,'T alias regression')
                    counts.append(f'{t}={covered}/{len(shared)}')
                print(f'T COVER {label} {source} need={len(raw)} exact={exact} '+' '.join(counts))
        require(len(seen)==32,'T incomplete route')


if __name__=='__main__':
    main()
