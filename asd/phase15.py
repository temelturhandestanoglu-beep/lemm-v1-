"""O. No prior cache or route. Use only our original synthetic DXC programs."""
from collections import Counter
from hashlib import sha1, sha256
from pathlib import Path
from random import Random
import os
import re
import shutil

from experiment import lab, TARGETS
from f_select import require
from o_select import matrix, proposals, batches, partitions
import o_fixture
import o_signature
from packages import bins, SDK
from shaders import chunks
from phase2 import checked, recording
from phase4 import compile_db
from phase6 import stage, catalog, measure, witness, digest


def inputs():
    vs, ps = [[Path(f'shaders/o-{s}{i}.bin').read_bytes() for i in range(8)] for s in ('vs','ps')]
    roots = [Path(f'shaders/o{i}.rs').read_bytes() for i in range(8)]
    entries = [(stage,blob,root) for stage,col in [('vs',vs),('ps',ps)] for blob,root in zip(col,roots)]
    return sorted(entries, key=lambda e:sha256(e[1]).digest()), vs, ps


def preflight():
    # G's signatures deliberately carry no information about the pairing.
    entries, _, _ = catalog()
    _, decisions = matrix(entries)
    expected = {tuple(bytes.fromhex(k) for k in s.split()) for s in
                Path('g-links.txt').read_text(encoding='ascii').splitlines()}
    require({k for k,v in decisions.items() if v=='link'}==expected and len(expected)==64,
            'O homogeneous reference vs DXC reflection')
    try:
        proposals(entries)
    except ValueError as e:
        require(str(e)=='O state limit', 'O unrelated limit failure')
    else:
        raise ValueError('O silently truncated homogeneous case')
    print('O UNIFORM reflection=64 links=64 raw_states=1024 candidates=1024 cap=192 rejected_before_build=1')


def fingerprint(selections, tag='O'):
    h = sha256()
    for label, (batch,bodies) in sorted(selections.items()):
        name = f'f-{tag}-'+label
        h.update(name.encode('ascii'))
        require(sha256(batch).hexdigest()==Path(name+'.batch.sha256').read_text(encoding='ascii'),
                'O input digest')
        h.update(sha256(batch).digest())
        h.update(b''.join(sorted(bodies)))
        for suffix in ['.sodb']+[f'-{t}.psdb' for t in TARGETS]:
            h.update(bytes.fromhex(digest(name+suffix)))
    return h.hexdigest()


def schedule(name, plan):
    require(len(plan)==len(set(plan)) and 0 < len(plan) <= 128, 'O schedule')
    path = Path('o-ref-'+name+'.txt')
    with path.open('x',encoding='ascii') as f:
        f.write(f'{len(plan)} 24\n')
        for i,j,s in plan:
            f.write(f'{i} {s} {j}\n')
    return path


def scan(predicted, revised, vs, ps):
    # This stage has no access to any generated SODB. Check one state for
    # every pair, including deliberately incompatible inputs. No capture.
    debug = bins(SDK)/'d3d12SDKLayers.dll'
    require(digest(debug)=='c88965578df1e99c12beb178c77aee0c0359c85f0f50e506cb08afe12ec10cdd',
            'O debug DLL digest')
    shutil.copy2(debug, Path('D3D12')/debug.name)
    pairs = [(i,j) for i in range(8) for j in range(8)]
    output = checked(lab,'o-scan',schedule('scan',[(i,j,0) for i,j in pairs]))
    trials = re.findall(r'^O TRY vs=(\d+) ps=(\d+) hr=(0x[0-9A-F]{8})',output,re.M)
    require([(int(i),int(j)) for i,j,_ in trials]==pairs, 'O incomplete scan')
    by_reason = Counter()
    linked, additional = [], []
    for a,b,hr in trials:
        i,j = int(a),int(b)
        reason = predicted[sha1(vs[i]).digest(),sha1(ps[j]).digest()]
        require(reason==o_fixture.expected(i,j), ('O source vs DXIL',i,j,reason))
        now = revised[sha1(vs[i]).digest(),sha1(ps[j]).digest()]
        require(now==o_fixture.expected(i,j ^ ((i ^ j)&4)), ('O2 interface',i,j,now))
        require((now=='link')==(hr=='0x00000000'), ('O2 WARP decision',i,j,hr,now))
        if reason=='root' and now=='link':
            additional.append((i,j))
        by_reason[reason,hr] += 1
        if reason=='link':
            require(hr=='0x00000000', ('O WARP rejected a selected pair',i,j,hr))
            linked.append((i,j))
    for (reason,hr),count in sorted(by_reason.items()):
        print(f'O SCAN_RESULT filter={reason} hr={hr} count={count}')
    require(len(linked)==12 and sum(i!=j for i,j in linked)==4, 'O surplus VS outputs')
    require(len(additional)==12, 'O2 count')
    print('O2 SCAN predicted=24 warp=24 missed=0 false_positive=0 tested=64')
    return linked,additional


def reference(label,plan,rt10=False):
    """D3D12 caller constructs the plan from indices, independent of raw B/G records."""
    name = 'o-ref-'+label
    path = schedule(label,plan)
    src = Path(name+'.sodb').resolve()
    require(not src.exists(), 'O stale capture')
    with recording(src):
        output = checked(lab,'o-rt10' if rt10 else 'o-ref',path)
    require(f'D REFERENCE count={len(plan)} depthBits=24' in output, 'O incomplete reference')
    raw = Path(str(path)+'.raw').read_bytes()
    require(len(witness(raw))==len(plan)==len(raw)//764, 'O duplicate reference')
    compile_db(name,len(plan)+2,True)
    data = measure(name,True)
    require(all(len(k)==len(plan) for k,v in data.values()), 'O reference alias')
    return {raw[i*764:(i+1)*764]:row for i,row in enumerate(plan)},data


def trace_keys(universe, parts):
    """Across eight independent compiles, each key must have one unique membership code."""
    mapping = {}
    for key in universe:
        bits = sum(1<<i for i,keys in enumerate(parts) if key in keys)
        require(bits and bits not in mapping, 'O ambiguous compiled-key code')
        mapping[bits] = key
    require(set(mapping)==set(range(1,len(universe)+1)), 'O unexpected code domain')
    return mapping


def examine(links, selections, result, rng, tag='O'):
    # After sealing, ask WARP for every state of every valid pair in random order.
    plans = [(i,j,s) for i,j in links for s in range(16)]
    rng.shuffle(plans)
    oracle = {}
    references = []
    for n,plan in enumerate((plans[:96],plans[96:])):
        raw, data = reference(tag+'-half'+str(n),plan)
        oracle.update(raw)
        references.append(data)
    require(len(oracle)==192 and set(oracle)==selections['full'][1], 'O raw witness')
    for t in TARGETS:
        for axis in (0,1):
            a,b = (d[t][axis] for d in references)
            require(a.isdisjoint(b) and a|b==result['full'][t][axis], ('O full reference',t,axis))
    surplus = 16*sum((i&1) and not (j&1) for i,j in links)
    require(surplus==64, 'O surplus count')
    print(f'{tag} EXHAUSTIVE descriptors=192 surplus_output_descriptors={surplus} targets=3 keys_each=192 values_each=384')
    # Re-derive codes from WARP's own witnesses. Never assume input order,
    # opaque key order, or that a SODB ID is an AMD key.
    codes = partitions(oracle)
    selected, observed = [], []
    for bit in range(8):
        name = 'bit'+str(bit)
        probe = [oracle[k] for k,c in codes.items() if c & (1<<bit)]
        rng.shuffle(probe)
        raw, data = reference(tag+'-'+name,probe)
        require(set(raw)==selections[name][1] and result[name]==data, ('O partition mismatch',bit))
        for t in TARGETS:
            require(all(data[t][a] <= result['full'][t][a] for a in (0,1)), 'O partition outside full')
        selected.append(result[name])
        observed.append(data)
        print(f'{tag} BIT bit={bit} descriptors={len(raw)} exact_targets=3')
    for t in TARGETS:
        left = trace_keys(result['full'][t][0], [d[t][0] for d in selected])
        right = trace_keys(references[0][t][0] | references[1][t][0], [d[t][0] for d in observed])
        require(left==right, 'O code differences')
        print(f'{tag} KEY_CODES target={t} unique={len(left)} matched={len(right)} bits=8')
    # Hidden RT axis. Same 12 pairs, 1x MSAA, now an entirely different format.
    probe = [(i,j,s) for i,j in links for s in (0,4,8,12)]
    rng.shuffle(probe)
    raw, data = reference(tag+'-rt10',probe,True)
    require(set(raw).isdisjoint(oracle) and set(raw)==selections['extra'][1]
            and result['extra']==data, 'O unexpected RT10 coverage')
    for t in TARGETS:
        orig,val = result['full'][t]
        want,other = data[t]
        same = orig & want
        require({a for a in val if a[0] in same}=={a for a in other if a[0] in same},
                'O shared payload mismatch')
        print(f'{tag} RT10 target={t} required=48 base_raw=0 base_keys={len(same)} '
              f'extra_raw=48 extra_keys={len(want)} extra_values={len(other)} union_keys={len(orig|want)}')


def main():
    require(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS')=='true','research branch only')
    print('O START')
    preflight()
    o_fixture.build()
    entries,vs,ps = inputs()
    predicted,ordinary,extra = proposals(entries)
    selections = batches(ordinary,extra)
    require((predicted,ordinary,extra)==proposals(entries[::-1]), 'O input-order dependence')
    counts = Counter(predicted.values())
    print('O MATRIX',sorted(counts.items()),'base',len(ordinary),'additional',len(extra))
    require(counts=={'link':12,'root':32,'varying':20} and len(ordinary)==192 and len(extra)==48,
            'O interface counts')
    result = {k:stage('O-'+k,batch,len(bodies)) for k,(batch,bodies) in selections.items()}
    locked = fingerprint(selections)
    print('O SEALED',locked)
    # Keep O intact. O2 allows only the lab's two resource-free stage layouts
    # and fixes the serialized root to that of the vertex program.
    roots = {}
    for path in sorted(Path('shaders').glob('o[0-7].rs')):
        root = chunks(path)[b'RTS0']
        require(roots.setdefault(root,path.read_bytes())==path.read_bytes(), 'O2 root collision')
    require(len(roots)==2, 'O2 root domain')
    for bad in ({}, dict.fromkeys(roots,b'invalid')):
        try:
            proposals(entries,explicit_vs_roots=bad)
        except ValueError as e:
            require('root' in str(e), 'O2 unrelated rejection')
            print('O2 REJECT',str(e))
        else:
            raise ValueError('O2 accepted inconsistent domain')
    revised, more, formats = proposals(entries,explicit_vs_roots=roots)
    require((revised,more,formats)==proposals(entries[::-1],explicit_vs_roots=roots),
            'O2 input order')
    require(Counter(revised.values())=={'link':24,'varying':40} and len(more)==192 and len(formats)==48
            and not (more.keys()|formats.keys()) & (ordinary.keys()|extra.keys()), 'O2 disjoint delta')
    additions = batches(more,formats)
    second = {k:stage('O2-'+k,batch,len(bodies)) for k,(batch,bodies) in additions.items()}
    locked2 = fingerprint(additions,'O2')
    print('O2 SEALED',locked2)
    seed = int.from_bytes(sha256(('O'+os.environ['GITHUB_RUN_ID']).encode()).digest()[:8], 'little')
    print('O HOLDOUT order_seed',seed)
    print('O NEGATIVE rejected',o_signature.selftest(vs[0],ps[0]))
    links,additional = scan(predicted,revised,vs,ps)
    examine(links,selections,result,Random(seed))
    examine(additional,additions,second,Random(seed+1),'O2')
    for t in TARGETS:
        base = result['full'][t][0] | second['full'][t][0]
        supplemental = result['extra'][t][0] | second['extra'][t][0]
        require(len(base)==384 and len(supplemental)==96 and base.isdisjoint(supplemental),
                ('O2 unexpected alias',t))
        print(f'O2 UNION target={t} base=384 additional_format=96 all=480 overlap=0')
    require(locked2==fingerprint(additions,'O2'), 'O2 mutation')
    print('O2 IMMUTABLE',locked2)
    require(locked==fingerprint(selections), 'O mutation')
    print('O IMMUTABLE',locked)
    print('O PASS original synthetic shaders only, no game, driver lookup or frame timing')


if __name__=='__main__':
    main()
