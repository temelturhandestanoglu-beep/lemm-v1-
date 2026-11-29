"""Optional clang-cl/MSVC SDK target checks. Expects the existing pinned cross toolchain."""
import argparse
import json
import os
from pathlib import Path
import subprocess

parser=argparse.ArgumentParser()
parser.add_argument('--out',required=True,type=Path)
out=parser.parse_args().out.resolve()
out.mkdir(parents=True,exist_ok=True)
repo=Path(__file__).resolve().parents[2]
cross=Path(os.environ['LEMMYLEVNI_CROSS_ROOT'])
llvm=cross/'usr/lib/llvm-20/bin'
msvc=cross/'msvc'
checks=[]


def run(cmd):
    p=subprocess.run(cmd,cwd=repo,capture_output=True,text=True)
    checks.append(dict(command=list(map(str,cmd)),exit=p.returncode,output=p.stdout+p.stderr))
    (out/'commands.json').write_text(json.dumps(checks,indent=2))
    if p.returncode:
        raise RuntimeError(p.stdout+p.stderr)


for arch,triple in [('x86_64','x86_64'),('x86','i686')]:
    aliases=out/arch
    aliases.mkdir(exist_ok=True)
    libpaths=[msvc/'crt/lib'/arch,msvc/'sdk/lib/ucrt'/arch,msvc/'sdk/lib/um'/arch]
    for d in libpaths:
        for lib in d.glob('*'):
            dest=aliases/lib.name.lower()
            if lib.is_file() and not dest.exists():
                dest.symlink_to(lib)
    for name in ['standalone','native'] if arch=='x86_64' else ['standalone']:
        obj=out/f'{name}-{arch}.obj'
        exe=obj.with_suffix('.exe')
        includes=[msvc/'crt/include']+[msvc/'sdk/include'/d for d in ('ucrt','um','shared','winrt')]
        run([llvm/'clang','--driver-mode=cl',f'--target={triple}-pc-windows-msvc','/nologo','/std:c++20','/EHsc','/MT','/O2',
             '/clang:-fms-compatibility-version=19.44','/I.',*['/imsvc'+str(d) for d in includes],
             '/c','/Fo'+str(obj),'--',repo/f'tests/fault_evidence/{name}.cpp'])
        run([llvm/'lld-link','/nologo','/subsystem:console','/out:'+str(exe),'/libpath:'+str(aliases),obj,'kernel32.lib'])
print('PASS linked x64 native and separate header-only x64/x86 console PE targets; cross-compile only')
