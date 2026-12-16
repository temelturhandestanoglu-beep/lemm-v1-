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
import packages
import timing

WARP = '700769c2beeea43561f0a0e4337532fbd712be37db8a005ab72f17823f34f3f5'
DLL = '8b8b327d7c8afad4b0af38a0720b218194947e861d3bf2853bfb79c45d40377d'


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
    subprocess.run([*cl,ENGINE/'dc_oracle.cpp'],check=True,timeout=60)
    dc_ci.native(work,'shaders')
    blobs = tuple(Path(name+'.bin').read_bytes() for name in ('root','vs','packed','ps'))
    classic = [dc.plan(dc.PINS,dc.BUILD,blobs,w) for w in (False,True)]
    rows = tuple(dict.fromkeys(classic[0]+classic[1]))
    need(sha256(packet(rows)).hexdigest() == dc.BATCH,'renderer state drift')
    Path('shaders').mkdir()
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
    subprocess.run([*cl,'/W4',HERE/'pgp.cpp','/link','d3d12.lib','dxgi.lib'],
                   check=True,timeout=60)


if __name__ == '__main__':
    need(os.name=='nt' and os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd'
         and os.environ.get('GITHUB_ACTIONS')=='true','CI scratch only')
    with TemporaryDirectory(dir=os.environ['RUNNER_TEMP']) as tmp, chdir(tmp):
        work = Path(tmp).resolve()
        stage()
        prepare(work)
        subprocess.run([work/'pgp.exe','check'],check=True,timeout=60)
        timing.run(work)
