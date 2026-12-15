"""Phase D. Independent WARP capture vs synthetic v28 layout translation."""
from hashlib import sha1, sha256
import os
from pathlib import Path
import shutil
from struct import pack,unpack_from

import cue_check
import stable_test
import ue_shaders
from compare import ids, keys, rows
from experiment import TARGETS, inventory, lab, run, soc, plugin
from phase2 import checked, recording
from ue28 import parse
from ue_fixture import fixture, schedules
from ue_translate import translate


def need(ok, reason):
    if not ok:
        raise ValueError(str(reason))


def controls(pairs, catalog):
    sample, _ = fixture([(0,0)],pairs,0)
    first = 49+393+17
    def rejected(b):
        try:
            parse(b)
        except ValueError:
            return True
        return False
    for j in range(len(sample)):
        need(rejected(sample[:j]),('truncation',j))
    invalid = 0
    for i in range(len(sample)):
        for bit in range(8):
            buf = bytearray(sample)
            buf[i] ^= 1 << bit
            if first <= i < first+4:
                need(parse(buf)[0].perm==0,'opaque key changes state')
            else:
                need(rejected(buf),('accepted mutation',i,bit))
                invalid += 1
    print(f'D CONTROLS truncated={len(sample)} rejected_bits={invalid} opaque_key_bits=32')
    dup, _ = fixture([(0,0),(0,1)],pairs,10)
    off = 49+2*393+17
    for label,start,end in [('duplicate-key',0,4),('body-overlap',4,12)]:
        buf = bytearray(dup)
        buf[off+134+start:off+134+end] = buf[off+start:off+end]
        need(rejected(buf),label)
    print('D CONTROLS rejected duplicate-key body-overlap')
    key = sha1(pairs[0][0]).digest()
    stage,vs,root = catalog[key]
    def test(label,data=sample,blobs=catalog,policy='24',budget=48):
        try:
            translate(data,blobs,policy,budget)
        except ValueError as e:
            print('D REJECT',label,str(e))
            return
        raise ValueError('Negative control accepted: '+label)
    test('wrong-stage',blobs={**catalog,key:('ps',vs,root)})
    test('missing-shader',blobs={})
    test('changed-shader',blobs={**catalog,key:(stage,vs+b'!',root)})
    test('different-root',blobs={**catalog,key:(stage,vs,b'!')})
    test('unknown-policy',policy='guess')
    test('candidate-limit',data=dup,budget=1)
    test('duplicate-logical',data=fixture([(0,0),(0,0)],pairs,12)[0])
    test('too-large',data=bytes(74+527*128+1))
    orig = parse(dup)
    changed = bytearray(dup)
    changed[off:off+4] = bytes(4)
    need(orig[0].key and translate(dup,catalog,'24',2)==translate(changed,catalog,'24',2),
         'record IDs leak into output')
    print('D CONTROLS opaque key relabel leaves batch byte-identical')


def audit(tag,depth,projected,captured):
    from collections import Counter
    size=548+4+4*37+64
    data=Path(projected+'.batch').read_bytes()
    raw=Path(captured+'.txt.raw').read_bytes()
    n,=unpack_from('<I',data)
    need(len(raw)==n*size,'raw body audit size')
    ref=[raw[i:i+size] for i in range(0,len(raw),size)]
    candidate=[]
    off=4
    for j in range(n):
        length,=unpack_from('<I',data,off)
        off+=4+length
        need(data[off-size-5:off-size]==pack('<cI',b'G',size),'raw audit boundary')
        candidate.append(data[off-size:off])
    same=len(set(ref)&set(candidate))
    print(f'D RAW {tag} {depth} count={n} identical={same}')
    if same!=n:
        def diff(x,y):
            return [(i,a,b) for i,(a,b) in enumerate(zip(x,y)) if a!=b]
        for x in ref[:2]:
            delta=min((diff(x,y) for y in candidate),key=len)
            print('D RAW differences offset/ref/candidate',delta[:12])
    sql='SELECT * FROM pipeline_states'
    fields=rows(projected+'.sodb','PRAGMA table_info(pipeline_states)')
    a,b=[rows(label+'.sodb',sql) for label in [projected,captured]]
    empty = ids('e-empty' if tag=='E' else 'd-empty')
    b = [record for record in b if record[0] not in empty]
    need(len(a)==len(b)==same,'independent raw witness mismatch')
    print('D DB differing columns', [f[1] for i,f in enumerate(fields)
          if Counter(r[i] for r in a)!=Counter(r[i] for r in b)])
    if not ids(projected)&ids(captured):
        for table in ['root_signatures','input_element_descs','depth_stencil_op_descs','depth_stencil_descs',
                      'render_target_formats','render_target_blend_descs','blend_descs','rasterizer_descs','shader_bytecode']:
            left,right=[set(rows(label+'.sodb','SELECT * FROM '+table)) for label in [projected,captured]]
            print('D TABLE',table,len(left),len(right),len(left&right))
    return same==n


def reference(name, plan, depth):
    file = Path(name+'.txt')
    file.write_text(f'{len(plan)} {depth}\n'+''.join(f'{i} {v}\n' for i,v in plan),encoding='ascii')
    path = Path(name+'.sodb').resolve()
    need(not path.exists(),'stale reference')
    with recording(path):
        output = checked(lab,'d-ref',file)
    need(f'D REFERENCE count={len(plan)} depthBits={depth}' in output,'reference')
    return path


def compile_db(name,count,recorded=False):
    src = Path(name+'.sodb')
    checked(soc,'checkpoint-db',src)
    app = checked(soc,'get-identity',src).lower()
    need(all(x in app for x in ('10ee162c-3c8b-477e-9a53-548b4876bad5','lemmylevniasd',
                                'lab.exe','1.0.0.0','engine name: lab')),name+' identity')
    inventory(src)
    need(len(ids(name))==count,(name,len(ids(name)),count))
    # Re-open an independent copy through the SDK, enumerate and call CreatePipelineState.
    copy = Path(name+'-read.sodb')
    shutil.copy2(src,copy)
    out = checked(lab,'inspect',copy)
    need(f'replay seen={count} read={count} created={count} failed=0' in out, name+' WARP')
    print(f'D WARP {name} created={count} failed=0 recorded={int(recorded)}')
    for target,(version,family,abi) in TARGETS.items():
        dest = Path(f'{name}-{target}.psdb')
        need(not dest.exists(),'stale PSDB')
        rc,stdout,seconds = run(soc,'compile','--plugin',plugin(version),'--adapter-family',
                                family,'--abi',abi,src,dest)
        size = inventory(dest)
        need(not rc and size and f'Create PSO: {count} (0 failed)' in stdout,(name,target))
        need(rows(dest,'PRAGMA quick_check')==[('ok',)],'integrity')
        need(rows(dest,'SELECT exe_path,app_name,engine_name FROM app_id')==
             [('lab.exe','LemmylevniASD','Lab')], 'PSDB identity')
        unique = len(keys(name,target))
        links = rows(dest,'SELECT count(*),count(DISTINCT a.keyid),count(DISTINCT b.keyid) '
                            'FROM groups g JOIN groupkeys a ON a.keyid=g.groupkeyid '
                            'JOIN keys b ON b.keyid=g.valuekeyid')
        need(unique>0 and links==[(count,count,unique)],(dest,links,unique))
        print(f'D BUILD {name} {target} in={count} keys={unique} bytes={size} seconds={seconds:.4f}')


def values(name, target):
    query = 'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON v.keyid=k.keyid'
    result = rows(f'{name}-{target}.psdb',query)
    out = {(k,kind,sha256(payload).digest()) for k,kind,payload in result if payload}
    need(len(out)==len(result) and {k for k,_,_ in out}==keys(name,target),'empty or repeated values')
    # Exclude by actual baseline keys. Independent key tests check for
    # their presence in captures and absence from synthetic candidates.
    base = keys('e-empty' if name.startswith('e-') else 'd-empty',target)
    selected = {entry for entry in out if entry[0] not in base}
    need(len(selected)==2*len(keys(name,target)-base),'missing value pairs')
    return selected


def stored(mode):
    # Verify the stored graphics axes separately from the opaque SODB ID.
    base = ids('e-empty' if mode.startswith('e-') else 'd-empty')
    data = rows(mode+'.sodb',"""
          SELECT p.Key,p.ByteCode_VS,p.ByteCode_PS,p.InputLayout,
                 f.RTFormat0,p.SampleDesc_Count,p.SampleDesc_Quality,
                 COALESCE(rt.BlendEnable,0),p.DSVFormat,ds.DepthEnable,ds.DepthWriteMask,
                 p.PrimitiveTopology,p.SampleMask,p.IBStripCutValue
          FROM pipeline_states p
          JOIN render_target_formats f ON f.Key = p.RenderTargetFormats
          JOIN depth_stencil_descs ds ON ds.Key = p.DepthStencilDesc
          LEFT JOIN blend_descs b ON b.Key = p.BlendDesc
          LEFT JOIN render_target_blend_descs rt ON rt.Key = b.RenderTarget0
          WHERE p.ByteCode_VS IS NOT NULL AND p.ByteCode_PS IS NOT NULL
            AND f.NumRenderTargets=1 AND ds.StencilEnable=0""")
    return {r[1:] for r in data if r[0] not in base}


def compare(tag, plan, metric, get):
    prefix = 'd-'+tag+'-'
    base = get('d-empty')
    observed = {p:get(prefix+'ref'+p) for p in ['24','32']}
    projected = {p:get(prefix+p) for p in ['24','32','both']}
    for depth,ref in observed.items():
        need(base<=ref and not (base & projected['both']),'baseline contamination')
        wanted = ref-base
        for policy,got in projected.items():
            print(f'D MATCH {tag} {metric} actual={depth} policy={policy} wanted={len(wanted)} '
                  f'offered={len(got)} common={len(got & wanted)} missing={len(wanted-got)} extra={len(got-wanted)}')
        # B3 showed distinct opaque SDK keys between automatic capture and
        # explicit Store calls. Require exact identity on same-path unions,
        # raw G records, stored state fields, AMD keys and every opaque value.
        if metric!='SODB':
            need(wanted==projected[depth],(tag,metric,depth,'candidate differs from WARP'))
        else:
            need(len(wanted)==len(projected[depth])==len(plan),'reference sizes')
    need(projected['both']==projected['24']|projected['32'],(tag,metric,'union'))
    if metric in ('SODB','STORED'):
        need(len(projected['both'])==len(plan)+sum(bool(v&8) for _,v in plan),'SODB coverage')
    return projected


def main():
    need(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and os.environ.get('GITHUB_ACTIONS')=='true',
         'requires research runner')
    print('D START')
    ue_shaders.main()
    pairs = [tuple(Path(f'shaders/d-{s}{i}.bin').read_bytes() for s in ('vs','ps')) for i in range(8)]
    catalog = {sha1(blob).digest():(stage,blob,Path(f'shaders/d{i}.rs').read_bytes())
               for i,pair in enumerate(pairs) for stage,blob in zip(('vs','ps'),pair)}
    need(len(catalog)==16,'shader catalog')
    controls(pairs,catalog)
    plans = schedules()
    expected = {}
    for tag,plan in plans.items():
        data,physical = fixture(plan,pairs,200+ord(tag))
        cache = Path('d-'+tag+'.cache')
        cache.write_bytes(data)
        inventory(cache)
        expected[tag] = [(10 if v&1 else 37,4 if v&2 else 1,int(bool(v&4)),int(bool(v&8)))
                         for _,v in physical]
        want = {(sha1(pairs[i][0]).digest(),sha1(pairs[i][1]).digest(),v) for i,v in plan}
        need({(x.vs,x.ps,x.perm) for x in parse(data)}==want,'v28 extraction')
        print(f'D FIXTURE {tag} count={len(plan)} depth={sum(x[3] for x in expected[tag])}')
    stable_test.main(d=True)
    cue_check.main()
    for tag in plans:
        results = Path(f'd-{tag}.cue').read_text(encoding='utf8').splitlines()
        need([tuple(map(int,line.split())) for line in results]==expected[tag],'CUE4Parse mismatch')
    print('D CROSSCHECK bodies=112 fields=448 OK')
    # Translate before the first WARP reference exists. The converter gets
    # only the bytes, synthetic local shader catalog, format policy and limit.
    for tag,plan in plans.items():
        data = Path(f'd-{tag}.cache').read_bytes()
        for policy in ['24','32','both']:
            name = f'd-{tag}-{policy}'
            batch,count = translate(data,catalog,policy,96)
            path = Path(name+'.batch')
            path.write_bytes(batch)
            result = checked(lab,'d-import',path,name+'.sodb')
            need(f'D IMPORT count={count}' in result and result.count('roundtrip=ok')==count,'G decode')
            # Retain the local batch through the independent comparison.
            compile_db(name,count)
    reference('d-empty',[],24)
    overhead = rows('d-empty.sodb','SELECT count(*) FROM pipeline_states')[0][0]
    need(overhead==2,('changed empty WARP baseline',overhead))
    compile_db('d-empty',overhead,True)
    failures = []
    for tag,plan in plans.items():
        for bits in [24,32]:
            name = f'd-{tag}-ref{bits}'
            reference(name,plan,bits)
            compile_db(name,len(plan)+overhead,True)
            if not audit(tag,bits,f'd-{tag}-{bits}',name):
                failures.append((tag,bits,'raw descriptor'))
        tests = [('SODB',ids),('STORED',stored)]
        for target in TARGETS:
            tests.extend([(target,lambda mode,t=target:keys(mode,t)),
                          (target+'-values',lambda mode,t=target:values(mode,t))])
        for label,get in tests:
            try:
                compare(tag,plan,label,get)
            except ValueError as e:
                print('D DIFFERENCE',e)
                failures.append(str(e))
    need(not failures,failures)
    print('D PASS offline comparison only, no hardware lookup, no timing of frames')


if __name__=='__main__':
    main()
