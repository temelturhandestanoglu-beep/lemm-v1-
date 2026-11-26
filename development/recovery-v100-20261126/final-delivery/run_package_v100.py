#!/usr/bin/env python3
"""Execute the unchanged 1.0 release recipe with two isolated installer workers.

Equivalent to packaging/v100/package-product.sh, with matrix --jobs 2 and
separate concurrent x64/x86 lifecycle processes. No production gate is replaced.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

sys.dont_write_bytecode = True


def require(condition, message):
    if not condition:
        raise ValueError(message)


def record(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Missing regular input: ' + str(path))
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return dict(path=str(path), bytes=path.stat().st_size, sha256=digest)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def load_controls(directory):
    for name in ('common.py', 'advance.py', 'pipeline.py'):
        record(directory / name)
    sys.path.insert(0, str(directory))
    common = importlib.import_module('common')
    pipeline = importlib.import_module('pipeline')
    for name in ('common', 'advance', 'pipeline'):
        require(Path(sys.modules[name].__file__).resolve() == directory / (name + '.py'),
                'Loaded an unexpected control module: ' + name)
    return common, pipeline


def preflight(args):
    for name in ('source', 'build_root', 'build_spec', 'controls', 'base_zip', 'base_tree',
                 'previous', 'official_dir', 'pwsh', 'host_fixture'):
        setattr(args, name, getattr(args, name).resolve())
    requested = args.out.absolute()
    require(not requested.exists() and not requested.is_symlink(), 'Output must be a new path')
    args.out = requested.resolve()
    require(requested == args.out, 'Output path must not contain aliases')
    for directory in (args.source, args.build_root, args.controls, args.base_tree,
                      args.previous, args.official_dir):
        require(directory.is_dir(), 'Missing input directory: ' + str(directory))
        require(not args.out.is_relative_to(directory) and not directory.is_relative_to(args.out),
                'Output overlaps an input: ' + str(directory))
    require(args.out.parent.is_dir(), 'Create the output parent, not the output itself')
    require(shutil.disk_usage(args.out.parent).free >= 16 * 1024**3,
            'Two installer workers require at least 16 GiB free before package assembly')
    spec = read(args.build_spec)
    require(spec.get('schema') == 1 and spec.get('finalized') is True and
            spec.get('product_version') == '1.0' and
            spec.get('build_script') == 'packaging/v100/build-product.sh' and
            spec.get('cpu_workflow') == '.github/workflows/birim-testleri.yml' and
            spec.get('expected_cpu_groups') == 42,
            'Expected the frozen 1.0, seven-component, 42-group source specification')
    common, pipeline = load_controls(args.controls)
    source = common.verify_identity(args.source, spec['product'])
    require(source == spec['product'] and source['history_shallow'] is False,
            'Source differs from the complete frozen history')
    for field in ('build_script', 'cpu_workflow'):
        require(record(args.source / spec[field])['sha256'] == spec[field + '_sha256'],
                'Frozen entry point changed: ' + field)
    status = read(args.build_root / 'status.json')
    require(status.get('passed') is True and status.get('product_version') == '1.0' and
            status.get('product_revision') == source['revision'] and
            status.get('source_expected') == source and
            status.get('source_spec_sha256') == record(args.build_spec)['sha256'] and
            status.get('execution_kind') == 'local' and
            all(status.get(name) is False for name in
                ('github_actions_executed', 'windows_os_executed', 'physical_gpu_executed', 'game_executed')),
            'The final same-source local build must be completed and accepted first')
    for filename in ('source-before-build.json', 'source-after-build.json'):
        require(read(args.build_root / filename) == source, 'Build source history changed: ' + filename)
    acceptance = pipeline.validate_build(args.build_root, spec)
    require(read(args.build_root / 'build-acceptance.json') == status.get('acceptance') == acceptance and
            acceptance.get('passed') is True and len(acceptance['roles']) == 7 and
            acceptance.get('cpu_groups') == 42 and acceptance.get('package_source_scripts') == 16 and
            read(args.build_root / 'build/cpu/results.json').get('version') == '1.0',
            'Native, CPU or installer source acceptance differs')
    inputs = {name: record(getattr(args, name)) for name in
              ('build_spec', 'base_zip', 'pwsh', 'host_fixture')}
    inputs.update(build_status=record(args.build_root / 'status.json'),
                  build_acceptance=record(args.build_root / 'build-acceptance.json'),
                  recipe=record(args.source / 'packaging/v100/recipe.py'),
                  original_package_script=record(args.source / 'packaging/v100/package-product.sh'),
                  previous_manifest=record(args.previous / 'installer/release-manifest.json'))
    inputs['controls'] = {name: record(args.controls / name) for name in
                          ('common.py', 'advance.py', 'pipeline.py')}
    return common, spec, source, acceptance, inputs


class Runner:
    def __init__(self, root, status, common):
        self.root, self.status, self.common = root, status, common
        self.lock = threading.RLock()
        self.active = {}
        self.cancelled = threading.Event()
        self.save()

    def save(self):
        with self.lock:
            self.common.write_json(self.root / 'package-execution.json', self.status)

    def stop(self):
        self.cancelled.set()
        with self.lock:
            active = list(self.active.values())
        for process in active:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        for process in active:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def run(self, name, command, source, timeout=7200):
        started = time.monotonic()
        log = self.root / (name + '.log')
        row = dict(name=name, argv=[str(value) for value in command], cwd=str(source),
                   status='running', log=log.name)
        with self.lock:
            self.status['stages'].append(row)
            self.save()
        print(json.dumps(dict(stage=name, status='running')), flush=True)
        code = 125
        try:
            require(not self.cancelled.is_set(), 'Execution was cancelled')
            with log.open('xb') as output:
                with self.lock:
                    require(not self.cancelled.is_set(), 'Execution was cancelled')
                    process = subprocess.Popen(row['argv'], cwd=source, env=self.common.public_env(),
                                               stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
                    self.active[name] = process
                try:
                    code = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=5)
                    code = 124
                    output.write(b'\nControlled package phase timeout.\n')
        except Exception as error:
            row['error'] = self.common.redact_text(str(error))
        finally:
            with self.lock:
                self.active.pop(name, None)
                row.update(exit_code=code, status='passed' if code == 0 else 'failed',
                           seconds=round(time.monotonic() - started, 3))
                if log.is_file():
                    row['log_identity'] = record(log)
                self.save()
        print(json.dumps(row, sort_keys=True), flush=True)
        return code


def execute(args):
    common, spec, source, acceptance, inputs = preflight(args)
    if args.preflight_only:
        print(json.dumps(dict(passed=True, source=source, build_acceptance=acceptance,
                              execution_performed=False), sort_keys=True))
        return 0
    args.out.mkdir(exist_ok=False)
    status = dict(schema=1, passed=False, product_version='1.0', source=source,
                  execution_kind='local', driver=record(Path(__file__).resolve()), inputs=inputs,
                  matrix_jobs=2, lifecycle_processes=2, original_gates_unchanged=True,
                  windows_os_executed=False, physical_gpu_executed=False, game_executed=False,
                  free_disk_bytes_before=shutil.disk_usage(args.out).free, stages=[])
    runner = Runner(args.out, status, common)
    def interrupted(signum, frame):
        runner.stop()
        raise KeyboardInterrupt('Package execution interrupted by signal ' + str(signum))
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    started = time.monotonic()
    recipe = args.source / 'packaging/v100/recipe.py'
    standard = args.out / 'standard/Lemmylevni-1.0-final'
    package = args.out / 'Lemmylevni-1.0-NR-Dahil'
    build = args.build_root / 'build'
    def step(name, arguments):
        code = runner.run(name, [sys.executable, '-B', recipe, *arguments], args.source)
        require(code == 0, 'Package phase failed: ' + name)
    try:
        standard.parent.mkdir(exist_ok=False)
        step('standard-assemble', ['build', '--base-zip', args.base_zip, '--core', build / 'core',
             '--nr-runtime-build', build / 'nr', '--host-build', build / 'host',
             '--dxgi-proxy-build', build / 'dxgi', '--d3d9-proxy-build', build / 'd3d9',
             '--opengl32-proxy-build', build / 'opengl32', '--carrier-build', build / 'daniel-carrier',
             '--tests', build / 'cpu/results.json', '--out', standard])
        step('nr-assemble', ['assemble', '--standard', standard, '--official-dir', args.official_dir,
                            '--out', package])
        require(runner.run('int4-arguments', [args.pwsh, '-NoProfile', '-NonInteractive', '-File',
                args.source / 'packaging/v238/test_int4_arguments.ps1', package], args.source, timeout=300) == 0,
                'INT4 argument validation failed')
        require(shutil.disk_usage(args.out).free >= 12 * 1024**3,
                'Two installer workers require at least 12 GiB free after assembly')
        step('matrix', ['matrix', '--standard', standard, '--package', package, '--base', args.base_tree,
             '--pwsh', args.pwsh, '--verified-host-fixture', args.host_fixture,
             '--out', args.out / 'installer-evidence', '--jobs', '2'])
        def lifecycle(architecture):
            return runner.run(architecture, [sys.executable, '-B', recipe, 'lifecycle', '--standard', standard,
                '--package', package, '--previous', args.previous, '--pwsh', args.pwsh,
                '--verified-host-fixture', args.host_fixture, '--out', args.out / (architecture + '-evidence'),
                '--arch', architecture], args.source)
        with ThreadPoolExecutor(max_workers=2) as workers:
            codes = list(workers.map(lifecycle, ('x64', 'x86')))
        require(codes == [0, 0], 'At least one architecture lifecycle or settings retry failed')
        step('finalize', ['finalize', '--standard', standard, '--package', package,
             '--installer-evidence', args.out / 'installer-evidence',
             '--x64-evidence', args.out / 'x64-evidence', '--x86-evidence', args.out / 'x86-evidence',
             '--out', args.out / 'delivery'])
        after = common.verify_identity(args.source, spec['product'])
        require(after == source, 'Complete source history changed during packaging')
        delivery = read(args.out / 'delivery/delivery-receipt.json')
        require(delivery.get('version') == '1.0' and all(delivery.get(name) == source['revision'] for name in
                ('source_revision', 'binary_source_revision', 'installer_source_revision')) and
                delivery.get('source_manifest_sha256') == source['canonical_manifest_sha256'] and
                delivery.get('powershell_executed') is True and
                delivery.get('physical_gpu_executed') is False and delivery.get('game_executed') is False,
                'Final delivery source or execution scope differs')
        require(delivery['archive']['path'] == 'Lemmylevni-1.0-NR-Dahil.zip', 'Final archive name differs')
        archive = record(args.out / 'delivery' / delivery['archive']['path'])
        require(all(archive[name] == delivery['archive'][name] for name in ('bytes', 'sha256')),
                'Final archive bytes differ from the accepted receipt')
        for name, identity in inputs.items():
            records = identity.values() if name == 'controls' else (identity,)
            for item in records:
                require(record(item['path']) == item, 'Recorded input changed during packaging: ' + name)
        status.update(passed=True, source_after=after, archive=archive,
                      delivery_receipt=record(args.out / 'delivery/delivery-receipt.json'))
    except BaseException as error:
        runner.stop()
        status.update(passed=False, error=common.redact_text(type(error).__name__ + ': ' + str(error)))
    finally:
        status.update(seconds=round(time.monotonic() - started, 3),
                      free_disk_bytes_after=shutil.disk_usage(args.out).free)
        runner.save()
        print('LEMMYLEVNI_PACKAGE_EXECUTION ' + json.dumps(status, sort_keys=True), flush=True)
    return 0 if status['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'build-root', 'build-spec', 'controls', 'out', 'base-zip', 'base-tree',
                 'previous', 'official-dir', 'pwsh', 'host-fixture'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--preflight-only', action='store_true', help='Read and verify accepted inputs; create no output')
    args = parser.parse_args()
    try:
        return execute(args)
    except Exception as error:
        print(type(error).__name__ + ': ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
