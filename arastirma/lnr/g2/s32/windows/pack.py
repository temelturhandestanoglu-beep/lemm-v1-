"""Produce a new source-only Windows test archive. Never include a game or SDK."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
PACKAGE_TOOLS = ('win.py','platform_build.py','checks.py','pins.json','offline.c','port.h','KULLANIM.md')
GAME = ('game/instrument.py','game/bridge.cpp','game/target.h','game/filter.h','game/blocks.h',
        'runtime/model.h','runtime/cpu.cpp','game_deps.py','s32/identity.py')


def make(g2, name, dest):
    root = Path(g2).resolve()
    sys.path.insert(0, str(root/'s32'))
    import identity
    record, model = identity.candidate(name)
    if record['format']!='LNG2-2' or record['precision']!='FP32' or record['default_on']:
        raise ValueError('Unsupported candidate')
    if name=='s32' and record['sha256']!=identity.ORIGINAL:
        raise ValueError('Invalid original')
    sources = {key:(HERE/key).read_bytes() for key in PACKAGE_TOOLS}
    sources.update({key:(root/key).read_bytes() for key in GAME})
    sources['selected.g2'] = model.read_bytes()
    if identity.digest(sources['selected.g2'])!=record['sha256']:
        raise ValueError('Candidate changed')
    pin = identity.pin_header(model,name).encode()
    files = {str(k):identity.digest(v) for k,v in sorted(sources.items())}
    meta = dict(fmt='lnr-windows-src-1',platform='windows-x86_64',candidate=record,
                pin=identity.digest(pin),files=files,shader=files['game/filter.h'],
                runtime=files['runtime/model.h'],api='SDL2/WGL compatibility 3.3',precision='FP32')
    raw = identity.encode(meta)
    package_id = identity.digest(raw)
    sources['package.json'] = raw
    bootstrap = (HERE/'LNR.ps1').read_text('ascii').replace('@@PACKAGE@@',package_id)
    sources['LNR.ps1'] = bootstrap.replace('\n','\r\n').encode('ascii')
    target = Path(dest).absolute()
    if target.is_symlink() or target.suffix.lower()!='.zip':
        raise ValueError('New .zip path required')
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,'x') as archive:
        for label,data in sorted(sources.items()):
            entry = zipfile.ZipInfo(label, date_time=(2026,1,1,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(entry,data)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() or set(archive.namelist())!=set(sources):
            raise ValueError('Invalid archive')
    return dict(zip=identity.sha(target), package=package_id, model=record['sha256'],
                name=name, entries=len(sources), bytes=target.stat().st_size)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--root',type=Path,default=Path.cwd())
    cli.add_argument('--model',required=True)
    cli.add_argument('--out',required=True,type=Path)
    args=cli.parse_args()
    print(json.dumps(make(args.root,args.model,args.out), indent=2))
