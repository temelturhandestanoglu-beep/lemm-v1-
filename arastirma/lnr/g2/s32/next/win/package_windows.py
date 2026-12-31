"""Build a reproducible source-only Windows archive from a fresh LNG3 export."""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import zipfile

if __package__:
    from . import bridge_win,model_id
else:
    import bridge_win,model_id

HERE=Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj,separators=(',',':'),ensure_ascii=False,
                      sort_keys=True,allow_nan=False).encode()


def adapt_launcher(text):
    replace,cut=bridge_win.once,bridge_win.cut
    text=replace(text,"'lnr-windows-src-1'","'lnr-windows-lng3-1'")
    text=text.replace('weights.g2','weights.lnr').replace('selected.g2','selected.lnr')
    text=cut(text,'def candidate(', 'def fetch(', '')
    text=replace(text,"'gerial','asil'","'gerial','asil','uzun'")
    text=replace(text,'    import identity\n    pin=candidate(ROOT,meta,identity)',
                 '    import model_id,record\n    pin=model_id.checked(ROOT,meta)')
    text=replace(text,'    import checks\n','    import record\n')
    text=replace(text,"G2_MIN='72'","G2_MIN='181'")
    text=cut(text,'        results,rows=checks.analyze','    deposit(profile/\'result.json\'', '''
        if route!=3:
            raise ValueError('Use independent speed and stability plans')
        note['results']=record.diagnose(profile,PRIVATE/ACTIVE,local,text,spec)
        deposit(profile/'front.json',canonical(note['results']['front']))
''')
    text=cut(text,"        if args.action=='olc':","        return launch(meta,pkg,args.level,args.height,3",
             """        if args.action in ('olc','uzun'):
            kind='speed' if args.action=='olc' else 'long'
            return record.measure(sys.modules[__name__],meta,pkg,args.level,kind)
""")
    text=replace(text,"str(ROOT/'s32'),","")
    text=replace(text,"if not note['loaded'] or 'G2 error:'",
                 "if not note['loaded'] or not note['evaluated'] or 'G2 error:'")
    return text


def powershell(text,package):
    once=bridge_win.once
    text=once(text,"'GeriAl','Asil'","'GeriAl','Asil','Uzun'")
    text=once(text,'        [IO.Compression.ZipFile]::ExtractToDirectory($pack,$py)',
              '''        $stage=Join-Path $local ([IO.Path]::GetRandomFileName())
        [IO.Compression.ZipFile]::ExtractToDirectory($pack,$stage)
        [IO.Directory]::Move($stage,$py)''')
    return once(text,'@@PACKAGE@@',package).replace('\n','\r\n').encode('ascii')


def make(root,path,out,label=None):
    g2=Path(root).resolve()
    path=Path(path).resolve(strict=True)
    name=label or path.stem
    old=g2/'s32/windows'
    sys.path[:0]=[str(g2/'s32/next'),str(g2/'s32'),str(g2)]
    import native
    data=path.read_bytes()
    spec=model_id.parse(data,name)
    generated=bridge_win.port(native.sources(path,name),(g2/'game/instrument.py').read_text())
    files={k:v.encode() for k,v in generated.items()}
    for f in ('port.h','offline.c','pins.json'):
        files[f]=(old/f).read_bytes()
    for f in ('model_id.py','record.py','KULLANIM.md'):
        files[f]=(HERE/f).read_bytes()
    files['game_deps.py']=(g2/'game_deps.py').read_bytes()
    files['selected.lnr']=data
    files['windows_audit.py']=(HERE.parent/'audit/windows_audit.py').read_bytes()
    verify=(HERE.parent/'audit/verify_frames.py').read_text()
    # MSVCRT narrow argv must not receive a non-ASCII absolute model path.
    files['verify_frames.py']=bridge_win.once(verify,"player/'weights.lnr'","'../active/weights.lnr'").encode()
    platform=bridge_win.cut((old/'platform_build.py').read_text(),'    cpu = tree/', 'def objects(', '\n\n')
    platform=bridge_win.once(platform,"'-O1', '-s'","'-O1', '-s', '-ffp-contract=off'")
    files['platform_build.py']=platform.encode()
    files['win.py']=adapt_launcher((old/'win.py').read_text()).encode()
    if path.read_bytes()!=data or spec['sha256'].encode() not in files['game/pin.h']:
        raise ValueError('Model changed during export')
    for key,value in files.items():
        if key.endswith('.py'):
            compile(value,key,'exec')
    checks={k:sha(v) for k,v in files.items()}
    meta=dict(fmt='lnr-windows-lng3-1',platform='windows-x86_64',candidate=spec,
              files=checks,pin=checks['game/pin.h'],shader=checks['game/filter.h'],
              runtime=checks['runtime/model.h'],api='SDL2/WGL 3.3 compatibility',precision='FP32')
    files['package.json']=canonical(meta)
    package=sha(files['package.json'])
    files['LNR.ps1']=powershell((old/'LNR.ps1').read_text('ascii'),package)
    out=Path(out)
    if out.is_symlink() or out.suffix.lower()!='.zip':
        raise ValueError('New .zip path required')
    out.parent.mkdir(exist_ok=True,parents=True)
    with zipfile.ZipFile(out,'x') as archive:
        for key,value in sorted(files.items()):
            entry=zipfile.ZipInfo(key,date_time=(2026,1,1,0,0,0))
            entry.external_attr=0o100644<<16
            entry.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(entry,value)
    with zipfile.ZipFile(out) as archive:
        if archive.testzip() or {k:archive.read(k) for k in archive.namelist()}!=files:
            raise ValueError('Archive verification failed')
    return dict(archive=sha(out.read_bytes()),bytes=out.stat().st_size,files=len(files),
                model=spec['sha256'],version=spec['version'],name=name,package=package)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--root',type=Path,default=Path.cwd())
    p.add_argument('--label')
    a=p.parse_args()
    print(json.dumps(make(a.root,a.model,a.out,a.label),indent=2))
