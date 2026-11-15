#!/usr/bin/env python3
"""Produce the narrowly scoped 1.5.5 correction; never synthesize a release binary."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('v155_build', ROOT/'packaging/v155/build.py')
v155 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v155)
require, sha, read, write = v155.require, v155.sha, v155.read, v155.write
BASE_SHA256 = '52b66dfe7cfda842ae2383a69940443547d282f40fbc0cd701401ede55cc8315'
BASE_REVISION = '47c5fa5c2c49b669b8dafd3d29d364e1dbabcd32'
VERSION = '1.5.5-duzeltme1'
BINARY_ROWS = [
    dict(id='core', path='@host', source='opennr/OptiScaler.dll', base='opennr/OptiScaler.dll', expected_sha256='7bc8ab5367b3eacb37f601bf8eea2348c7492f6be8e05a3ca68fbbffc371ae45'),
    dict(id='runtime', path='MochizukiNrRuntime.dll', source='opennr/MochizukiNrRuntime.dll', base='opennr/MochizukiNrRuntime.dll', expected_sha256='27940050990fdfa25743723986bb30f54fc53505df4f833f6a3ecf9457162798'),
    dict(id='host', path='OptiScalerDx9Host.exe', source='opennr/x86/OptiScalerDx9Host.exe', base='opennr/x86/OptiScalerDx9Host.exe', expected_sha256='a5a9731b2355e6bff629096973ff1167c86734438e000d2ee9b650a2cc1901b7'),
    dict(id='sr', path='OptiScaler/streamline/nvngx_dlss.dll', source='bundled/OptiScaler/streamline/nvngx_dlss.dll', expected_sha256='')]


def verify_base(path):
    require(sha(path) == BASE_SHA256, 'baseline ZIP identity mismatch')


def checked_binary(path, report, revision):
    require(report.get('passed') is True, 'binary build evidence must explicitly pass')
    require(report.get('fixture') is not True, 'fixture binary cannot be packaged for release')
    require(report.get('source_unchanged', True) is True, 'build source changed')
    v155.check_build(path, report, revision)
    if 'bytes' in report:
        require(report['bytes'] == path.stat().st_size, 'binary build size mismatch')
    require(report.get('source_commit', revision) == revision, 'binary source_commit mismatch')
    return v155.file_identity(path)


def checked_notices(vendor_root, lock):
    sources = ('streamline-sdk/license.txt', 'streamline-sdk/3rd-party-licenses.md',
               'streamline-sdk/bin/x64/nvngx_dlss.license.txt')
    result = []
    for source in sources:
        matches = [r for r in lock.get('licenses', []) if r['source'] == source and r['artifact'] == 'streamline']
        require(len(matches) == 1, 'required SR redistribution notice missing: ' + source)
        record = matches[0]
        result.append((v155.verify_payload_file(vendor_root, record), record))
    return result


def require_source(revision):
    require(re.fullmatch('[0-9a-f]{40}', revision), 'full source revision required')
    head = subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'], text=True).strip()
    require(head == revision, 'checkout source revision changed')
    require(subprocess.run(['git','-C',str(ROOT),'diff','--quiet','HEAD','--']).returncode == 0, 'tracked source changed')


def copy_engine(base_zip, target):
    """Only trusted installer scripts/catalogs from the hash-pinned baseline ZIP."""
    with zipfile.ZipFile(base_zip) as archive:
        prefix = 'Lemmylevni-1.5.5/'
        for info in archive.infolist():
            if info.is_dir() or not info.filename.startswith(prefix+'installer/'):
                continue
            relative = info.filename[len(prefix):]
            v155.safe_relative(relative)
            require((info.external_attr >> 16) & 0o170000 != 0o120000, 'linked baseline script')
            out = target/relative; out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(archive.read(info))
        for row in BINARY_ROWS[:3]:
            require(v155.sha_bytes(archive.read(prefix+row['base'])) == row['expected_sha256'], 'baseline binary identity mismatch')


def write_launchers(target):
    for name, action in [('Rollback-Patch.ps1','rollback'),('Recover-Patch.ps1','recover')]:
        (target/name).write_text("param([string]$Target='', [switch]$WaitOnExit)\n& (Join-Path $PSScriptRoot 'Apply-Patch.ps1') -Target $Target -Action "+action+" -WaitOnExit:$WaitOnExit\nexit $LASTEXITCODE\n", encoding='utf-8-sig')
    for name, script in [('YAMAYI-UYGULA.bat','Apply-Patch.ps1'),('YAMAYI-GERI-AL.bat','Rollback-Patch.ps1'),('YARIM-ISLEMI-KURTAR.bat','Recover-Patch.ps1')]:
        (target/name).write_bytes(('@echo off\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0'+script+'" -WaitOnExit\r\nexit /b %errorlevel%\r\n').encode('ascii'))


def package_metadata(target):
    """Describe only patch contents; do not retain a fictitious full-package manifest."""
    manifest = read(target / 'patch.json')
    catalog = read(target / 'installer/components.json')
    by_source = {row['source']: row for row in manifest['files']}
    components = []
    for component in catalog['components']:
        if component['id'] not in ('core', 'mochi', 'bridges', 'streamline'):
            continue
        component['files'] = [file for file in component['files'] if file['source'] in by_source]
        if component['id'] == 'streamline' and not component['files']:
            row = next(row for row in manifest['files'] if row['id'] == 'sr')
            component['files'] = [dict(scope='runtime', path=row['path'], source=row['source'], selector='')]
        for file in component['files']:
            row = by_source[file['source']]
            file.update({key: row[key] for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')})
        if component['id'] == 'core':
            component['version'] = VERSION
        if component['id'] == 'bridges' and manifest.get('helper_host_build'):
            row = next(row for row in manifest['files'] if row['id'] == 'host')
            component['helper_host'] = dict(path=row['path'], source=row['source'], sha256=row['sha256'],
                bytes=row['bytes'], architecture=row['architecture'], source_revision=manifest['source_revision'],
                inherited_pinned_binary=False, rebuilt=True, build=manifest['helper_host_build'])
        components.append(component)
    catalog.update(components=components, source_revision=manifest['source_revision'], package_kind='incremental_patch', full_install_supported=False)
    write(target / 'installer/components.json', catalog)
    runtime = [dict(destination=row['path'], **{key: row[key] for key in ('source','sha256','bytes','architecture','exports_sha256')}) for row in manifest['files']]
    write(target / 'installer/release-manifest.json', dict(schema=1, product='Lemmylevni', version=VERSION,
          source_revision=manifest['source_revision'], package_kind='incremental_patch', full_install_supported=False,
          runtime=runtime, measurement_tools=manifest.get('measurement_tools', [])))
    (target / 'installer/runtime-files.txt').write_text('# Incremental patch inventory; Apply-Patch.ps1 is the only install entry point.\n' +
          ''.join(row['destination']+'\t'+row['sha256']+'\t'+row['source']+'\n' for row in runtime), encoding='utf-8')
    # A baseline full-install entry point must never be mistaken for a patch installer.
    (target / 'installer/h024/install.ps1').unlink(missing_ok=True)
    rows = [(p.relative_to(target).as_posix(), sha(p)) for p in sorted(target.rglob('*'))
            if p.is_file() and p.name not in ('Apply-Patch.ps1','PATCH-INTEGRITY.json','critical-files.txt')]
    (target / 'installer/critical-files.txt').write_text(''.join(digest+'\t'+path+'\n' for path,digest in rows), encoding='utf-8')


def seal(target):
    """The launcher pins every payload, script, manifest and evidence file."""
    package_metadata(target)
    rows = [dict(path=p.relative_to(target).as_posix(), sha256=sha(p), bytes=p.stat().st_size)
            for p in sorted(target.rglob('*')) if p.is_file() and p.name not in ('Apply-Patch.ps1','PATCH-INTEGRITY.json')]
    write(target/'PATCH-INTEGRITY.json', dict(schema=1, files=rows))
    script = (HERE/'Apply-Patch.ps1.in').read_text(encoding='utf-8').replace('@INTEGRITY_SHA256@', sha(target/'PATCH-INTEGRITY.json'))
    (target/'Apply-Patch.ps1').write_text(script, encoding='utf-8-sig')


def build(args):
    v155.assert_new_output(args.out)
    verify_base(args.base_zip)
    require_source(args.revision)
    tests=read(args.test_report)
    require(tests.get('source_revision')==args.revision and tests.get('passed') is True and tests.get('fixture_payload') is not True, 'successful same-source nonfixture tests required')
    lock=read(ROOT/'packaging/v155/vendor-lock.json')
    sr=next((r for r in lock['files'] if r['destination']==BINARY_ROWS[3]['path']), None)
    require(sr is not None and sr['artifact']=='streamline', 'official SR carrier missing from vendor lock')
    notices=checked_notices(args.vendor_root,lock)
    carrier=v155.verify_payload_file(args.vendor_root, sr)
    require(carrier.stat().st_size==58956912, 'unexpected official SR carrier size')
    identity=v155.file_identity(carrier)
    require(identity['architecture']=='x64', 'SR carrier must be x64')
    inputs = [(args.core_dir/'OptiScaler.dll',args.core_dir/'build-result.json'),
              (args.runtime_dir/'MochizukiNrRuntime.dll',args.runtime_dir/'build-result.json'),
              (args.host_dir/'OptiScalerDx9Host.exe',args.host_dir/'build-result.json')]
    reports=[];identities=[]
    for (binary, report_file), row in zip(inputs, BINARY_ROWS):
        report=read(report_file); identities.append(checked_binary(binary,report,args.revision)); reports.append(report)
        require(sha(binary)!=row['expected_sha256'], 'unchanged baseline binary cannot claim a fresh correction')
    identities.append(identity)
    replay=args.replay_dir/'NR-TEKRAR.exe';replay_report=read(args.replay_dir/'build-result.json')
    replay_identity=checked_binary(replay,replay_report,args.revision)
    compare=ROOT/'tools/nr-compare-136.py'
    require(compare.is_file(), 'current capture comparison tool missing')
    compare_blob=subprocess.check_output(['git','-C',str(ROOT),'show',args.revision+':tools/nr-compare-136.py'])
    require(v155.sha_bytes(compare_blob)==sha(compare), 'comparison script differs from source revision')
    # CI should fetch the actual old revision. A source-equivalent local base may
    # be explicitly supplied when the published commit is unavailable locally.
    source_base=args.source_base or BASE_REVISION
    require(re.fullmatch('[0-9a-f]{40}',source_base), 'full source base revision required')
    diff=subprocess.check_output(['git','-C',str(ROOT),'diff','--binary',source_base,args.revision,'--'])
    require(bool(diff), 'empty source correction')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='patch155-build-',dir=args.out.parent) as temporary:
        package=Path(temporary)/args.out.name;package.mkdir()
        copy_engine(args.base_zip,package)
        for name in ('patch.ps1','README.md'):
            shutil.copy2(HERE/name,package/name)
        write_launchers(package)
        rows=[]
        for row, identity, binary in zip(BINARY_ROWS,identities,[p for p,_ in inputs]+[carrier]):
            record={k:v for k,v in row.items() if k!='base'};record.update(identity);rows.append(record)
            dest=package/row['source'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(binary,dest)
        notice_records=[]
        for notice, record in notices:
            source='Lisanslar/Streamline/'+notice.name;dest=package/source;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(notice,dest)
            notice_records.append(dict(source=source,sha256=record['sha256'],bytes=notice.stat().st_size,artifact='streamline'))
        measurement=[]
        for binary, identity, name in [(replay,replay_identity,'NR-TEKRAR.exe'),(compare,v155.file_identity(compare),'nr-compare-136.py')]:
            source='Olcum-Araclari/'+name;dest=package/source;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(binary,dest)
            measurement.append(dict(source=source,source_revision=args.revision,**identity))
        manifest=dict(schema=1,product='Lemmylevni',version=VERSION,source_revision=args.revision,
                      baseline_source_revision=BASE_REVISION,baseline_zip_sha256=BASE_SHA256,
                      source_diff_base=source_base,fixture=False,files=rows,helper_host_build=reports[2],measurement_tools=measurement,notices=notice_records)
        write(package/'patch.json',manifest)
        write(package/'evidence/test-results.json',tests)
        write(package/'evidence/replay-build.json',replay_report)
        write(package/'evidence/measurement-tools-source.json',dict(source_revision=args.revision,files=measurement,
              script_repository_path='tools/nr-compare-136.py',script_git_blob_sha256=v155.sha_bytes(compare_blob)))
        for report,row in zip(reports,BINARY_ROWS):write(package/('evidence/'+row['id']+'-build.json'),report)
        write(package/'evidence/vendor-sr.json',dict(file=sr,artifact=next(a for a in lock['artifacts'] if a['id']=='streamline')))
        (package/'source.patch').write_bytes(diff)
        (package/'SOURCE_REVISION.txt').write_text(args.revision+'\n',encoding='ascii')
        seal(package)
        require_source(args.revision)
        package.rename(args.out)
    return args.out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('base-zip','core-dir','runtime-dir','host-dir','replay-dir','vendor-root','test-report','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--revision',required=True)
    parser.add_argument('--source-base',help='Explicit full source-equivalent base commit for local offline builds')
    args=parser.parse_args()
    print(build(args))

if __name__=='__main__':main()
