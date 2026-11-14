"""Exercise the production installer for ANR B15 -> B16 and rollback on x86/x64 test targets."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('fixtures', root/'packaging/v11/tests/fixtures.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    for name in ('pwsh', 'b15', 'b16'):
        arg.add_argument('--'+name, type=Path, required=True)
    arg.add_argument('--bits', type=int, choices=(32,64), required=True)
    opts=arg.parse_args()
    bits=opts.bits
    with tempfile.TemporaryDirectory() as tmp:
        game=Path(tmp)/'game'
        game.mkdir()
        exe=game/'Game.exe'
        exe.write_bytes(fixtures.pe_bytes(['d3d9.dll'] if bits==32 else ['vulkan-1.dll','version.dll'],0x14c if bits==32 else 0x8664))
        target=game/'OptiScaler64' if bits==32 else game
        prefix=target/'OptiScaler/custom/Apex Neural Rendering FG/dlssg'
        ini=prefix/'nr_fg.ini'
        def run(tree, action, mode='auto'):
            env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off')
            cmd=[str(opts.pwsh),'-NoProfile','-NonInteractive','-File',str(tree/'installer/h024/install.ps1'),
                 '-Target',str(exe),'-Action',action,'-Mode',mode]
            proc=subprocess.run(cmd,capture_output=True,text=True,env=env)
            if proc.returncode:raise RuntimeError(proc.stdout+'\n'+proc.stderr)
        def verify(tree,version):
            registry=json.loads((target/'OptiScaler/components.json').read_text(encoding='utf-8-sig'))
            component=next(c for c in registry['components'] if c['id']=='anr')
            assert component['version']==version, (component['version'],version)
            assert len(component['files'])==21
            catalog=json.loads((tree/'installer/components.json').read_text(encoding='utf-8-sig'))
            core=next(c for c in catalog['components'] if c['id']=='core')
            installed_core=next(c for c in registry['components'] if c['id']=='core')
            host=target/('OptiScaler.dll' if bits==32 else 'version.dll')
            assert sha(host)==sha(tree/'opennr/OptiScaler.dll')
            assert core['version']==installed_core['version']
            assert catalog['source_revision']==registry['source_revision']
            reference=next(c for c in catalog['components'] if c['id']=='anr')
            installed={r['path']:r for r in component['files']}
            for row in reference['files']:
                file=target/row['path']
                record=installed[file.relative_to(game).as_posix()]
                assert file.exists(), row['path']
                if file!=ini:
                    assert sha(file)==record['sha256']==row['sha256']==sha(tree/row['source']), row['path']
        run(opts.b15,'install',mode='mfg')
        verify(opts.b15,'V.B15')
        ini.write_bytes(ini.read_bytes()+b'\r\n; B16 test: preserve user settings\r\n')
        settings=ini.read_bytes()
        run(opts.b16,'install')
        verify(opts.b16,'V.B16')
        assert ini.read_bytes()==settings
        run(opts.b16,'install')
        verify(opts.b16,'V.B16')
        assert ini.read_bytes()==settings
        run(opts.b16,'rollback')
        verify(opts.b15,'V.B15')
        assert ini.read_bytes()==settings
        print(f'x{bits} B15 -> B16 -> repeated -> B15: core, 21 addon files and custom user INI verified',flush=True)

if __name__=='__main__':
    main()
