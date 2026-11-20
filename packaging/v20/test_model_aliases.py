#!/usr/bin/env python3
"""Actual pinned assets.ps1 with controlled model-hash boundaries; no vendor weights or tools."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE_SHA256 = 'c97f9248d508acca6392610f7ed335dfc9ea88e0bf8f2148541654d41593bf24'
PINS = {
    'small': '7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
    'classic': '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
    'int4': '22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c',
}
SIZES = {'small': 113917248, 'classic': 147756560}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def file(path, family, *, alias=False, delta=0, bind=True, bound_family=None):
    return dict(path=path, family=family, size=(SIZES[family] if alias else 256) + delta,
                bound_family=(bound_family or family) if bind else None)


def cases():
    small = 'models/CC_SMALL_FP8.bin'
    classic = 'models/CC_SILVER_AARDWOLD.bin'
    int4 = file('models/dlssnr-int4.bin', 'int4')
    specs = [
        dict(name='small-alias-nr-on', files=[file(small, 'small', alias=True)],
             receipts={'dlssnr-amd/dlssnr-small.bin': small}),
        dict(name='classic-alias-nr-on', selection='classic', files=[file(classic, 'classic', alias=True), int4],
             receipts={'dlssnr-amd/dlssnr.bin': classic, 'dlssnr-amd/dlssnr-int4.bin': int4['path']}),
        dict(name='small-alias-nr-off', nr=False, files=[file('stage/dlssnr-amd/CC_SMALL_FP8.bin', 'small', alias=True)],
             receipts={'dlssnr-amd/CC_SMALL_FP8.bin': 'stage/dlssnr-amd/CC_SMALL_FP8.bin'}),
        dict(name='classic-alias-nr-off', nr=False, selection='classic',
             files=[file('stage/dlssnr-amd/CC_SILVER_AARDWOLD.bin', 'classic', alias=True)],
             receipts={'dlssnr-amd/CC_SILVER_AARDWOLD.bin': 'stage/dlssnr-amd/CC_SILVER_AARDWOLD.bin'}),
        dict(name='legacy-priority', files=[file('models/dlssnr-small.bin', 'small'), file(small, 'small', alias=True)],
             receipts={'dlssnr-amd/dlssnr-small.bin': 'models/dlssnr-small.bin'}),
        dict(name='invalid-legacy-not-masked', files=[file('models/dlssnr-small.bin', 'small', bind=False),
                                                   file(small, 'small', alias=True)], error='H024.MochiUnavailable'),
        dict(name='legacy-directory-not-masked', directories=['models/dlssnr-small.bin'],
             files=[file(small, 'small', alias=True)], error='H024.MochiUnavailable'),
        dict(name='legacy-only-control', files=[file('models/dlssnr-small.bin', 'small')],
             receipts={'dlssnr-amd/dlssnr-small.bin': 'models/dlssnr-small.bin'}),
        dict(name='unknown-alias-not-added', nr=False, selection='int4',
             files=[file('stage/dlssnr-amd/CC_INT4.bin', 'int4')], receipts={}),
        dict(name='later-root-priority', files=[file('models/dlssnr-small.bin', 'small'),
                                              file('package/normal/dlssnr-amd/CC_SMALL_FP8.bin', 'small', alias=True)],
             receipts={'dlssnr-amd/dlssnr-small.bin': 'package/normal/dlssnr-amd/CC_SMALL_FP8.bin'}),
    ]
    for family, alias in (('small', small), ('classic', classic)):
        for kind, options in (('wrong-size', {'delta': -1}), ('wrong-hash', {'bind': False}),
                              ('wrong-family', {'bound_family': 'classic' if family == 'small' else 'small'})):
            specs.append(dict(name=family+'-alias-'+kind, selection=family,
                              files=[file(alias, family, alias=True, **options)] + ([int4] if family == 'classic' else []),
                              error='H024.MochiUnavailable'))
    return specs


def patch_assets(data, spec, helper):
    require(spec['schema'] == 1 and spec['target'] == 'installer/h024/assets.ps1', 'Patch target differs')
    require(hashlib.sha256(data).hexdigest() == spec['base_sha256'] == BASE_SHA256, 'Unpinned historical assets source')
    require(spec['helper']['destination'] == 'installer/h024/model-aliases.ps1'
            and sha(helper) == spec['helper']['sha256'], 'Alias helper identity differs')
    require(len(spec['hunks']) == 3, 'Exactly three narrow assets changes are required')
    for hunk in spec['hunks']:
        before, after = hunk['before'].encode(), hunk['after'].encode()
        require(data.count(before) == 1 and before != after, 'Patch anchor is absent or ambiguous: '+hunk['id'])
        data = data.replace(before, after)
    require(hashlib.sha256(data).hexdigest() == spec['patched_sha256'], 'Patched source identity differs')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pwsh', default=shutil.which('pwsh'))
    parser.add_argument('--base-assets', type=Path, default=HERE/'tests/fixtures/base164-assets.ps1')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline', action='store_true', help='Run unchanged historical assets for a deliberate RED comparison')
    args = parser.parse_args()
    require(args.pwsh, 'PowerShell is required; put pwsh on PATH or supply --pwsh')
    out = args.out.resolve();out.mkdir(parents=True, exist_ok=False)
    base = args.base_assets.read_bytes()
    require(hashlib.sha256(base).hexdigest() == BASE_SHA256, 'Historical assets fixture differs from delivered 1.6.4')
    helper = HERE/'installer-model-aliases.ps1'
    data = base if args.baseline else patch_assets(base, json.loads((HERE/'installer-model-aliases.patch.json').read_text()), helper)
    scripts = out/'scripts';scripts.mkdir()
    (scripts/'assets.ps1').write_bytes(data)
    if not args.baseline:
        shutil.copyfile(helper, scripts/'model-aliases.ps1')
    specs = cases()
    report = dict(schema=1, scope='Actual pinned assets.ps1 and real filesystem/INI/copy logic, with explicitly substituted fixture model hashes.',
                  baseline=args.baseline, baseline_sha256=BASE_SHA256, tested_assets_sha256=sha(scripts/'assets.ps1'),
                  controlled_hash_boundary=True, real_vendor_weights=False, fixture_sparse_files=True,
                  vendor_executables_executed=False, windows_executed=os.name=='nt', gpu_executed=False,
                  expected_cases=[s['name'] for s in specs], cases=[], passed=False)
    env=dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off', DOTNET_GCHeapHardLimit='0x20000000')
    env.pop('LOCALAPPDATA', None)
    try:
        for spec in specs:
            with tempfile.TemporaryDirectory(prefix='model-alias-case-', dir=out) as td:
                root=Path(td)
                for name in ('stage','game','models','package'):
                    (root/name).mkdir()
                selection=spec.get('selection','small');nr=spec.get('nr',True)
                ini=(f'[DlssNr]\r\nEnabled={str(nr).lower()}\r\nMochizukiOriginalModel={str(selection == "classic").lower()}\r\n'
                     f'MochizukiInt4={str(selection == "int4").lower()}\r\nMochizukiAco=true\r\n; USER SELECTION UNCHANGED\r\n').encode()
                (root/'stage/OptiScaler.ini').write_bytes(ini)
                fixture_rows=[]
                for row in spec['files']:
                    path=root/row['path'];path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open('wb') as stream:
                        stream.write(('PRIVATE HASH-BOUNDARY FIXTURE '+spec['name']+' '+row['path']).encode())
                        stream.truncate(row['size'])
                    fixture_rows.append(dict(path=row['path'], actual_sha256=sha(path), bytes=path.stat().st_size,
                                             simulated_vendor_pin=PINS[row['bound_family']] if row['bound_family'] else None))
                for name in spec.get('directories',[]):
                    (root/name).mkdir(parents=True, exist_ok=True)
                (root/'case.json').write_text(json.dumps(dict(nr=nr,fixtures=fixture_rows)))
                started=time.monotonic()
                command=[str(args.pwsh),'-NoProfile','-NonInteractive','-File',str(HERE/'tests/model-aliases.Tests.ps1'),
                         '-Source',str(ROOT),'-Assets',str(scripts/'assets.ps1'),'-CaseRoot',str(root)]
                proc=subprocess.run(command,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120)
                (out/(spec['name']+'.log')).write_text(proc.stdout+proc.stderr)
                actual_path=root/'actual.json';actual=json.loads(actual_path.read_text()) if actual_path.exists() else {}
                problems=[]
                if proc.returncode != 0:problems.append('PowerShell harness exit '+str(proc.returncode))
                if actual.get('error_code') != spec.get('error'):problems.append('error differs: '+repr(actual.get('error_code')))
                if actual.get('executable_attempts') != 0:problems.append('vendor executable boundary reached')
                if (root/'stage/OptiScaler.ini').read_bytes() != ini:problems.append('user INI selection changed')
                if not spec.get('error'):
                    ready=actual.get('ready') or {};rows={r['path']:r for r in ready.get('files',[])}
                    if set(rows) != set(spec['receipts']):problems.append('receipt paths differ: '+repr(sorted(rows)))
                    for relative,source in spec['receipts'].items():
                        target=root/'stage'/relative;fixture=next(r for r in fixture_rows if r['path']==source)
                        if relative not in rows or not target.is_file():
                            problems.append('receipt has no real staged file: '+relative);continue
                        if rows[relative]['bytes'] != target.stat().st_size or rows[relative]['sha256'] != fixture['simulated_vendor_pin']:
                            problems.append('receipt identity differs: '+relative)
                        if sha(target) != fixture['actual_sha256']:problems.append('wrong model source/priority: '+relative)
                record=dict(name=spec['name'],passed=not problems,problems=problems,exit_code=proc.returncode,
                            seconds=round(time.monotonic()-started,3),command=command,fixtures=fixture_rows,actual=actual)
                report['cases'].append(record)
                (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
                print(spec['name']+': '+('PASS' if not problems else 'FAIL '+ '; '.join(problems)),flush=True)
        report['passed']=len(report['cases']) == len(specs) and all(r['passed'] for r in report['cases'])
    finally:
        report['baseline_input_unchanged']=args.base_assets.read_bytes() == base
        (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    require(report['baseline_input_unchanged'], 'Historical baseline fixture changed')
    print(f"{sum(r['passed'] for r in report['cases'])}/{len(specs)} passed",flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
