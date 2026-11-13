#!/usr/bin/env python3
"""Run the final package's CPU/filesystem gates without executing a Windows DLL.

Requires Linux PowerShell, Python, g++, OpenSSL libcrypto and the complete source.
This deliberately makes no Windows/GPU/game/FPS/latency verification claim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('package','pwsh','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument('--full-components',action='store_true')
    args=parser.parse_args()
    for name in ('package','pwsh','output','source'):
        setattr(args,name,getattr(args,name).resolve())
    if args.output.exists():
        raise RuntimeError('Doğrulama çıktısı için henüz olmayan bir klasör seçin.')
    args.output.mkdir(parents=True)
    script_hashes={}
    for file in (args.source/'packaging/h024/overlay/installer').rglob('*'):
        if not file.is_file():continue
        relative=file.relative_to(args.source/'packaging/h024/overlay').as_posix()
        actual=digest(file)
        if digest(args.package/relative)!=actual:
            raise RuntimeError('Paket kurucusu tam kaynakla eşleşmiyor: '+relative)
        script_hashes[relative]=actual
    (args.output/'source-package-sha256.json').write_text(json.dumps(script_hashes,indent=2)+'\n')
    base=['--package',str(args.package),'--pwsh',str(args.pwsh),'--source',str(args.source)]
    tests=args.source/'packaging/v11/tests'
    commands=[
        ('turkish-coverage',['python3',str(args.source/'packaging/v11/localize.py'),'--pwsh',str(args.pwsh),'--check']),
        ('templates',['python3','-m','unittest','discover','-s',str(tests),'-p','test_*.py']),
        ('profile',[str(args.pwsh),'-NoProfile','-File',str(tests/'profile.Tests.ps1'),'-Source',str(args.source),'-Output',str(args.output/'profile')]),
        ('retired-config',[str(args.pwsh),'-NoProfile','-File',str(tests/'retired-config.Tests.ps1'),'-Source',str(args.source),'-Output',str(args.output/'retired-config')]),
        ('language',[str(args.pwsh),'-NoProfile','-File',str(tests/'language.Tests.ps1'),'-Source',str(args.source)]),
        ('pe-role',[str(args.pwsh),'-NoProfile','-File',str(tests/'pe-role.Tests.ps1'),'-Source',str(args.source),'-Package',str(args.package),'-Output',str(args.output/'pe-role')]),
        ('helper-identity',[str(args.pwsh),'-NoProfile','-File',str(tests/'helper-host.Tests.ps1'),'-Source',str(args.source),'-Package',str(args.package),'-Expected','pass']),
        ('filesystem',['python3',str(tests/'filesystem.py'),*base,'--output',str(args.output/'filesystem'),'--faults']),
        ('components',['python3',str(tests/'components.py'),*base,'--output',str(args.output/'components'),'--faults']),
        ('model-receipts',['python3',str(tests/'model-recovery.py'),*base,'--output',str(args.output/'model-receipts')]),
        ('language-bootstrap',['python3',str(tests/'language-bootstrap.py'),'--package',str(args.package),'--pwsh',str(args.pwsh),'--output',str(args.output/'language-bootstrap')]),
    ]
    if not args.full_components:
        next(command for label,command in commands if label=='components').extend(['--cases','update-rollback-x64','update-rollback-x86','mochi-update-keeps-picker-receipt-coherent',
            'legacy-upgrade-and-previous-version','interrupted-update-write-1','interrupted-update-receipt','interrupted-rollback-recovery'])
    results=[]
    metadata=json.loads((args.package/'BUILD-INFO.json').read_text(encoding='utf-8-sig'))
    if metadata.get('delivery_type')!='development' or metadata.get('windows_gpu_verified') is not False:
        raise RuntimeError('Paket geliştirme teslimi ve tamamlanmamış Windows/GPU doğrulaması kapsamını açıkça bildirmiyor.')
    for label,command in commands:
        run=subprocess.run(command,cwd=args.source,capture_output=True,text=True)
        log=args.output/(label+'.log');log.write_text(run.stdout+run.stderr,encoding='utf-8')
        results.append(dict(test=label,command=command,exit_code=run.returncode,passed=run.returncode==0,log_sha256=digest(log)))
        report=dict(passed=all(row['passed'] for row in results),completed_gates=len(results),planned_gates=len(commands),gates=results,
            package_manifest_sha256=digest(args.package/'installer/critical-files.txt'),host_sha256=metadata['host_sha256'],
            mochi_runtime_sha256=metadata['mochi_runtime_sha256'],test_stage=metadata['test_stage'],
            helper_host=metadata.get('helper_host'),delivery_type=metadata['delivery_type'],
            windows_executed=False,gpu_executed=False,fps_measured=False,latency_measured=False,
            native_model_converter_executed=False,private_model_materials=True,actual_runtime_hashes=True)
        (args.output/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        print(label+': '+('PASS' if run.returncode==0 else 'FAIL')+' — '+str(log),flush=True)
        if run.returncode:
            return 1
    return 0


if __name__=='__main__':raise SystemExit(main())
