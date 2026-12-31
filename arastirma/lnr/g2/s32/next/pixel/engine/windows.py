"""Deterministic source-only ZIP. No game data, SDK, downloaded binaries or teacher."""
from pathlib import Path
import argparse,json,zipfile
from win import package_windows as legacy,bridge_win as port,model_id
from .runner import ROOT,local_sources,encode,digest
HERE=Path(__file__).resolve().parent

def recorder(source):
    source=port.once(source,'import windows_audit as audit','import pixel_audit as audit')
    source=port.once(source,'adapter=d.description,','adapter=d.description,vendor_id=int(d.pci[0]),device_id=int(d.pci[1]),')
    return port.once(source,'            code=proc.wait(timeout=deadline+90)',"""            if plan:
                win.deposit(folder/'watch.json',audit.canonical(dict(session=folder.name,pid=proc.pid,
                    start_ns=start,adapter_luid=plan['settings']['adapter_luid'],plan=audit.digest(plan))))
            code=proc.wait(timeout=deadline+90)""")

def files_for(model,name):
    old=ROOT/'s32/windows'
    nextdir=ROOT/'s32/next'
    data=model.read_bytes()
    spec=model_id.parse(data,name)
    generated=port.port(local_sources(model,name),(ROOT/'game/instrument.py').read_text())
    files={k:v.encode() for k,v in generated.items()}
    for k in ('port.h','offline.c','pins.json'):files[k]=(old/k).read_bytes()
    for k in ('pixel_audit.py','KULLANIM.md'):files[k]=(HERE/k).read_bytes()
    files['model_id.py']=(nextdir/'win/model_id.py').read_bytes()
    files['record.py']=recorder((nextdir/'win/record.py').read_text()).encode()
    files['game_deps.py']=(ROOT/'game_deps.py').read_bytes()
    files['selected.lnr']=data
    files['windows_audit.py']=(nextdir/'audit/windows_audit.py').read_bytes()
    verify=(nextdir/'audit/verify_frames.py').read_text()
    verify=port.once(verify,"player/'weights.lnr'","'../active/weights.lnr'")
    files['verify_frames.py']=port.once(verify,'{3,24,60,160,n}','{1,2,3,24,60,160,n}').encode()
    platform=port.cut((old/'platform_build.py').read_text(),'    cpu = tree/', 'def objects(', '\n\n')
    files['platform_build.py']=port.once(platform,"'-O1', '-s'","'-O1', '-s', '-ffp-contract=off'").encode()
    files['win.py']=legacy.adapt_launcher((old/'win.py').read_text()).encode()
    if model.read_bytes()!=data or spec['sha256'].encode() not in files['game/pin.h']:
        raise ValueError('Model changed during export')
    for key,value in files.items():
        if key.endswith('.py'):compile(value,key,'exec')
    checks={k:digest(v) for k,v in files.items()}
    meta=dict(fmt='lnr-windows-lng3-1',platform='windows-x86_64',candidate=spec,
              files=checks,pin=checks['game/pin.h'],shader=checks['game/filter.h'],
              runtime=checks['runtime/model.h'],api='SDL2/WGL 3.3 compatibility',precision='FP32')
    files['package.json']=encode(meta)
    package=digest(files['package.json'])
    files['LNR.ps1']=legacy.powershell((old/'LNR.ps1').read_text('ascii'),package)
    return files,meta

def make(model,label,out):
    files,meta=files_for(Path(model),label)
    out=Path(out)
    if out.suffix.lower()!='.zip' or out.is_symlink():raise ValueError('New ZIP needed')
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'x') as z:
        for k,v in sorted(files.items()):
            entry=zipfile.ZipInfo(k,date_time=(2026,1,1,0,0,0))
            entry.external_attr=0o100644<<16
            entry.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(entry,v)
    with zipfile.ZipFile(out) as z:
        if z.testzip() or z.namelist()!=sorted(files) or any(files[k]!=z.read(k)for k in files):
            raise ValueError('Archive verification')
    return dict(archive=digest(out.read_bytes()),bytes=out.stat().st_size,model=meta['candidate']['sha256'],
                candidate=meta['candidate'],package=digest(files['package.json']),entries=len(files),
                files=meta['files'],powershell=digest(files['LNR.ps1']),windows_runtime=None)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    parser.add_argument('label')
    parser.add_argument('out',type=Path)
    a=parser.parse_args()
    print(encode(make(a.model,a.label,a.out)).decode())
