"""S. Preselect synthetic single-file databases. Only then reveal the route."""
from hashlib import sha256
from pathlib import Path
import os

from experiment import TARGETS, lab, config
from f_select import require
from phase2 import checked, recording
from phase4 import compile_db
from phase6 import measure, digest, witness
from phase15 import inputs
from s_plan import plan, packet, COUNTS
import s_routes


def build(label,items):
    batch = packet(label,items)
    size = len(items)
    name = 's-db-'+label
    path = Path(name+'.batch')
    with path.open('xb') as f:
        f.write(batch)
    response = checked(lab,'d-import' if size==192 else 's-merged',path,name+'.sodb')
    require(f'D IMPORT count={size}' in response and
            (response.count('roundtrip=ok')==192 if size==192 else
             f'S validated raw roundtrips={size}' in response),'S incomplete import')
    print(f'S INPUT {label} count={size} bytes={len(batch)} sha256={digest(path)}')
    path.unlink()
    compile_db(name,size)
    return measure(name,False)


def seal(offers):
    h = sha256()
    for label,group in sorted(offers.items()):
        h.update(label.encode('ascii'))
        h.update(sha256(packet(label,group)).digest())
        for suffix in ['.sodb']+[f'-{target}.psdb' for target in TARGETS]:
            h.update(bytes.fromhex(digest('s-db-'+label+suffix)))
    return h.hexdigest()


def compare_unions(data):
    # If one merged database loses an entry from the earlier split
    # compilation, report it even when the key counts appear to match.
    chunks = [measure('f-'+tag+'-'+part,False)
              for part in ('full','extra') for tag in ('O','O2')]
    for t in TARGETS:
        for label,n in [('basic',2),('merged',4)]:
            for i in range(2):
                require(data[label][t][i]==set.union(*(d[t][i] for d in chunks[:n])),
                        ('S merged content',t,label,i))
            print(f'S MERGED target={t} label={label} chunks={n} keys={len(data[label][t][0])} '
                  f'values={len(data[label][t][1])} identical=1')
        for left,right in [('compact','basic'),('wide','basic'),('color','merged'),('basic','merged'),
                           ('merged','samples'),('samples','depth'),('samples','formats')]:
            require(all(data[left][t][i]<=data[right][t][i] for i in (0,1)),
                    ('S displaced entry',t,left,right))
        for label in COUNTS:
            keys,values = data[label][t]
            print(f'S OUTPUT target={t} label={label} input={COUNTS[label]} '
                  f'keys={len(keys)} values={len(values)}')


def capture(label,command,bits,rows):
    name='s-ref-'+label
    route=Path(name+'.txt')
    with route.open('x',encoding='ascii') as f:
        f.write(f'{len(rows)} {bits}\n')
        for v,p,x in rows:
            f.write(f'{v} {x} {p}\n')
    db=Path(name+'.sodb').resolve()
    require(not db.exists(),'S stale capture')
    with recording(db):
        response=checked(lab,command,route)
    require(f'D REFERENCE count={len(rows)} depthBits={bits}' in response,'S missing reference')
    buf=Path(str(route)+'.raw').read_bytes()
    raw=witness(buf)
    require(len(raw)==len(rows)==len(buf)//764,'S raw reference collision')
    compile_db(name,len(rows)+2,True)
    result=measure(name,True)
    require(all(len(k)==len(rows) for k,v in result.values()),'S reference key alias')
    return raw,result


def compare(label,offers,compiled,ref):
    raw,observed=ref
    for kind,offer in offers.items():
        exact=len(raw.intersection(offer))
        counts=[]
        for t in TARGETS:
            k,v=compiled[kind][t]
            x,y=observed[t]
            shared=x&k
            require({r for r in v if r[0] in shared}=={r for r in y if r[0] in shared}
                    and len(v&y)==2*len(shared),('S differing payloads',t,kind,label))
            require(len(shared)>=exact,('S lost exact matches',t,kind,label))
            counts.append(f'{t}={len(shared)}')
        print(f'S COVER {label} {kind} need={len(raw)} exact={exact} '+' '.join(counts))


def negatives(offers):
    g=offers['basic']
    bad=dict(g)
    first=next(iter(g))
    bad[first]=g[first][:-1]
    for kind,group in [('missing',dict(list(g.items())[1:])),('boundary',bad)]:
        try:
            packet('basic',group)
        except ValueError as e:
            require(str(e)==('S candidate count' if kind=='missing' else 'S record boundary'),
                    'S unrelated rejection')
            print('S REJECT',kind,str(e))
        else:
            raise ValueError('S accepted malformed selection')


def main():
    require(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS')=='true' and
            Path.cwd()==Path(os.environ['RUNNER_TEMP'])/'asd','research runner only')
    print('S START')
    entries,_,_=inputs()
    offers=plan(entries)
    require(offers==plan(entries[::-1]) and set(offers)==set(COUNTS),'S unstable offers')
    negatives(offers)
    compiled={k:build(k,v) for k,v in offers.items()}
    locked=seal(offers)
    print('S SEALED',locked)
    compare_unions(compiled)
    require(s_routes.selftest()==16,'S assignment space')
    seed=int.from_bytes(sha256(('S-v1-'+os.environ['GITHUB_RUN_ID']).encode()).digest()[:8],'little')
    probes=s_routes.routes(seed)
    print('S HOLDOUT seed='+str(seed),'matchings=16 routes='+str(len(probes)),
          'mapping='+','.join(f'{v}-{p}' for v,p,s in probes['base1'][2]))
    for name,(cmd,bits,first,later) in probes.items():
        refs=[]
        for group,requested in (('first',first),('later',later)):
            label=name+'-'+group
            print(f'S REQUEST {label} command={cmd} depth={bits} n={len(requested)} '
                  'states='+','.join(f'{i}/{p}/{s}' for i,p,s in requested))
            ref=capture(label,cmd,bits,requested)
            compare(label,offers,compiled,ref)
            refs.append(ref)
        a,b=refs
        require(a[0].isdisjoint(b[0]) and all(a[1][t][0].isdisjoint(b[1][t][0]) for t in TARGETS),
                ('S overlap between first and subsequent requests',name))
    require(locked==seal(offers),'S changed selection')
    require('<no apps>' in checked(config,'apps'),'S capture not cleared')
    print('S IMMUTABLE',locked)
    print('S PASS synthetic inputs only, no game, no hardware timing, no registration')


if __name__=='__main__':
    main()
