"""Lab-only first use. A fixed v28 capture and a matching raw v2 SM6 archive.

The publisher generates its pins and the native reference before constructing
the archive. Only the four lab programs are eligible. No external input.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from statistics import median
from struct import pack, unpack_from
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from packages import kits
from u_fixture import table
from u_library import check, digest, read_library
import ue_index

GUID = b'lab-cs-record-01'
HEADER = pack('<QIIB16sQQ',0x5049504543414348,28,9801,53,GUID,49+4*24,0)
ROOT = bytes.fromhex('3d033eac9ac6787c8bf46bd63087bac6b0a43056ef6e0041fab522da9087fff7')
BUILD = digest(HEADER+b'cs_6_0/raw-uav-v1')
KEYS = (4100,4077,4501,4350)


def token(i):
    return digest(b'opaque-CS-ref-'+bytes([i]))[:20]


def capture():
    # Physical descriptor order, TOC order, archive order and requested order
    # are all independent. A tie on first frame is resolved by bind count.
    bodies, toc = bytearray(), []
    for i in (3,1,2,0):
        ref = token(i)
        row = pack('<IQQ16sqqQqIi',KEYS[i],49+len(bodies),24,GUID,
                   (35,901,1,35)[i],1700,1,(7,3,4,2)[i],KEYS[i],1)
        toc.append(row+ref+pack('<QHq',1,0,1))
        bodies += pack('<I',0)+ref
    return (HEADER+bytes(bodies)+pack('<QBIi',0x544F435354415232,0,0,4)+
            b''.join(reversed(toc))+pack('<Q',0x454F462D4D41524B))


@dataclass(frozen=True)
class Profile:
    build: bytes
    root: bytes
    cache: bytes
    programs: tuple


def pins(programs):
    hashes = tuple(map(digest,programs))
    check(len(hashes)==len(set(hashes))==4,'fixed shader inventory')
    root = (HERE/'pipeline_warp.cpp').read_text(encoding='utf-8')
    root = root[root.index('D3D12_ROOT_PARAMETER p{};'):root.index('vs = compile(')]
    check(digest(root.encode())==ROOT,'root source changed')
    return Profile(BUILD,ROOT,digest(capture()),hashes)


def plan(profile, cache, archive, limit):
    check(type(limit) is int and 0<=limit<=4,'limit')
    check(profile.build==BUILD and profile.root==ROOT,'build or root')
    check(type(cache) is bytes and len(cache)==49+96+17+4*114+8 and
          cache.startswith(HEADER) and digest(cache)==profile.cache,'cache')
    eligible = {k:digest(pack('<I',0)+token(i)) for i,k in enumerate(KEYS)}
    ranked = ue_index.rank(cache,eligible,4)
    check(set(ranked)==set(KEYS),'unsupported, unranked or unknown body')
    # Strictly limited compute layout. Check the TOC references as well as
    # the independently pinned serialized descriptor for every key.
    for j in range(4):
        pos=49+96+17+j*114
        k,at,n=unpack_from('<IQQ',cache,pos)
        check(n==24 and unpack_from('<i',cache,pos+72)[0]==1 and
              cache[pos+76:pos+96]==cache[at+4:at+n]==token(KEYS.index(k)), 'shader link')
    library=read_library(archive)
    known={token(i):i for i in range(4)}
    for ref,(freq,blob) in library.items():
        check(ref in known and freq==5 and digest(blob)==profile.programs[known[ref]],
              'unapproved program')
    # Missing programs stay on the application path. No placeholder or
    # substituted shader enters preparation.
    out=[]
    for k in ranked:
        i=KEYS.index(k)
        if token(i) in library and len(out)<limit:
            out.append((i,library[token(i)][1]))
    return out


def build(work):
    compiler,_=kits()
    shaders=[]
    for i in range(4):
        src=work/f'cs{i}.hlsl'
        dest=src.with_suffix('.dxil')
        src.write_text('RWByteAddressBuffer a:register(u0); [numthreads(1,1,1)] '
                       'void main(){a.Store(0,'+str(30400+i)+'u);}',encoding='ascii')
        subprocess.run([compiler,'/nologo','/T','cs_6_0','/E','main','/Fo',dest,src],
                       cwd=work,check=True,timeout=30)
        shaders.append(dest.read_bytes())
    profile=pins(shaders)
    # The executable's own reference contains only the developer's freshly
    # compiled shaders, never bytes parsed from a candidate archive.
    with (work/'record_pins.h').open('w',encoding='ascii') as h:
        for i,blob in enumerate(shaders):
            h.write(f'alignas(16) const unsigned char csRef{i}[] = {{\n')
            for j in range(0,len(blob),32):
                h.write(','.join(map(str,blob[j:j+32]))+',\n')
            h.write('};\n')
        h.write('const D3D12_SHADER_BYTECODE trusted[] = {\n')
        for i in range(4):
            h.write(f'{{csRef{i}, sizeof(csRef{i})}},\n')
        h.write('};\n')
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/O2','/DNOMINMAX','/utf-8',
                    '/I',work,HERE/'record_warp.cpp','/link','d3d12.lib','dxgi.lib','d3dcompiler.lib'],
                   cwd=work,check=True,timeout=90)
    return profile,shaders


def wire(rows):
    return pack('<I',len(rows))+b''.join(pack('<II',i,len(blob))+blob for i,blob in rows)


def run(work):
    profile,shaders=build(work)
    cache=capture()
    lib=table([(token(i),5,shaders[i]) for i in (1,3,0,2)])
    short=table([(token(i),5,shaders[i]) for i in (1,3,0)])
    print(f'RECORD fixture digest={sha256(lib).hexdigest()} bytes={len(lib)} '
          f'cache_bytes={len(cache)} source=lab model=cs_6_0')
    def invoke(packet):
        return subprocess.run([work/'record_warp.exe'],cwd=work,input=packet,capture_output=True,
                              timeout=30)
    valid=wire(plan(profile,cache,lib,4))
    for bad in (valid[:-1],valid+b'X',valid[:-1]+bytes([valid[-1]^1]),
                wire([(0,shaders[1])]),wire([(0,shaders[0])]*2),pack('<I',5)):
        p=invoke(bad)
        check(p.returncode==2 and b'RECORD REJECT' in p.stdout,'native guard')
    arms=('direct','full','limited','partial')
    settings={'direct':(None,0,0),'full':(lib,4,15),'limited':(lib,2,5),'partial':(short,4,11)}
    summary={a:[] for a in arms}
    for j in range(4):
        for a in arms[j:]+arms[:j]:
            source,limit,expected=settings[a]
            t=perf_counter_ns()
            packet=wire([] if source is None else plan(profile,cache,source,limit))
            planning=perf_counter_ns()-t
            proc=invoke(packet)
            check(proc.returncode==0 and proc.stdout.startswith(b'RECORD OK '),
                  ('native control',proc.returncode,proc.stdout[:256]))
            raw=proc.stdout.decode('ascii').strip().split()[2:]
            z={k:int(v) for k,v in (word.split('=') for word in raw)}
            check(z['prepared_mask']==expected and z['hits']==expected.bit_count() and
                  z['fallback']+z['hits']==4 and z['verified']==4,'coverage or output')
            summary[a].append((z['request_ns'],planning+z['prep_ns']+z['request_ns']))
            print(f'RECORD trial={j} mode={a} plan_ns={planning} '+' '.join(raw))
    for a in arms:
        request,combined=[median(x) for x in zip(*summary[a])]
        print(f'RECORD median mode={a} n=4 request_ns={request} combined_ns={combined}')
    print('RECORD PASS processes=16 negative=6 verified=64 first_requests=64 '
          'prepared_hits=36 fallback=28 adapter=WARP game=0')


if __name__=='__main__':
    with TemporaryDirectory(prefix='record-lab-') as tmp:
        run(Path(tmp).resolve())
