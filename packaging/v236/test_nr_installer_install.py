#!/usr/bin/env python3
"""Run all original 34 PowerShell cases on the verified NR installer overlay."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
import nr_installer as release

builder, finalizer = release.builder, release.finalizer
installer = finalizer.installer
require, sha, read, write = release.require, release.sha, release.read, release.write


def run_shard(args):
    matrix = installer.load('nr_installer_matrix_cases', release.ROOT / 'packaging/v20/test_install.py')

    def verify_inputs(package, baseline, lock):
        require(package == args.package and baseline == args.base, 'Installer test selected different inputs')
        identity = release.verify_package(package, args.base_zip, args.base_receipt)
        meta = read(package / 'BUILD-INFO.json')
        record = installer.verify_upgrade231(package, baseline, lock)
        return dict(record, baseline_product_version='2.3.1',
                    baseline_manifest_sha256=sha(baseline / builder.baseline.MANIFEST),
                    package_identity=identity, installer_source_revision=meta['installer_source_revision'],
                    installer_source_manifest_sha256=meta['installer_source_manifest_sha256'])

    # This module instance is used only for the derived input. The original
    # release verifier and the engine's command/case logic stay untouched.
    matrix.verify_updated_anr = verify_inputs
    previous = sys.argv
    try:
        sys.argv = [previous[0], '--package', str(args.package), '--base', str(args.base),
                    '--pwsh', str(args.pwsh), '--out', str(args.out), '--cases', *args.cases]
        matrix.main(version=builder.VERSION, base_version='2.3.1')
    finally:
        sys.argv = previous
    installer.seal_evidence(args.out)


def run_matrix(args):
    require(1 <= args.jobs <= 8, 'Choose one to eight installer workers')
    output = release.companion.output_path(args.out, args.package, args.base)
    shards = output.with_name(output.name + '-shards')
    shards.mkdir(exist_ok=False)
    identity = release.verify_package(args.package, args.base_zip, args.base_receipt)
    case_names = sorted(installer.MATRIX_CASES)
    groups = [case_names[i::args.jobs] for i in range(args.jobs)]
    inputs = ('package', 'base', 'base_zip', 'base_receipt', 'pwsh')

    def run(index):
        selected = groups[index]
        directory = shards / f'shard-{index:02d}'
        log = shards / (directory.name + '.log')
        command = [sys.executable, '-B', str(Path(__file__).resolve())]
        for field in inputs:
            command.extend(('--' + field.replace('_', '-'), str(getattr(args, field))))
        command.extend(('--out', str(directory), '--cases', *selected))
        with log.open('xb') as sink:
            status = subprocess.run(command, cwd=release.ROOT, stdout=sink, stderr=subprocess.STDOUT)
        require(status.returncode == 0, 'Derived installer shard failed: ' + str(log))
        report, receipt = read(directory / 'results.json'), read(directory / 'receipt.json')
        require(report['passed'] is True and report['input_immutable'] is True and report['powershell_executed'] is True
                and report['expected_cases'] == selected and sorted(row['name'] for row in report['cases']) == selected
                and report['source_revision'] == release.BINARY_REVISION and receipt['package_identity'] == identity
                and receipt['results_sha256'] == sha(directory / 'results.json'), 'Derived installer shard evidence differs')
        print(f'{directory.name} passed {len(selected)} original cases', flush=True)
        return directory, report, receipt

    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        results = list(workers.map(run, range(len(groups))))
    differing = {'cases', 'commands', 'expected_cases'}
    report = {key: value for key, value in results[0][1].items() if key not in differing}
    for _, shard, _ in results:
        require({key: value for key, value in shard.items() if key not in differing} == report,
                'Derived installer shard provenance differs')
    report.update(expected_cases=case_names, cases=[], commands=[])
    output.mkdir(exist_ok=False)
    for directory, shard, receipt in results:
        report['cases'].extend(shard['cases'])
        report['commands'].extend(shard['commands'])
        for row in receipt['logs']:
            name = row['path']
            require(len(release.companion.safe_relative(name).parts) == 1 and name.endswith('.log'),
                    'Unsafe installer proof log path')
            source, target = directory / name, output / name
            require(not target.exists() and release.companion.file_matches(source, row),
                    'Duplicate or changed installer proof log: ' + name)
            shutil.copyfile(source, target)
    write(output / 'results.json', report)
    installer.seal_evidence(output)
    finalizer.verify_installer_evidence(output, identity)
    require(release.verify_package(args.package, args.base_zip, args.base_receipt) == identity,
            'Derived installer package changed during the matrix')
    print(f'Verified {len(report["cases"])} PowerShell cases and {len(report["commands"])} command logs on the derived seal',
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'base', 'base-zip', 'base-receipt', 'pwsh', 'out'):
        parser.add_argument('--' + name, type=lambda text: Path(text).resolve(), required=True)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--cases', nargs='+', choices=sorted(installer.MATRIX_CASES), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.cases:
        run_shard(args)
    else:
        run_matrix(args)


if __name__ == '__main__':
    main()
