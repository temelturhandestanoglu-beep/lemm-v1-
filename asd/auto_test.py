"""Kit 3 Windows checks. Only synthetic data on disposable GitHub hardware."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
from auto_build import digest, require

ROOT=Path('Kontrol 3 Türkçe').resolve()
MARK=ROOT/'ASD-KURTARMA-3.txt'
sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def reports():
    return set(ROOT.glob('ASD-SONUC-3*.txt'))


def launch(args,rc,user=b''):
    before=reports()
    p=subprocess.run([str(ROOT/'TEST-BASLAT.exe'), *args],cwd=ROOT,input=user,stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT,timeout=320)
    print('K3 LAUNCH',args,'exit=',p.returncode,p.stdout.decode('utf8','replace'),flush=True)
    delta=reports()-before
    if not delta:
        require(p.returncode==rc==0 and user==b'n\r\n','cancel')
        return ''
    require(len(delta)==1,'report collision')
    raw=delta.pop().read_text(encoding='utf-8-sig')
    print('\n'.join(s for s in raw.splitlines() if s.startswith(('K3 ','KIT COMPILE','KIT PACKAGE','KIT QUALITY'))))
    require(p.returncode==rc and f'K3 END exit={rc}' in raw,'exit code')
    for secret in ('USERPROFILE','RUNNER_TEMP','TEMP'):
        s=os.environ.get(secret,'')
        require(not s or s.lower() not in raw.lower(),'path in report')
    return raw


def cleanup():
    if MARK.exists():
        raw=launch(['--temizle'],0)
        require('K3 RECOVERED' in raw and 'K3 FINAL apps=0' in raw and not MARK.exists(),'failed recovery')
        return raw


def main():
    print('K3 START')
    symbols=Path('auto-object.txt').read_bytes().replace(b'\x00',b'').decode('ascii',errors='ignore')
    caller=[l.strip() for l in symbols.splitlines() if 'UNDEF' in l and 'External' in l and 'D3D12' in l]
    print('K3 CALLER',caller[:12])
    require(any('D3D12CreateDevice' in l for l in caller) and
            not any('D3D12GetInterface' in l for l in caller),'reader interface')
    shutil.copytree('out3',ROOT)
    launch([],0,b'n\r\n')
    require(not reports() and not MARK.exists(),'cancelled test created files')
    fixture=ROOT/'Veri/manager.exe'
    original=fixture.read_bytes()
    fixture.write_bytes(original+b'test')
    bad=launch([],1,b'e\r\n\r\n')
    require('K3 ERROR' in bad and 'KIT PACKAGE' not in bad and 'K3 CLEAN temporary_directory_removed=1' in bad,
            'integrity gate')
    fixture.write_bytes(original)
    absent=launch([],2,b'e\r\n\r\n')
    require('KIT SKIP no local' in absent and 'K3 EMPTY' not in absent and
            'K3 CLEAN temporary_directory_removed=1' in absent,'hardware gate')
    require(not MARK.exists(),'unexpected claim')
    pending=launch(['--ci-journal'],0)
    require('K3 CI journal_only=1' in pending and pending.count('K3 CLEAN verified=1')==2 and
            MARK.exists(),'missing recovery trial')
    name=MARK.read_text(encoding='ascii')
    require(re.fullmatch('ASDT[0-9a-f]{32}',name),'journal')
    folder=Path(os.environ['TEMP'])/name
    require(folder.is_dir(),'expected journal root')
    require(digest(folder/'manager.exe') == digest(ROOT/'Veri/manager.exe'),'manager mismatch')
    # Previously we only exercised journal recovery against an empty owner.
    # Reproduce interruption in a child after the OS accepted the application.
    p=subprocess.run([str(folder/'manager.exe'),'interrupt'],cwd=folder,timeout=40,capture_output=True)
    require(p.returncode==37 and b'K3 INTERRUPT after-application' in p.stdout,'injection failed')
    print('K3 INJECTOR',p.stdout.decode('ascii','replace').strip())
    try:
        require('K3 REMOVED count=1' in cleanup(),'partial registration not recovered')
    finally:
        if MARK.exists() and folder.exists():
            # Second attempt in the exact spelling used to create the synthetic
            # registration. Still go through all native ownership checks.
            for op in ['remove','empty']:
                subprocess.run([str(folder/'manager.exe'),op],cwd=folder,timeout=40,check=True)
    require(not folder.exists(),'leftover directory')
    print('K3 RECOVERY cross_process=1 partial_registration_removed=1 folder_removed=1')
    # Invalid journals stop before any native call. Only this fabricated test marker is removed here.
    with MARK.open('x',encoding='ascii') as f:
        f.write('invalid')
    invalid=launch(['--temizle'],1)
    require('KIT EXEC' not in invalid and MARK.read_text()=='invalid','invalid recovery guard')
    MARK.unlink()
    smoke=launch(['--ci-warp'],0)
    for line in ['K3 CI interrupt_cleanup=ok','K3 CI no_target_cleanup=ok','K3 CI rejected_wrong_path_bank_component=3',
                 'K3 CI late_writer=blocked','K3 ERROR step=sealed','K3 SUMMARY runs=14 flagged=0',
                 'uncertain_controls=8','state=WARP_ONLY','K3 FINAL apps=0','K3 CLEAN temporary_directory_removed=1']:
        require(line in smoke,line)
    for sub,n in [('K3 ADDED',4),('K3 VERIFIED',5),('K3 CLEAN verified=1',7),('K3 REMOVED count=1',6),
                  ('K3 OBS role=match ',3),('K3 OBS role=path ',3),('K3 OBS role=other ',3),
                  ('K3 OBS role=named ',1),('K3 OBS role=before ',2),('K3 OBS role=after ',2),
                  ('KIT TIME ',14),('KIT PSDB size=',3)]:
        require(smoke.count(sub)==n,(sub,smoke.count(sub)))
    samples=[l.split()[2:] for l in smoke.splitlines() if l.startswith('KIT INDEX_US ')]
    require(len(samples)==14 and all(len(x)==128 and min(map(float,x))>=0 for x in samples),'PSO timings')
    require(len(reports())==6 and (ROOT/'ASD-SONUC-3.txt').read_text(encoding='utf-8-sig')==bad,'collision')
    for f in Path('out3').rglob('*'):
        if f.is_file():
            require(digest(f)==digest(ROOT/f.relative_to('out3')),'modified packaged input')
    require(not MARK.exists(),'pending cleanup')
    print('K3 PASS warp_only=1 runs=14 pso=1792 journal_recovery=1 negatives=verified remaining=0')


if __name__=='__main__':
    require(os.name=='nt' and os.environ.get('GITHUB_ACTIONS')=='true' and
            os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and
            os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            Path.cwd()==Path(os.environ['RUNNER_TEMP'])/'asd','hosted research job only')
    if sys.argv[1:]==['cleanup']:
        cleanup()
    elif len(sys.argv)==1:
        try:
            main()
        finally:
            cleanup()
    else:
        raise SystemExit('mode')
