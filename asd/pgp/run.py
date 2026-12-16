"""Isolated WARP experiment on a DXC port of the pinned renderer, no game or driver install."""
from contextlib import chdir
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from shutil import copy2
from struct import unpack_from
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / 'engine'
sys.path[:0] = [str(HERE), str(ENGINE), str(HERE.parent)]
import dc_ci
import dc_plan as dc
from dc_plan import need
from inventory import get
from o_select import packet
from compare import rows
from experiment import TARGETS
from phase2 import checked
from phase11 import BASE, check_desc, field, fixture_fits, metadata, Snapshot
import packages
import timing
import outcome

WARP = '700769c2beeea43561f0a0e4337532fbd712be37db8a005ab72f17823f34f3f5'
DLL = '8b8b327d7c8afad4b0af38a0720b218194947e861d3bf2853bfb79c45d40377d'
DXIL = {
    'VSMain':'02a1814e59ad9f5b043e00778b9c836f0c44eb7d6cfea5db3a52f88d691e94d7',
    'VSMainPacked':'6c698babec05a0a38a1c9f405c4509a972ee3c19b329e19c8faa066cb16e33a7',
    'PSMain':'14f85bde25b036f2be27ed73767e94daff7a0f1515de6851bfc9b901556aed30',
}


def stage():
    data = get('microsoft.direct3d.warp/1.0.23/microsoft.direct3d.warp.1.0.23.nupkg')
    need(sha256(data).hexdigest() == WARP, 'WARP package pin')
    with ZipFile(BytesIO(data)) as z:
        dll = z.read('build/native/bin/x64/d3d10warp.dll')
    need(sha256(dll).hexdigest() == DLL, 'WARP DLL pin')
    Path('WARP').mkdir()
    Path('WARP/d3d10warp.dll').write_bytes(dll)
    need(packages.SDK == '1.621.0', 'SDK revision')
    packages.get(packages.SDK)
    Path('D3D12').mkdir()
    for name in ('D3D12Core.dll', 'd3d12SDKLayers.dll'):
        copy2(packages.bins(packages.SDK)/name, 'D3D12')
    print('PGP_RUNTIME SDK=621 WARP=1.0.23 sha256='+DLL)


def prepare(work):
    dc_ci.inputs(work)
    cl = ['cl','/nologo','/EHsc','/std:c++20','/utf-8','/O2','/DNOMINMAX',
          '/I',work,'/I',work/packages.SDK/'build/native/include']
    subprocess.run([*cl,ENGINE/'dc_oracle.cpp'],check=True,timeout=120)
    dc_ci.native(work,'shaders')
    blobs = tuple(Path(name+'.bin').read_bytes() for name in ('root','vs','packed','ps'))
    classic = [dc.plan(dc.PINS,dc.BUILD,blobs,w) for w in (False,True)]
    rows = tuple(dict.fromkeys(classic[0]+classic[1]))
    need(sha256(packet(rows)).hexdigest() == dc.BATCH,'renderer state drift')
    Path('shaders').mkdir()
    # Keep the legacy renderer on the system WARP path it already uses. The
    # alternative WARP runtime is loaded explicitly only by pgp.exe for DXIL.
    dc_ci.native(work,'reference')
    need(dc.unpack(Path('ref.batch').read_bytes(),8)==classic[0]+classic[1],'wrong SM5 profile')
    frames = Path('reference.rgba').read_bytes()
    size = 64*64*4
    need(len(frames)==8*size and frames[:size]==frames[4*size:5*size],'SM5 outline reuse')
    Path('shaders/sm5.rgba').write_bytes(frames[:4*size]+frames[5*size:])
    for i,row in enumerate(rows):
        Path('shaders/'+str(i)).write_bytes(row)
    dxc,_ = packages.kits()
    for role,entry,profile,stage_id in (
            ('vs','VSMain','vs_6_0',1), ('packed','VSMainPacked','vs_6_0',1),
            ('ps','PSMain','ps_6_0',0)):
        target = Path('shaders', role)
        subprocess.run([dxc,'/nologo','/T',profile,'/E',entry,'/Fo',target,'voxel.hlsl'],
                       check=True,timeout=30)
        raw = target.read_bytes()
        parts = dc.chunks(raw)
        need(b'DXIL' in parts and unpack_from('<I',parts[b'DXIL'])[0] ==
             (stage_id << 16 | 0x60),'expected DXIL SM6.0')
        print('PGP_DXIL',entry,profile,sha256(raw).hexdigest())
        need(sha256(raw).hexdigest() == DXIL[entry], 'DXIL revision changed')
    subprocess.run([*cl,'/W4',HERE/'pgp.cpp','/link','d3d12.lib','dxgi.lib'],
                   check=True,timeout=60)


def compile_objects(work):
    # packages.soc was resolved before chdir. Always use the current pinned
    # SDK and the plugin verified in this runner's private workspace.
    packages.get(packages.NEW)
    soc = packages.bins(packages.SDK) / 'D3D12StateObjectCompiler.exe'
    dll = packages.plugin(packages.NEW)
    version,family,abi = TARGETS['RDNA4']
    need(version==packages.NEW,'plugin target')
    subprocess.run([work/'pgp.exe','capture'],check=True,timeout=60)
    for name,objects in [('split',8),('whole',7)]:
        source = Path(name+'.sodb')
        path = Path(name+'.psdb')
        checked(soc,'checkpoint-db',source)
        out = checked(soc,'compile','--show-info-queue','--single-threaded',
                      '--plugin',dll,'--adapter-family',family,
                      '--abi',abi,source,path)
        check_desc(out,BASE)
        need(tuple(field(out,k) for k in ('Compiler Version','Adapter Family','ABI Version')) ==
             (version,family,abi),'AMD compiler identity')
        need(rows(path,'PRAGMA quick_check')==[('ok',)] and
             not rows(path,'PRAGMA foreign_key_check'),'PSDB integrity')
        need(fixture_fits(Snapshot(metadata(path,'app_id'),metadata(path,'compiler_id'),set(),{}),
                          'RDNA4'),'wrong target')
        def size(table):
            return rows(path,'SELECT count(*) FROM '+table)[0][0]
        names = rows(path,'SELECT key,version FROM groupkeys')
        payload = rows(path,'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON k.keyid=v.keyid')
        print(f'PGP_AMD mode={name} sodb={source.stat().st_size} psdb={path.stat().st_size} '
              f'objects={objects} names={names} groups={size("groups")} keys={size("keys")} '
              f'values={len(payload)} bytes={sum(len(x[2]) for x in payload)}')
        refs = rows(path,'SELECT a.key,a.version,b.key FROM groups g '
                    'JOIN groupkeys a ON a.keyid=g.groupkeyid JOIN keys b ON b.keyid=g.valuekeyid')
        if (name=='split' and not size('groups') and not size('keys') and not size('vals')
                and outcome.unsupported(out,names,refs,payload)):
            print('PGP_REJECT reason=offline_tier split_output_accepted=0 retry=whole')
            continue
        need(outcome.complete(out,names,refs,payload,split=name=='split') and
             len(refs)==size('groups') and size('keys')*2==size('vals')==len(payload),
             'state object offline compilation')
        print('PGP_VERIFIED mode='+name+' target='+family+' registration=0')


if __name__ == '__main__':
    need(os.name=='nt' and os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd'
         and os.environ.get('GITHUB_ACTIONS')=='true','CI scratch only')
    with TemporaryDirectory(dir=os.environ['RUNNER_TEMP']) as tmp, chdir(tmp):
        work = Path(tmp).resolve()
        stage()
        prepare(work)
        def probe(mode):
            print('PGP_PROBE',mode)
            return subprocess.run([work/'pgp.exe',mode],timeout=90).returncode
        probes=[probe(mode) for mode in ('bind','normal','check')]
        if any(probes):
            for code in ('0','7','2','9','1','3'):
                print('PGP_TRY',code)
                subprocess.run([work/'pgp.exe','smoke',code],timeout=30)
        try:
            compile_objects(work)
        finally:
            if not any(probes):
                timing.run(work)
        need(not any(probes),'failed comparisons')
