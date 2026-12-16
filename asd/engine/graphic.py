"""Build the same controlled graphics batch for WARP and the AMD compiler lab.

Only the publisher below creates trusted profiles. No game-provided code, PSO
or root signature is eligible. All files live in a disposable test directory.
"""
from dataclasses import dataclass
from hashlib import sha1
import json
from pathlib import Path
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent)]
import cooked
import release_bind
from packages import kits
from shaders import chunks
from ue_shaders import vertex, pixel
from ue_fixture import fixture
from u_fixture import table
from u_library import Profile, digest, resolve, check, emit


@dataclass(frozen=True)
class Pins:
    profile: Profile
    root_digest: bytes


def build(work):
    """Produce two original SM6 VS/PS pairs and a single trusted serialized root."""
    dxc,_ = kits()
    def run(opts,src,out):
        subprocess.run([dxc,'/nologo',*opts,'/Fo',out,src],cwd=work,check=True,timeout=45)
    root=work/'graphic.rs'
    programs=[]
    for i in (0,7):
        pair=[]
        for stage,source in [('vs',vertex),('ps',pixel)]:
            src=work/f'graphic-{i}-{stage}.hlsl'
            full=src.with_suffix('.full')
            raw=src.with_suffix('.bin')
            src.write_text(source(i),encoding='ascii')
            run(['/T',stage+'_6_0','/E','main'],src,full)
            if not programs and not pair:
                run(['/dumpbin','/extractrootsignature'],full,root)
            check(chunks(full)[b'RTS0']==chunks(root)[b'RTS0'],'unexpected signature')
            run(['/dumpbin','/Qstrip_rootsignature'],full,raw)
            check(chunks(raw)[b'DXIL']==chunks(full)[b'DXIL'],'changed program')
            pair.append(raw.read_bytes())
        programs.append(tuple(pair))
    return tuple(programs),root.read_bytes()


def build_id(depth):
    check(type(depth) is int and depth in (24,32),'unknown depth format')
    return digest(b'lab-graphic-sm6-alpha-msaa-attribute-v1-'+bytes([depth]))


def inputs(pairs,root,depth):
    """Publisher side. Opaque UE references are independent of code bytes."""
    check(len(pairs)==2 and all(len(pair)==2 for pair in pairs) and root,'publisher')
    tokens=[(b'vertex'+bytes([i]),b'pixel'+bytes([i])) for i in range(2)]
    cache,_=fixture([(i,v) for i in range(2) for v in range(16)], tokens, 7281)
    entries=[(sha1(key).digest(),stage,code) for keys,pair in zip(tokens,pairs)
             for key,stage,code in zip(keys,(0,3),pair)]
    inventory=tuple((key,stage,digest(code)) for key,stage,code in entries)
    check(len({h for _,_,h in inventory})==4,'program inventory')
    profile=Profile(build_id(depth),digest(cache),inventory,depth)
    return Pins(profile,digest(root)),cache,entries


def prepare(pins,cache,archive,root,depth):
    check(pins.profile.depth==depth and digest(root)==pins.root_digest,'wrong renderer profile')
    plan=resolve(pins.profile,build_id(depth),[archive],cache,limit=32)
    check(not plan.compute and len(plan.draws)+len(plan.excluded)==32,'wrong graphics coverage')
    if not plan.draws:
        return pack('<I',0)
    return emit(plan,{key:root for key in plan.roots()})


def packet(pairs,root,depth):
    """Return an in-memory B/B/B/G batch compatible with lab.exe u-import."""
    pins,cache,entries=inputs(pairs,root,depth)
    # Exercise the envelope reader in both native WARP and AMD runs. These are
    # controlled inputs: one map per shader, opaque padding, no game assets.
    wrapped = table([(k,f,bytes(28)+p+pack('<I',4)) for k,f,p in entries[::-1]])
    maps = [dict(ShaderMapHash=sha1(b'synthetic-map'+k).hexdigest(),Assets=['lab'])
            for k,_,_ in entries]
    info = json.dumps(dict(AssetInfoVersion=2,ShaderCodeToAssets=maps)).encode()
    # The fixture producer and its verifier run in the same disposable process.
    # Never manufacture these pins from a discovered installation.
    release = release_bind.Release(pins.profile,pins.root_digest,digest(wrapped),digest(info))
    archive = release_bind.bind(release,build_id(depth),depth,cache,wrapped,info,root)
    check(archive == cooked.repack(wrapped,info,pins.profile.inventory),'full-reader mismatch')
    return prepare(pins,cache,archive,root,depth)


def run(work):
    pairs,root=build(work)
    # Native references come from the compiler output, never from the reader.
    with (work/'graphic_pins.h').open('w',encoding='ascii') as f:
        for name,raw in [('rootPin',root),('vs0',pairs[0][0]),('vs1',pairs[1][0]),
                         ('ps0',pairs[0][1]),('ps1',pairs[1][1])]:
            f.write(f'alignas(16) const unsigned char {name}[] = {{\n')
            for j in range(0,len(raw),32):
                f.write(','.join(map(str,raw[j:j+32]))+',\n')
            f.write('};\n')
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/O2','/DNOMINMAX','/utf-8',
                    '/I',work,HERE/'graphic_warp.cpp','/link','d3d12.lib','dxgi.lib','d3dcompiler.lib'],
                   cwd=work,check=True,timeout=90)
    def invoke(data,depth,expected):
        result=subprocess.run([work/'graphic_warp.exe',str(depth)],input=data,cwd=work,
                              capture_output=True,timeout=60)
        line=result.stdout.decode('ascii',errors='replace').strip()
        print(line)
        check(result.returncode==expected and line.startswith('GRAPHIC '+('OK' if not expected else 'REJECT')),
              ('native graphics',result.returncode,result.stderr[:400]))
        return line
    for depth in (24,32):
        data=packet(pairs,root,depth)
        print(f'GRAPHIC batch depth={depth} bytes={len(data)} sha256={digest(data).hex()}')
        check('hits=32 fallback=0' in invoke(data,depth,0),'full preparation')
    pins,cache,entries=inputs(pairs,root,24)
    missing=prepare(pins,cache,table(entries[:-1]),root,24)
    check('hits=16 fallback=16' in invoke(missing,24,0),'missing PS')
    for bad in (data[:-1],data+b'X',data[:-2]+bytes([data[-2]^1,data[-1]]),
                data[:50]+bytes([data[50]^1])+data[51:],pack('<I',33)):
        invoke(bad,32,2)
    invoke(data,24,2)
    print('GRAPHIC PASS matched_draws=96 pixels=393216 hits=80 fallback=16 '
          'negative=6 profiles=2 adapter=WARP game=0')


if __name__=='__main__':
    with TemporaryDirectory(prefix='gfx-lab-') as temp:
        run(Path(temp).resolve())
