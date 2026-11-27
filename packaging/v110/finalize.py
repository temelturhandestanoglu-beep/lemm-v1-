#!/usr/bin/env python3
"""Freeze the exact tested full package; no post-test package rewriting."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('package','installer','mochi-lifecycle','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    for name,value in vars(args).items():setattr(args,name,value.resolve())
    b=load('final110_build',HERE/'build.py')
    matrix=load('final110_matrix',HERE/'test_install_matrix.py')
    active=load('final110_active',HERE/'test_mochi_lifecycle.py')
    identity=b.verify_package(args.package)
    frozen=b.read(args.package/'evidence/1.1/source-manifest.json')
    b.require(b.identity.source_snapshot(ROOT)==frozen,'Finalizer source differs from packaged clean builds')
    receipt=b.read(args.installer/'receipt.json');report=b.read(args.installer/'results.json')
    b.require(receipt['passed'] is True and receipt['package_identity']==identity and
              receipt['results_sha256']==b.sha(args.installer/'results.json') and
              report['passed'] is True and report['input_immutable'] is True,'Installer evidence is incomplete or belongs to another package')
    expected=set(matrix.CASES+['fresh-32-dxgi','upgrade-32-dxgi','tampered-proxy','missing-proxy',
        'fresh-32-opengl','upgrade-32-opengl']+
        [prefix+role for role in ('d3d9-proxy','opengl-proxy','anr-provider','anr-adapter','anr-hdr-program') for prefix in ('tampered-','missing-')]+
        ['mixed-'+role for role in ('core','host','runtime','proxy','d3d9-proxy','opengl-proxy')])
    b.require({row['name'] for row in report['cases']}==expected and len(report['cases'])==len(expected) and
              all(row['passed'] is True for row in report['cases']),'A required transaction or rejection case was omitted')
    for row in receipt['logs']:
        b.require(b.sha(args.installer/b.c.safe_path(row['path']))==row['sha256'],'Installer log changed')
    lifecycle=b.read(args.mochi_lifecycle/'results.json')
    b.require(lifecycle['passed'] is True and lifecycle['package_identity']==identity and
              {row['name'] for row in lifecycle['scenarios']}==set(active.SCENARIOS) and
              len(lifecycle['scenarios'])==len(active.SCENARIOS) and all(row['passed'] is True for row in lifecycle['scenarios']),
              'Active Mochi lifecycle evidence is incomplete or belongs to another package')
    for row in lifecycle['commands']:
        b.require(row['exit_code']==0 and b.sha(args.mochi_lifecycle/b.c.safe_path(row['log']))==row['log_sha256'],
                  'Active Mochi command/log failed or changed')
    b.require(not args.out.exists() and not args.out.is_relative_to(args.package),'Choose a fresh external delivery directory')
    args.out.mkdir(parents=True)
    package_zip=args.out/'Lemmylevni-1.1-Base.zip'
    package_files=b.tree_hashes(args.package)
    with zipfile.ZipFile(package_zip,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as archive:
        for relative in sorted(package_files):archive.write(args.package/relative,'Lemmylevni-1.1-Base/'+relative)
    with zipfile.ZipFile(package_zip) as archive:
        b.require(archive.testzip() is None,'Final ZIP failed its CRC check')
        b.require(len(archive.infolist())==len(package_files),'Final ZIP file count differs')
        for entry in archive.infolist():
            relative=entry.filename.removeprefix('Lemmylevni-1.1-Base/')
            with archive.open(entry) as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
            b.require(relative in package_files and digest==package_files[relative],'Final ZIP contains different bytes')
    b.require(b.verify_package(args.package)==identity and b.identity.source_snapshot(ROOT)==frozen,
              'Package/source changed during finalization')
    evidence_zip=args.out/'Lemmylevni-1.1-Test-Kanitlari.zip'
    with zipfile.ZipFile(evidence_zip,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for label,directory in (('installer',args.installer),('active-mochi',args.mochi_lifecycle)):
            for path in sorted(directory.rglob('*')):
                b.require(not path.is_symlink(),'Linked evidence file')
                if path.is_file():archive.write(path,label+'/'+path.relative_to(directory).as_posix())
    summary=dict(schema=1,product='Lemmylevni',version='1.1',release_build='base',package_identity=identity,
        source_revision=frozen['revision'],upstream_commit=b.c.UPSTREAM_COMMIT,
        full_package=True,zip_crc_and_all_file_hashes_verified=True,
        installer_cases=len(report['cases']),installer_commands=len(report['commands']),
        active_mochi_scenarios=len(lifecycle['scenarios']),active_mochi_commands=len(lifecycle['commands']),
        powershell_transactions_executed=True,windows_executed=False,physical_gpu_executed=False,
        game_executed=False,stable_release_accepted=False,
        files=[dict(name=p.name,bytes=p.stat().st_size,sha256=b.sha(p)) for p in (package_zip,evidence_zip)],
        limits=['Physical Windows GPU/game acceptance was not executed.',
                'F5 remains included; its visual/game-specific acceptance is not claimed.',
                'Existing verified model weights were used by active installer lifecycle tests; model generation is separate evidence.'])
    (args.out/'Lemmylevni-1.1-Dogrulama.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    (args.out/'SHA256SUMS.txt').write_text(''.join(row['sha256']+'  '+row['name']+'\n' for row in summary['files']))
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return 0

if __name__=='__main__':raise SystemExit(main())
