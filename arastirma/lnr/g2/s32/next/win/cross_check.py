"""Local offline cross-link check. No Windows execution claim."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile


def cross(archive,pkg,upstream,zig,sdk,work,cache):
    work.mkdir(parents=True)
    root=work/'Özel ölçüm ıİ'
    with zipfile.ZipFile(archive) as z:
        if z.testzip() or hashlib.sha256(z.read('package.json')).hexdigest()!=pkg:
            raise ValueError('Wrong source package')
        for entry in z.namelist():
            if not (root/entry).resolve().is_relative_to(root.resolve()) or '\\' in entry:
                raise ValueError('Unexpected path')
        z.extractall(root)
    sys.path[:0]=[str(root),str(root/'game')]
    import win,model_id,platform_build as pb
    from instrument import wire
    meta=win.package(root,pkg)
    pin=model_id.checked(root,meta)
    tree=work/'Çapraz test'
    tree.mkdir()
    for d in ('ball','share','putt'):
        shutil.copytree(upstream/d,tree/d)
    shutil.copyfile(upstream/'Makefile',tree/'Makefile')
    pb.port(tree,root,pin)
    env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(cache/'global'),
             ZIG_LOCAL_CACHE_DIR=str(cache/'local'))
    out=pb.build(zig,sdk,tree,work/'obj',env,wire)
    spec=meta['candidate']
    files={}
    for name in ('neverball.exe','stock.exe','mapc.exe','g2cpu.exe',*sorted(pb.DLLS)):
        p=out/name
        if b'pei-x86-64' not in subprocess.check_output(['objdump','-f',p]):
            raise ValueError('Wrong PE architecture')
        info=subprocess.check_output(['objdump','-p',p]).decode(errors='replace')
        files[name]=dict(bytes=p.stat().st_size,sha256=pb.digest(p),
                         imports=[s.strip().split(': ')[1] for s in info.splitlines() if 'DLL Name:' in s])
    game=(out/'neverball.exe').read_bytes()
    stock=(out/'stock.exe').read_bytes()
    for expected in ((root/'selected.lnr').read_bytes(),spec['sha256'].encode(),
                     b'LNR loaded ',b'LNR evaluated ',b'LNR session ',b'LNR telemetry '):
        if expected not in game or expected in stock:
            raise ValueError('Missing game pin or contaminated baseline')
    if b'glXGetCurrentDisplay' in game or b'WGL adapter ' not in game:
        raise ValueError('Wrong port')
    return dict(archive=pb.digest(archive),package=pkg,model=spec['sha256'],version=spec['version'],
                candidate=spec['name'],compiled='x86_64-windows-gnu',compiler='Zig 0.13.0',
                platform='Linux cross-link',files=files,windows_runtime=None)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('archive','upstream','zig','sdk','work','cache'):
        parser.add_argument(arg,type=Path)
    parser.add_argument('--package',required=True)
    a=parser.parse_args()
    report=cross(a.archive.resolve(),a.package,a.upstream.resolve(),a.zig.resolve(),a.sdk.resolve(),
                 a.work.resolve(),a.cache.resolve())
    (a.work/'cross.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['candidate'],report['archive'])
