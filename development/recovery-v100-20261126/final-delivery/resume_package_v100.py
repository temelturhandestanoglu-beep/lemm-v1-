#!/usr/bin/env python3
"""Resume an incomplete 1.0 matrix, preserving completed assembly and old evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import signal
import sys
import time

sys.dont_write_bytecode = True
ORIGINAL_DRIVER_SHA = '9c22a0677dba20708edf2620607f361f6f39cd409e272867b7f4817ba88c6e1c'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--package-root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--preflight-only', action='store_true')
    args = parser.parse_args()
    driver = Path(__file__).resolve().with_name('run_package_v100.py')
    if hashlib.sha256(driver.read_bytes()).hexdigest() != ORIGINAL_DRIVER_SHA:
        raise ValueError('Original reviewed package driver changed')
    module = importlib.util.spec_from_file_location('v100_original_package_runner', driver)
    base = importlib.util.module_from_spec(module)
    module.loader.exec_module(base)
    require, read, record = base.require, base.read, base.record
    source, root = args.source.resolve(), args.package_root.resolve()
    out = args.out.absolute()
    require(out == out.resolve() and not out.exists() and not out.is_symlink(), 'Resume output must be new and canonical')
    standard, package = root / 'standard/Lemmylevni-1.0-final', root / 'Lemmylevni-1.0-NR-Dahil'
    for protected in (source, standard, package):
        require(not out.is_relative_to(protected) and not protected.is_relative_to(out), 'Resume output overlaps an input')
    require(out.parent.is_dir() and shutil.disk_usage(out.parent).free >= 12 * 1024**3,
            'Two installer workers require 12 GiB free with existing assembly')
    original_path = root / 'package-execution.json'
    original_record, original = record(original_path), read(original_path)
    require(original.get('schema') == 1 and original.get('product_version') == '1.0' and
            original.get('passed') is False and original.get('driver') == record(driver) and
            original.get('matrix_jobs') == original.get('lifecycle_processes') == 2 and
            original.get('original_gates_unchanged') is True and original.get('execution_kind') == 'local',
            'Expected the original reviewed incomplete 1.0 execution')
    stages = original['stages']
    require([row['name'] for row in stages] == ['standard-assemble', 'nr-assemble', 'int4-arguments', 'matrix'] and
            stages[-1]['status'] == 'running' and 'exit_code' not in stages[-1],
            'This continuation accepts only a matrix without a recorded terminal result')
    for row in stages[:3]:
        require(row.get('status') == 'passed' and row.get('exit_code') == 0 and
                row.get('log_identity') == record(root / row['log']), 'Completed phase evidence changed')
    inputs = original['inputs']
    def verify_recorded_inputs():
        for name, identity in inputs.items():
            for item in (identity.values() if name == 'controls' else (identity,)):
                require(record(item['path']) == item, 'Original input changed: ' + name)
        require(record(original_path) == original_record, 'Original execution receipt changed')
    verify_recorded_inputs()
    controls = Path(inputs['controls']['common.py']['path']).parent
    common, pipeline = base.load_controls(controls)
    spec = read(inputs['build_spec']['path'])
    frozen = common.verify_identity(source, spec['product'])
    require(spec.get('finalized') is True and spec.get('product_version') == '1.0' and
            spec.get('expected_cpu_groups') == 42 and frozen == spec['product'] == original['source'] and
            frozen['history_shallow'] is False, 'Complete frozen 1.0 source differs')
    build_root = Path(inputs['build_status']['path']).parent
    status = read(inputs['build_status']['path'])
    acceptance = pipeline.validate_build(build_root, spec)
    require(status.get('passed') is True and status.get('product_version') == '1.0' and
            status.get('source_expected') == frozen and status.get('source_spec_sha256') == inputs['build_spec']['sha256'] and
            status.get('acceptance') == read(inputs['build_acceptance']['path']) == acceptance and
            acceptance.get('passed') is True and len(acceptance['roles']) == 7 and
            acceptance.get('cpu_groups') == 42 and acceptance.get('package_source_scripts') == 16 and
            read(build_root / 'build/cpu/results.json').get('version') == '1.0',
            'Final native/CPU/installer source acceptance changed')
    for name in ('source-before-build.json', 'source-after-build.json'):
        require(read(build_root / name) == frozen, 'Build full-history record differs')
    if args.preflight_only:
        print(json.dumps(dict(passed=True, source=frozen, build_acceptance=acceptance,
                              completed_phases_preserved=3, execution_performed=False)))
        return 0
    out.mkdir(exist_ok=False)
    shutil.copyfile(original_path, out / 'previous-package-execution.json')
    note = dict(schema=1, previous_receipt=original_record, previous_state='matrix has no terminal receipt',
                interruption_cause='unknown', previous_partial_matrix_accepted=False,
                previous_native_build_and_assembly_preserved=True)
    common.write_json(out / 'interruption-observation.json', note)
    state = dict(schema=1, passed=False, product_version='1.0', source=frozen, execution_kind='local',
                 driver=record(Path(__file__).resolve()), original_driver=record(driver),
                 original_execution=original_record, inherited_completed_phases=stages[:3], inputs=inputs,
                 matrix_jobs=2, lifecycle_processes=2, original_gates_unchanged=True,
                 windows_os_executed=False, physical_gpu_executed=False, game_executed=False, stages=[])
    runner = base.Runner(out, state, common)
    def interrupted(signum, frame):
        runner.stop()
        raise KeyboardInterrupt('Resume interrupted by signal ' + str(signum))
    signal.signal(signal.SIGINT, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    recipe = source / 'packaging/v100/recipe.py'
    common_args = ['--standard', standard, '--package', package]
    def step(name, command):
        require(runner.run(name, [sys.executable, '-B', recipe, *command], source) == 0, 'Resume phase failed: ' + name)
    started = time.monotonic()
    try:
        step('verify-existing-assembly', ['verify', *common_args])
        verified = read(out / 'verify-existing-assembly.log')
        assembled = read(root / 'nr-assemble.log')
        require(verified.get('passed') is True and verified['package_identity'] == assembled['package_identity'],
                'Existing assembly differs from its completed phase identity')
        matrix = stages[-1]['argv']
        base_tree = Path(matrix[matrix.index('--base') + 1])
        pwsh, host = Path(inputs['pwsh']['path']), Path(inputs['host_fixture']['path'])
        previous = Path(inputs['previous_manifest']['path']).parents[1]
        step('matrix', ['matrix', *common_args, '--base', base_tree, '--pwsh', pwsh,
                       '--verified-host-fixture', host, '--out', out / 'installer-evidence', '--jobs', '2'])
        def lifecycle(arch):
            return runner.run(arch, [sys.executable, '-B', recipe, 'lifecycle', *common_args,
                '--previous', previous, '--pwsh', pwsh, '--verified-host-fixture', host,
                '--out', out / (arch + '-evidence'), '--arch', arch], source)
        with ThreadPoolExecutor(max_workers=2) as workers:
            codes = list(workers.map(lifecycle, ('x64', 'x86')))
        require(codes == [0, 0], 'A lifecycle or settings retry failed')
        step('finalize', ['finalize', *common_args, '--installer-evidence', out / 'installer-evidence',
             '--x64-evidence', out / 'x64-evidence', '--x86-evidence', out / 'x86-evidence', '--out', out / 'delivery'])
        after = common.verify_identity(source, spec['product'])
        require(after == frozen, 'Frozen source history changed')
        receipt = read(out / 'delivery/delivery-receipt.json')
        require(receipt.get('version') == '1.0' and receipt.get('package_identity') == assembled['package_identity'] and
                all(receipt.get(name) == frozen['revision'] for name in
                    ('source_revision', 'binary_source_revision', 'installer_source_revision')) and
                receipt.get('source_manifest_sha256') == frozen['canonical_manifest_sha256'] and
                receipt.get('powershell_executed') is True and receipt.get('physical_gpu_executed') is False and
                receipt.get('game_executed') is False and receipt['archive']['path'] == 'Lemmylevni-1.0-NR-Dahil.zip',
                'Final delivery identity or scope differs')
        archive = record(out / 'delivery' / receipt['archive']['path'])
        require(all(archive[name] == receipt['archive'][name] for name in ('bytes', 'sha256')), 'Archive bytes differ')
        verify_recorded_inputs()
        state.update(passed=True, source_after=after, archive=archive,
                     delivery_receipt=record(out / 'delivery/delivery-receipt.json'))
    except BaseException as error:
        runner.stop()
        state.update(passed=False, error=common.redact_text(type(error).__name__ + ': ' + str(error)))
    finally:
        state.update(seconds=round(time.monotonic() - started, 3), free_disk_bytes_after=shutil.disk_usage(out).free)
        runner.save()
        print('LEMMYLEVNI_PACKAGE_RESUME ' + json.dumps(state, sort_keys=True), flush=True)
    return 0 if state['passed'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print(type(error).__name__ + ': ' + str(error), file=sys.stderr)
        raise SystemExit(1)
