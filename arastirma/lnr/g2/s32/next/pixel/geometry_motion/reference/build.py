"""Build only the recorder DLL. Inputs are two public ABI headers and local Zig, no game assets."""
from pathlib import Path
import tempfile
import subprocess
import argparse
import hashlib
import json
import os

PINS={'MochizukiNrApi.h':'695469158d158addec477514ca0b7fbb3ed52e6058cde622d1d602414075c3eb',
      'MochizukiNrControls.h':'77b0fcc9dd1a380ccc7c97c18c2fbf1891382db42d6d9c3eec55899c95fe7292'}
IMPORTS={'d3d12':['D3D12CreateDevice'],'dxgi':['CreateDXGIFactory1'],
         'msvcrt':['memcpy','memset','wcsstr'],
         'kernel32':['GetCurrentProcessId','GetTickCount64','Sleep','WaitForSingleObject','FreeLibrary',
                     'CloseHandle','LoadLibraryExW','GetProcAddress','CreateEventW']}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(zig,headers):
    here=Path(__file__).resolve().parent
    work=here.parents[4]/'.work/geometry_motion/ref'
    out=work/'licensed/lnr_capture.dll'
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.resolve()!=out or out.exists():
        raise ValueError('new destination required')
    if any(sha(headers/k)!=v for k,v in PINS.items()):
        raise ValueError('use the two pinned ABI headers')
    with tempfile.TemporaryDirectory(dir=work) as temp:
        cwd=Path(temp)
        def run(*args):
            env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(cwd/'cache'),ZIG_LOCAL_CACHE_DIR=str(cwd/'local'),
                     TMPDIR=temp,TEMP=temp,TMP=temp)
            subprocess.run([str(zig.resolve()),*args],cwd=cwd,env=env,check=True)
        run('c++','-std=c++17','-target','x86_64-windows-gnu','-O1','-g0','-I',str(headers.resolve()),
            '-c',str(here/'capture.cpp'),'-o','capture.obj')
        for name,imports in IMPORTS.items():
            (cwd/(name+'.def')).write_text('LIBRARY '+name+'.dll\nEXPORTS\n'+'\n'.join(imports)+'\n',
                                          encoding='ascii')
            run('dlltool','-m','i386:x86-64','-d',name+'.def','-l',name+'.lib')
        run('lld-link','/dll','/noentry','/timestamp:0','/out:gm.dll','capture.obj',*(k+'.lib' for k in IMPORTS))
        raw=(cwd/'gm.dll').read_bytes()
        if raw[:2]!=b'MZ' or not all(k in raw for k in (b'gm_begin',b'gm_frame',b'gm_end',b'gm_profile')):
            raise ValueError('PE exports')
        with out.open('xb') as dest:
            dest.write(raw)
    return dict(abi=PINS,source=sha(here/'capture.cpp'),zig=sha(zig),
                recorder_sha256=sha(out),bytes=len(raw),windows_run=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('zig',type=Path)
    parser.add_argument('headers',type=Path)
    a=parser.parse_args()
    print(json.dumps(build(a.zig,a.headers),indent=2))
