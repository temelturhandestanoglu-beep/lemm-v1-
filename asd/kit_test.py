"""Windows CI exercises both normal and test launcher paths on a disposable copy."""
from pathlib import Path
import os
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import shutil
import subprocess

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def test(root, args, rc, user=b''):
    proc = subprocess.run([str(root/'TEST-BASLAT.exe'),*args], cwd=root,
                          input=user, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=340)
    print('LAUNCH', args, 'rc', proc.returncode, proc.stdout.decode('utf8','replace'))
    require(proc.returncode==rc, 'launcher status')
    if user == b'n\r\n':
        return ''
    reports = sorted(root.glob('ASD-SONUC*.txt'),key=lambda p:p.stat().st_mtime_ns)
    log=reports[-1].read_text(encoding='utf-8-sig')
    print(log)
    require('KIT CLEAN temporary_directory_removed=1' in log,'cleanup failure')
    for path in (os.environ.get('RUNNER_TEMP'), os.environ.get('USERPROFILE')):
        require(not path or path.lower() not in log.lower(), 'private path in report')
    return log

def main():
    print('KIT_TEST START')
    root=Path("Türkçe deneme ve boşluk").resolve()
    shutil.copytree('out',root)
    test(root, [],0,b'n\r\n')
    require(not list(root.glob('ASD-SONUC*')), 'cancel should not write a report')
    db=root/'Veri'/'8.sodb'
    original=db.read_bytes()
    db.write_bytes(original+b'corrupt-control')
    damaged=test(root, [],1,b'E\r\n\r\n')
    require('KIT ERROR' in damaged and 'KIT PACKAGE' not in damaged, 'tamper handling')
    db.write_bytes(original)
    # Normal entry point must not silently substitute WARP for missing AMD hardware.
    absent=test(root, [],2,b'e\r\n\r\n')
    require('KIT SKIP no local' in absent and 'KIT INTEGRITY files=23 ok' in absent, 'native card gate')
    smoke=test(root, ['--ci-warp'],0)
    require('KIT CI PASS' in smoke and smoke.count('KIT RESULT mode=control warp=1 created=128')==3,
            'WARP fixture')
    require('KIT COMPILE pso=128' in smoke and 'KIT COMPILE pso=8 ' in smoke and
            smoke.count('KIT PSDB size=')==2 and smoke.count('KIT TIME ')==3, 'compile or timing')
    require(smoke.count('KIT SUBSET in8=0 ')==3 and smoke.count('KIT SUBSET in8=1 ')==3, 'subsets')
    require(len(list(root.glob('ASD-SONUC*.txt')))==3,'report collision')
    require((root/'ASD-SONUC.txt').read_text(encoding='utf-8-sig')==damaged, 'first report overwritten')
    for f in Path('out').rglob('*'):
        if f.is_file():
            require(f.read_bytes()==(root/f.relative_to('out')).read_bytes(), 'fixture modified')
    print('KIT_TEST PASS no AMD runtime measurement')

if __name__=='__main__':
    main()
