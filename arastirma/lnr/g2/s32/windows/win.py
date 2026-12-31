"""Source-only local Windows lab. No machine-wide actions."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
from urllib.parse import quote
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parent
PRIVATE=ROOT/'local'
ACTIVE='active'
BASE='stock'
NATIVE={'g2cpu.exe','neverball.exe','weights.g2'}
RUNTIME={'SDL2.dll','SDL2_ttf.dll','libjpeg-8.dll','libpng16-16.dll','zlib1.dll','libz-1.dll'}


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_path(path, folder=False):
    info = path.lstat()
    linked = stat.S_ISLNK(info.st_mode)
    if linked or getattr(info,'st_file_attributes',0) & 1024:
        raise ValueError('Linked path: '+path.name)
    if folder:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('Missing private directory')
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:
        raise ValueError('Expected an unshared file '+path.name)
    return info


def directory(p):
    p.mkdir(exist_ok=True)
    check_path(p, True)
    return p


def deposit(p,data):
    with p.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def filehash(p):
    check_path(p)
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def relative(s):
    pieces=s.split('/')
    if any(n in ('','.','..') or re.search(r'[:\\]',n) for n in pieces):
        raise ValueError('Invalid archive name')
    return pieces


def package(root, identifier):
    check_path(root,True)
    manifest=root/'package.json'
    if filehash(manifest)!=identifier:
        raise ValueError('Package mismatch')
    meta=json.loads(manifest.read_bytes())
    if meta['platform']!='windows-x86_64' or meta['fmt']!='lnr-windows-src-1':
        raise ValueError('Unrecognized format')
    allowed=set(meta['files'])|{'LNR.ps1','package.json'}
    def reject_extra(directory, prefix=''):
        for path in directory.iterdir():
            if not prefix and path.name=='local':
                check_path(path,True)
                continue
            item=prefix+path.name
            if path.is_dir():
                check_path(path,True)
                if not any(n.startswith(item+'/') for n in allowed):
                    raise ValueError('Unexpected source directory')
                reject_extra(path,item+'/')
            elif item not in allowed:
                raise ValueError('Unexpected source entry')
    reject_extra(root)
    for key,value in meta['files'].items():
        *parents,leaf=relative(key)
        base=root
        for part in parents:
            base=base/part
            check_path(base,True)
        if filehash(base/leaf)!=value:
            raise ValueError('Package file modified: '+key)
    return meta


@contextmanager
def lock(folder):
    check_path(folder, True)
    path=folder/'session.lock'
    if path.exists() or path.is_symlink():
        check_path(path)
    with path.open('a+b') as fd:
        if os.name=='nt':
            import msvcrt
            fd.seek(0)
            msvcrt.locking(fd.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(fd.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def inventory(home):
    files={}
    for p in home.iterdir():
        if p.is_dir():
            check_path(p,True)
            for name,digest in inventory(p).items():
                files[p.name+'/'+name]=digest
        elif p.name!='owner.json':
            files[p.name]=filehash(p)
        else:
            check_path(p)
    return files


def receipt(folder, key, package_id, model):
    files=inventory(folder)
    if key==ACTIVE and (set(files)!=(NATIVE|RUNTIME) or files['weights.g2']!=model):
        raise ValueError('Foreign or wrong client')
    if key==BASE and not {'stock.exe','data/map-easy/easy.sol','data/map-easy/fence.sol'} <= files.keys():
        raise ValueError('Missing uninstrumented build')
    note=dict(owner='lnr-windows-v1', role=key, package=package_id, model=model,
              inode=check_path(folder,True).st_ino,files=files)
    return dict(note,installation=sha(canonical(note)))


def issue(folder, key, package_id, model):
    note=receipt(folder,key,package_id,model)
    deposit(folder/'owner.json',canonical(note))
    return note


def audit(home, key, package_id, model):
    folder=home/key
    check_path(folder,True)
    p=folder/'owner.json'
    check_path(p)
    expected=receipt(folder,key,package_id,model)
    if key==ACTIVE and {item.name for item in folder.iterdir()}!=NATIVE|RUNTIME|{'owner.json'}:
        raise ValueError('Foreign file or directory')
    if p.read_bytes()!=canonical(expected):
        raise ValueError('Installation receipt mismatch')
    return expected


def rollback(home, package_id, model):
    # Caller holds the process lock for the whole session.
    marker=home/'playing.lock'
    if marker.exists() or marker.is_symlink():
        check_path(marker)
        # A running Windows client denies this open at the kernel level.
        with marker.open('rb'):
            pass
    note=audit(home,ACTIVE,package_id,model)
    folder=home/ACTIVE
    for f in sorted(note['files']):
        if filehash(folder/f)!=note['files'][f]:
            raise ValueError('Installation modified')
    for f in sorted(note['files'],key=lambda name:name!='neverball.exe'):
        (folder/f).unlink()
    (folder/'owner.json').unlink()
    folder.rmdir()
    return {'removed':note['installation']}


def candidate(root, meta, identity):
    model=root/'selected.g2'
    spec=meta['candidate']
    parsed=identity.parse(model.read_bytes())
    if any(spec.get(k)!=val for k,val in parsed.items()):
        raise ValueError('Model identity disagreement')
    if spec['name']=='s32' and spec['sha256']!=identity.ORIGINAL:
        raise ValueError('Wrong original')
    if spec['default_on'] or spec['fg'] or spec['toggle']!='F3':
        raise ValueError('Unexpected settings')
    pin=identity.pin_header(model,spec['name']).encode()
    if sha(pin)!=meta['pin']:
        raise ValueError('Generated pin mismatch')
    return pin


def fetch(url, path, verify, offline, size=64*1024*1024):
    if path.exists() or path.is_symlink():
        check_path(path)
        if not verify(path.read_bytes()):
            raise ValueError('Invalid cached bytes: '+path.name)
        return
    if offline:
        raise FileNotFoundError('Missing cache item: '+path.name)
    with urlopen(url, timeout=120) as response:
        if not response.geturl().startswith('https://'):
            raise ValueError('Expected secure transport')
        data=response.read(size+1)
    if len(data)>size or not verify(data):
        raise ValueError('Download identity mismatch: '+path.name)
    deposit(path,data)


def native_inputs(cache, target, deps, pb, offline=False):
    for key,pin in pb.PINS.items():
        if key==('zig.whl' if os.name=='nt' else 'zigwin.whl'):
            continue
        fetch(pin['url'],cache/key,lambda b:sha(b)==pin['sha256'] and len(b)==pin['bytes'],
              offline,pin['bytes'])
    index=cache/'tree.json'
    fetch(f'https://api.github.com/repos/{deps.REPO}/git/trees/{deps.REV}?recursive=1',
          index,lambda b:deps.tree_hash(b)==deps.TREE,offline)
    files=deps.selected(json.loads(index.read_bytes()))
    stash=directory(cache/'objects')
    for key,digest in sorted(files.items()):
        item=stash/digest
        url=f'https://raw.githubusercontent.com/{deps.REPO}/{deps.REV}/{quote(key)}'
        fetch(url,item,lambda b:hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==digest,offline)
        pb.write(target.joinpath(*relative(key)),item.read_bytes())


def isolated(folder):
    env={k:v for k,v in os.environ.items() if k.upper() in
         ('SYSTEMROOT','WINDIR','OS','PROCESSOR_ARCHITECTURE','COMSPEC','NUMBER_OF_PROCESSORS')}
    env.update(TEMP=str(folder),TMP=str(folder),TMPDIR=str(folder),USERPROFILE=str(folder),
               HOME=str(folder),APPDATA=str(folder),LOCALAPPDATA=str(folder),
               SDL_AUDIODRIVER='dummy',NUMBER_OF_PROCESSORS='1')
    if os.name=='nt':
        env['PATH']=str(Path(os.environ['SystemRoot'])/'System32')
    return env


def prepare(pkg,meta,pin,offline):
    import game_deps as deps
    import platform_build as pb
    from instrument import wire
    model=meta['candidate']['sha256']
    if (PRIVATE/ACTIVE).exists():
        audit(PRIVATE,BASE,pkg,model)
        return audit(PRIVATE,ACTIVE,pkg,model)['installation']
    cache=directory(PRIVATE/'cache')
    with tempfile.TemporaryDirectory(prefix='build-',dir=PRIVATE) as staging:
        staging=Path(staging)
        tree=directory(staging/'source')
        native_inputs(cache,tree,deps,pb,offline)
        libs=staging/'sdk'
        exe=pb.compiler(cache,staging/'tools')
        pb.sdk(cache,libs)
        pb.port(tree,ROOT,pin)
        env=isolated(staging)
        env.update(ZIG_GLOBAL_CACHE_DIR=str(staging/'global'),ZIG_LOCAL_CACHE_DIR=str(staging/'tmp'))
        binaries=pb.build(exe,libs,tree,staging/'obj',env,wire)
        if not (PRIVATE/BASE).exists():
            base=directory(staging/'original')
            for key in RUNTIME|{'stock.exe'}:
                shutil.copyfile(binaries/key,base/key)
            for src in sorted((tree/'data').rglob('*.map')):
                if not src.name.endswith('.autosave.map'):
                    subprocess.run([binaries/'mapc.exe',src.relative_to(tree).as_posix(),'data'],
                                   env=env,cwd=tree,check=True,timeout=120)
                    if not src.with_suffix('.sol').is_file():
                        raise ValueError('Map not compiled')
            (tree/'data').rename(base/'data')
            issue(base,BASE,pkg,model)
            base.rename(PRIVATE/BASE)
        audit(PRIVATE,BASE,pkg,model)
        client=directory(staging/'install')
        for key in RUNTIME|{'neverball.exe','g2cpu.exe'}:
            shutil.copyfile(binaries/key,client/key)
        shutil.copyfile(ROOT/'selected.g2',client/'weights.g2')
        issue(client,ACTIVE,pkg,model)
        client.rename(PRIVATE/ACTIVE)
    return audit(PRIVATE,ACTIVE,pkg,model)['installation']


def launch(meta, pkg, level, height, route, stock=False):
    import checks
    spec=meta['candidate']
    model=spec['sha256']
    base=audit(PRIVATE,BASE,pkg,model)
    if stock:
        if (PRIVATE/ACTIVE).exists():
            raise ValueError('Roll back before launching the uninstrumented build')
        installation=base
    else:
        installation=audit(PRIVATE,ACTIVE,pkg,model)
    profile=Path(tempfile.mkdtemp(prefix='run-',dir=PRIVATE))
    private=directory(profile/'Neverball')
    w,h=(320,180) if route==3 else (height*16//9,height)
    config=f'width {w}\nheight {h}\nfullscreen 0\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n'
    deposit(private/'neverballrc',config.encode())
    local=isolated(profile)
    if stock:
        exe=PRIVATE/BASE/'stock.exe'
    else:
        exe=PRIVATE/ACTIVE/'neverball.exe'
        local.update(G2_MODEL='../active/weights.g2', G2_ROUTE=str(route), G2_KEY='F3',
                     G2_WIDTH=str(w), G2_HEIGHT=str(h), G2_SECONDS='8' if route==3 else '130',
                     G2_FULL=str(int(route in (1,2))), G2_TIMING=str(int(route in (1,2))),
                     G2_MIN='72' if route==3 else '1120', G2_CAPTURE=str(int(route==3)),
                     G2_TARGET=str(int(route==3)), G2_DEADLINE='180' if route==3 else '1800')
    note=dict(session=profile.name,installation=installation['installation'],platform='windows-x64',
              model=None if stock else model,package=pkg,width=w,height=h,route=route,level=level,
              shader=None if stock else meta['shader'],runtime=meta['runtime'])
    deposit(profile/'run.json',canonical(note))
    print('Session',profile.name,flush=True)
    with (profile/'run.log').open('xb') as f:
        process=subprocess.Popen([exe,'-d','../stock/data','-l',f'map-easy/{level}.sol'],
                                 env=local,cwd=profile,stdout=f,stderr=subprocess.STDOUT)
        try:
            status=process.wait(timeout=1890 if route else None)
        except BaseException:
            if process.poll() is None:
                process.terminate()
                process.wait()
            raise
    if status:
        raise RuntimeError('Game exit '+str(status)+' in '+profile.name)
    audit(PRIVATE,BASE if stock else ACTIVE,pkg,model)
    text=(profile/'run.log').read_text('utf8',errors='replace')
    if stock:
        if 'LNR loaded' in text:
            raise ValueError('Unexpected instrumented client')
        note['stock_exit']=status
    elif not route:
        note['loaded']=('LNR loaded '+model+' ') in text
        note['evaluated']=('LNR evaluated '+model+' ') in text
        if not note['loaded'] or 'G2 error:' in text:
            raise ValueError('LNR remained off. See '+profile.name+'/run.log')
    else:
        results,rows=checks.analyze(profile,spec,route)
        if route==3:
            evidence=checks.verify_frames(profile,PRIVATE/ACTIVE,local,rows)
            deposit(profile/'front.json',canonical(evidence))
            results['front_sha']=filehash(profile/'front.json')
        note['results']=results
    deposit(profile/'result.json',canonical(note))
    return note


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['kontrol','kur','oyna','test','olc','dogrula','gerial','asil'])
    p.add_argument('--package',required=True)
    p.add_argument('--level',choices=['fence','easy'],default='easy')
    p.add_argument('--height',type=int,choices=[720,1080,1440],default=1440)
    p.add_argument('--offline',action='store_true')
    args=p.parse_args()
    if os.name!='nt' or platform.machine().upper() not in ('AMD64','X86_64') or struct.calcsize('P')!=8:
        raise SystemExit('Windows x64 required')
    meta=package(ROOT,args.package)
    sys.path.extend([str(ROOT),str(ROOT/'s32'),str(ROOT/'game')])
    import identity
    pin=candidate(ROOT,meta,identity)
    model=meta['candidate']['sha256']
    pkg=args.package
    print('LNR',meta['candidate']['name'],model,'package',pkg,flush=True)
    with lock(directory(PRIVATE)):
        if args.action=='kontrol':
            return dict(system=platform.platform(),python=sys.version,platform=meta['platform'],
                        free=shutil.disk_usage(PRIVATE).free,gl=None,hardware=None)
        if args.action=='kur':
            return dict(installed=prepare(pkg,meta,pin,args.offline))
        if args.action=='dogrula':
            audit(PRIVATE,BASE,pkg,model)
            return dict(verified=audit(PRIVATE,ACTIVE,pkg,model)['installation'])
        if args.action=='gerial':
            return rollback(PRIVATE,pkg,model)
        if args.action=='olc':
            return [launch(meta,pkg,args.level,args.height,r) for r in [1,2,2,1,1,2]]
        return launch(meta,pkg,args.level,args.height,3 if args.action=='test' else 0,args.action=='asil')


if __name__=='__main__':
    print(json.dumps(main(),indent=2))
