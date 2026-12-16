"""MiniEngine profile only. Build offline, then check each entry against WARP."""
from dataclasses import replace
from hashlib import sha1
from pathlib import Path
import re
from struct import pack

import ab_gsource
import ae_check
import ab_source
import ab_strip
from ab_plan import graphics, roots, select
from experiment import config, TARGETS, run
from f_select import require
from packages import kits
from phase2 import checked, recording
from phase4 import compile_db
from phase6 import measure
from phase19 import seal
from phase26 import decode, slots
from u_library import compute_record, digest

# Independent source order for ad_compute.h, never passed to the offline classifier.
ORDER = """AoPrepareDepthBuffers1CS AoPrepareDepthBuffers2CS Bitonic32InnerSortCS
Bitonic32OuterSortCS Bitonic32PreSortCS Bitonic64OuterSortCS BitonicIndirectArgsCS
BlurCS BoundNeighborhoodCS CameraVelocityCS DebugDrawHistogramCS DebugSSAOCS
DownsampleBloomAllCS DownsampleBloomCS GenerateHistogramCS GenerateMipsGammaCS
GenerateMipsLinearCS LinearizeDepthCS MotionBlurFinalPassCS UpsampleAndBlurCS
ScreenQuadPresentVS BufferCopyPS BlendUIHDRPS PresentSDRPS MagnifyPixelsPS""".split()

FAMILIES = {'ssao':(0,1,11,17), 'bitonic':(2,3,4,5,6), 'post':(7,10,12,13,14,19),
            'common':(8,9,15,16,18), 'display':(20,21,22,23)}


def bind(profiles, blobs):
    # Local, build-specific catalog and complete output hashes only. Reject partial,
    # repeated, conflicting or unrecognised inputs before writing any candidate.
    require(len(blobs) == len(profiles) == 25, 'AD incomplete catalog')
    catalog = {key:full for full,key in profiles}
    available = {digest(b):b for b in blobs}
    require(len(catalog) == len(set(catalog.values())) == len(available) == 25
            and catalog.keys() == available.keys(), 'AD ambiguous or stale catalog')
    return {catalog[k]:v for k,v in available.items()}


def desktop():
    # Core.vcxproj imports Desktop.props after Build.props on x64. Use the
    # shader settings, without invoking MSBuild or executing upstream C++.
    dxc, _ = kits()
    blobs = []
    for folder,src,files in [('ad-cs','ab-sample',ab_source.FILES),
                             ('ad-gfx','ab-graphics',ab_gsource.FILES)]:
        dest = ab_source.init_folder(folder)
        for name,(size,stamp) in files.items():
            data = (Path(src)/name).read_bytes()
            require(len(data) == size and digest(data).hex() == stamp, 'AD input source')
            (dest/name).write_bytes(data)
        names = [n for n in files if n.endswith('.hlsl')]
        if src == 'ab-sample':
            names.sort()
        for name in names:
            stage = name.removesuffix('.hlsl')[-2:].lower()
            _,_,blob,_ = ab_source.compile_stage(dxc, dest/name, stage, desktop=True)
            blobs.append((name,blob))
    require([Path(n).stem for n,_ in blobs] == ORDER, 'AD desktop order')
    return tuple(b for _,b in blobs)


def convert(exe, data, *, negative=False):
    src, dst = Path('ab-oracle/0.input'), Path('ad-output.rs')
    require(not src.exists() and not dst.exists(), 'AD stale conversion')
    with src.open('xb') as f:
        f.write(data)
    try:
        rc,out,_ = run(exe, 'ad-convert')
        if negative:
            require(rc == 1 and 'Z error AD ' in out and not dst.exists(), 'AD accepted graphics root')
            return
        require(rc == 0 and 'device=0' in out, 'AD convert failure')
        result = dst.read_bytes()
        require(32 <= len(result) <= 65536 and result[:4] == b'DXBC', 'AD converted root')
        print('AD ROOT', digest(data).hex(), digest(result).hex())
        return result
    finally:
        src.unlink(missing_ok=True)
        dst.unlink(missing_ok=True)


def plan(exe, blobs, model, graphics_root, transfer=None):
    compute, pairs, unused = select(blobs, model=model)
    require((len(compute),len(pairs),unused)==(20,4,0), 'AD stages')
    require(select(blobs[::-1],model=model)==(compute,pairs,unused), 'AD order')
    pool = roots(compute,pairs)
    require(len(pool)==5 and len({p.root for _,p in pairs}) == 1, 'AD profile inventory')
    g_root = pool[pairs[0][1].root]
    require(digest(g_root).hex() == '15964ae0173f5763601a16f6afa36ffc40947d5d51fd00361dcd316f8fd41659',
            'AD changed display profile')
    convert(exe,g_root,negative=True)
    derived = {token:convert(exe,root) for token,root in pool.items() if root != g_root}
    require(len(set(derived.values())) == 4, 'AD distinct roots')
    def assemble(mapping):
        items = []
        for s in compute:
            data = compute_record(derived[s.root],mapping[s.data])[:-8]+pack('<II',1,0)
            items.append((data,data[-48:]))
        for v,p in pairs:
            a,b = (replace(s,data=mapping[s.data]) for s in (v,p))
            items.append(graphics(a,b,graphics_root,24,p.alpha))
        return items
    whole = assemble({b:b for b in blobs})
    if transfer is None:
        return whole
    return whole,assemble(transfer)


def observe(exe, tag, route, blobs):
    name = f'ad-ref-{tag}-{route}'
    db, raw = Path(name+'.sodb').resolve(), Path('ad-reference.raw')
    order = slots(24,route)
    require(not db.exists() and not raw.exists(), 'AD stale reference')
    with recording(db):
        out = checked(exe,'ad',route)
    require([int(x) for x in re.findall(r'AD WARP slot=(\d+) created=1',out)] == order, 'AD WARP order')
    data = raw.read_bytes()
    raw.unlink()
    pos, states = 0, {}
    for i in order:
        n = 48 if i < 20 else 616
        body = data[pos:pos+n]
        pos += n
        programs = [i] if i < 20 else [20,i+1]
        codes = b''.join(sha1(blobs[j]).digest() for j in programs)
        require(len(body)==n and body[20:20+len(codes)]==codes, 'AD program mismatch')
        states[i] = body
    require(pos == len(data) and len(set(states.values())) == len(order), 'AD witness')
    compile_db(name,len(order)+2,True)
    return states,measure(name,True)


def verify(exe, tag, blobs, items, prepared, associations):
    paths = []
    try:
        for i,b in enumerate(blobs):
            path = Path(f'ab-oracle/{i}.ad')
            with path.open('xb') as f:
                paths.append(path)
                f.write(b)
        refs = [observe(exe,tag,r,blobs) for r in range(6)]
    finally:
        for path in paths:
            path.unlink()
    raw = refs[0][0]
    require(set(raw.values())=={b for _,b in items}, 'AD engine state mismatch')
    for r,(states,_) in enumerate(refs):
        require(states == {i:raw[i] for i in slots(24,r)}, 'AD partition states')
    require(len({b[:20] for b in raw.values()}) == 5, 'AD independent roots')
    for family,indices in FAMILIES.items():
        require(len({raw[i][:20] for i in indices}) == 1, 'AD family')
    for target in TARGETS:
        actual = decode(24, [measured[target] for _,measured in refs])
        links = associations('ad-'+tag,target,items)
        require(prepared[target] == refs[0][1][target] and
                all(links[raw[i]]==actual[i] for i in range(24)), 'AD compiled group mismatch')
        print(f'AD ENGINE {tag} {target} descriptors=24/24 mapped=24/24 values=48/48')
    return raw


def main(exe, inputs, graphics_root, build, associations, embedded, embedded_values):
    require([Path(n).stem for n,_,_ in inputs]==ORDER, 'AD SM6.0 order')
    old = tuple(b for _,b,_ in inputs)
    new = desktop()
    # AE constructs a batch from the prior run's manifest before deriving any
    # candidate roots from these desktop shaders or making AD reference calls.
    local = ab_strip.strip(new,scratch='ae-fixture')
    trials = {'62':ae_check.trial(exe,'full',new,local,3),
              'stripped':ae_check.trial(exe,'strip',local,new,4)}
    ae_built = {tag:build('ae-'+tag,states,new if tag=='62' else local)
                for tag,states in trials.items()}
    ae_names = ['ae-'+tag for tag in trials]
    ae_lock = seal(ae_names)
    print('AE SEALED',ae_lock)
    # Simulate a known prior build, then a separately stripped local copy.
    predicted = ab_strip.strip(new,scratch='ad-predict')
    catalog = tuple((b,digest(p)) for b,p in zip(new,predicted))
    stripped = ab_strip.strip(new[::-1],scratch='ad-local')[::-1]
    transfer = bind(catalog,sorted(stripped,key=digest))
    require(select(stripped,model=0x62) == ([],[],25), 'AD stripped fallback')
    for bad in (new,old,stripped[:-1]+(stripped[0],)):
        try:
            bind(catalog,bad)
        except ValueError:
            continue
        raise ValueError('AD stale local match')
    try:
        select(new)
    except ValueError:
        pass
    else:
        raise ValueError('AD mixed shader model')
    print('AD REJECT incompatible=4/4 rootless_without_profile=25/25 trusted_join=25/25')
    programs = {'60':old,'62':new,'stripped':stripped}
    shuffle = lambda data: tuple(sorted(data,key=lambda b:digest(b'AD'+b)))
    items = {'60':plan(exe,shuffle(old),0x60,graphics_root)}
    items['62'],items['stripped'] = plan(exe,shuffle(new),0x62,graphics_root,transfer)
    built = {tag:build('ad-'+tag,states,programs[tag]) for tag,states in items.items()}
    names = ['ad-'+tag for tag in items]
    frozen = seal(names)
    print('AD SEALED',frozen)
    native = {tag:verify(exe,tag,programs[tag],states,built[tag],associations)
              for tag,states in items.items()}
    for tag,trial in trials.items():
        ae_check.compare(tag,trial,ae_built[tag],items[tag],built[tag],associations)
    require(ae_lock == seal(ae_names), 'AE changed plan')
    for family,indices in FAMILIES.items():
        same = sum(embedded[i]==native['60'][i] for i in indices)
        print(f'AD RAW embedded_vs_runtime {family} identical={same}/{len(indices)}')
    raw = {'embedded':embedded, **native}
    values = {'embedded':embedded_values, **built}
    for a,b in [('embedded','60'),('60','62'),('62','stripped')]:
        count = len(set(raw[a].values()) & set(raw[b].values()))
        for t in TARGETS:
            keys,vals = values[a][t]
            other,more = values[b][t]
            print(f'AD MATCH {a} vs {b} {t} raw={count}/24 keys={len(keys&other)}/24 values={len(vals&more)}/48')
    for t in TARGETS:
        engine = associations('ad-60',t,items['60'])
        for family,indices in FAMILIES.items():
            keys = {engine[native['60'][i]] for i in indices}
            shared = len(keys & embedded_values[t][0])
            print(f'AD FAMILY {t} {family} engine_keys_in_embedded={shared}/{len(indices)}')
        require(len(embedded_values[t][0] & built['60'][t][0]) == 5, 'AD changed embedded overlap')
        for left,right in [('60','62'),('62','stripped')]:
            require(not built[left][t][0] & built[right][t][0], 'AD distinct builds unexpectedly overlap')
    require(seal(names)==frozen and '<no apps>' in checked(config,'apps'), 'AD change or cleanup')
    print('AE PASS independently_pinned=2 cleanup=1')
    print('AD PASS sealed=1 cleanup=1 engines=3 hardware=0 game=0')
