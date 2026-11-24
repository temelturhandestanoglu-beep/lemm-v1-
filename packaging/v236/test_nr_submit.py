#!/usr/bin/env python3
"""Verify composition rejection gates and real package PowerShell transactions.

No game or GPU execution is claimed. Both migration architectures start with
the exact e529 full delivery, configure active Daniel NR/FG, then retain
the actual INI bytes through Auto update, rollback, reapply and uninstall.
"""
from __future__ import annotations

import argparse
import copy
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
if 'release' not in globals():
    import nr_submit as release
from test_nr_daniel_install import PROFILE, parse_ini, put_ini
import test_nr_companion_install as fixture
from test_nr_daniel_x86 import BINARIES

builder, finalizer = release.builder, release.finalizer
installer = finalizer.installer
require, sha, read, write = release.require, release.sha, release.read, release.write


def matrix_shard(args):
    engine = installer.load('nr_submit_matrix_cases', release.ROOT / 'packaging/v20/test_install.py')

    def verify_inputs(package, baseline, lock):
        require(package == args.package and baseline == args.base, 'Installer test selected different inputs')
        layer = release.open_layer(args.standard)
        identity = release.verify_tree(package, layer)
        record = installer.verify_upgrade231(package, baseline, lock)
        return dict(record, baseline_product_version='2.3.1',
                    baseline_manifest_sha256=sha(baseline / builder.baseline.MANIFEST),
                    package_identity=identity, standard_package_identity=layer.standard_identity,
                    fixture_sha256=layer.snapshot['files'][release.FIXTURE])

    # Extend only the input gate. Keep the historical case/command engine intact.
    engine.verify_updated_anr = verify_inputs
    original = sys.argv
    try:
        sys.argv = [original[0], '--package', str(args.package), '--base', str(args.base),
                    '--pwsh', str(args.pwsh), '--out', str(args.out), '--cases', *args.cases]
        engine.main(version=builder.VERSION, base_version='2.3.1')
    finally:
        sys.argv = original
    installer.seal_evidence(args.out)


def matrix(args):
    require(1 <= args.jobs <= 8, 'Choose one to eight installer workers')
    output = release.companion.output_path(args.out, args.package, args.standard, args.base)
    layer = release.open_layer(args.standard)
    identity = release.verify_tree(args.package, layer)
    shards = output.with_name(output.name + '-shards')
    shards.mkdir(exist_ok=False)
    names = sorted(installer.MATRIX_CASES)
    groups = [names[index::args.jobs] for index in range(args.jobs)]

    def run(index):
        directory = shards / f'shard-{index:02d}'
        log = shards / (directory.name + '.log')
        entry = getattr(builder.release, 'INSTALLER_VALIDATION', __file__)
        command = [sys.executable, '-B', str(release.ROOT / entry), 'matrix']
        for field in ('package', 'standard', 'base', 'pwsh'):
            command.extend(('--' + field, str(getattr(args, field))))
        command.extend(('--out', str(directory), '--cases', *groups[index]))
        with log.open('xb') as sink:
            status = subprocess.run(command, cwd=release.ROOT, stdout=sink, stderr=subprocess.STDOUT)
        require(status.returncode == 0, 'Installer shard failed: ' + str(log))
        report, receipt = read(directory / 'results.json'), read(directory / 'receipt.json')
        require(report['passed'] is True and report['input_immutable'] is True and report['powershell_executed'] is True and
                report['expected_cases'] == groups[index] and sorted(row['name'] for row in report['cases']) == groups[index] and
                report['source_revision'] == layer.snapshot['revision'] and receipt['package_identity'] == identity and
                receipt['results_sha256'] == sha(directory / 'results.json'), 'Installer shard evidence differs')
        print(f'{directory.name} passed {len(groups[index])} original cases', flush=True)
        return directory, report, receipt

    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        results = list(workers.map(run, range(args.jobs)))
    varying = {'cases', 'commands', 'expected_cases'}
    report = {key: value for key, value in results[0][1].items() if key not in varying}
    for _, shard, _ in results:
        require({key: value for key, value in shard.items() if key not in varying} == report,
                'Installer shard source provenance differs')
    report.update(expected_cases=names, cases=[], commands=[])
    output.mkdir(exist_ok=False)
    for directory, shard, receipt in results:
        report['cases'].extend(shard['cases'])
        report['commands'].extend(shard['commands'])
        for row in receipt['logs']:
            name = row['path']
            require(len(release.companion.safe_relative(name).parts) == 1 and name.endswith('.log') and
                    not (output / name).exists() and release.companion.file_matches(directory / name, row),
                    'Installer log missing, changed or duplicated')
            shutil.copyfile(directory / name, output / name)
    write(output / 'results.json', report)
    installer.seal_evidence(output)
    finalizer.verify_installer_evidence(output, identity)
    require(release.verify_tree(args.package, layer) == identity and release.source_snapshot() == layer.snapshot,
            'Package or source changed during the matrix')
    print(f'Passed {len(report["cases"])} installer cases; {len(report["commands"])} retained command logs', flush=True)


def lifecycle(args):
    layer = release.open_layer(args.standard)
    current = release.verify_tree(args.package, layer)
    previous = release.verify_previous(args.previous)
    output = release.companion.output_path(args.out, args.package, args.standard, args.previous)
    require(current['critical_sha256'] != previous['critical_sha256'] and
            sha(args.package / 'opennr/OptiScaler.dll') != sha(args.previous / 'opennr/OptiScaler.dll'),
            'Migration requires a distinct freshly built core')
    packages = {args.package: (current, read(args.package / release.MANIFEST)),
                args.previous: (previous, read(args.previous / release.MANIFEST))}
    def routes(manifest):
        return [(row['source'], row['destination']) for row in manifest['runtime']]
    require(routes(packages[args.package][1]) == routes(packages[args.previous][1]), 'Runtime layout changed')
    output.mkdir()
    commands, profiles, scenarios = [], {}, {}
    proof = dict(schema=1, passed=False, arch=args.arch, source_revision=layer.snapshot['revision'],
                 fixture_sha256=layer.snapshot['files'][release.FIXTURE],
                 profile_fixture_sha256=layer.snapshot['files']['packaging/v236/test_nr_daniel_install.py'],
                 package_identity=current, standard_package_identity=layer.standard_identity,
                 previous_package_identity=previous, commands=commands, profiles=profiles, scenarios=scenarios,
                 powershell_executed=True, windows_executed=os.name == 'nt', game_executed=False,
                 gpu_executed=False, neuralhub_executed=False, input_immutable=False,
                 powershell_sha256=sha(args.pwsh),
                 powershell_version=subprocess.check_output([str(args.pwsh), '-NoProfile', '-NonInteractive',
                    '-Command', '$PSVersionTable.PSVersion.ToString()'], text=True).strip())
    write(output / 'results.json', proof)
    with tempfile.TemporaryDirectory(prefix='nr-submit-lifecycle-', dir=output.parent) as temporary:
        workspace = Path(temporary)

        def run(label, arguments, sandbox, extra_env=None):
            temp = sandbox / 'temp'
            temp.mkdir(exist_ok=True)
            env = dict(os.environ, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
                       POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off',
                       DOTNET_GCHeapHardLimit='0x20000000')
            env.update(extra_env or {})
            start = time.monotonic()
            proc = subprocess.run([str(args.pwsh), '-NoProfile', '-NonInteractive', *map(str, arguments)],
                                  env=env, capture_output=True, timeout=600)
            log = output / (label + '.log')
            log.write_bytes(proc.stdout + proc.stderr)
            commands.append(dict(name=label, exit_code=proc.returncode, log=log.name,
                                 seconds=round(time.monotonic() - start, 3)))
            write(output / 'results.json', proof)
            require(proc.returncode == 0, f'{label} exited {proc.returncode}; see {log}')
            print(label + ' passed', flush=True)
            return proc.stdout.decode('utf-8-sig').strip()

        if args.arch == 'x64':
            command = ("$ErrorActionPreference='Stop'; . (Join-Path $env:NR_SUBMIT_PACKAGE "
                       "'installer/h024/transaction.ps1'); H024-VerifyPackage $env:NR_SUBMIT_PACKAGE")
            actual = run('package-verify', ['-Command', command], workspace,
                         {'NR_SUBMIT_PACKAGE': str(args.package)})
            require(actual == current['critical_sha256'], 'H024 verifier returned the wrong package seal')

        def scenario(name):
            sandbox = workspace / name
            sandbox.mkdir()
            game = sandbox / 'Game with spaces'
            game.mkdir()
            prefix = 'OptiScaler64/' if args.arch == 'x86' else ''
            runtime = game / prefix
            protected = {}
            imports = ['d3d9.dll'] if args.arch == 'x86' else ['vulkan-1.dll', 'version.dll']
            fixture.write_user(game, protected, 'Game.exe',
                               fixture.fixtures.pe_bytes(imports, 0x14C if args.arch == 'x86' else 0x8664))
            fixture.write_user(game, protected, 'save.dat', b'Existing saved game\x00\xff\r\n')
            fixture.add_models(game, protected, prefix + 'DanielMFG/data', 'original')
            fixture.write_user(game, protected, prefix + 'DanielMFG/store/settings.ini', b'[Overlay]\r\nToggleKey=255\r\n')
            rows = []
            scenarios[name] = rows

            def transaction(label, package, action, expected, mode='auto'):
                run(name + '-' + label, ['-File', package / 'installer/h024/install.ps1',
                    '-Target', game / 'Game.exe', '-Action', action, '-Mode', mode], sandbox)
                fixture.assert_protected(game, protected)
                state = read(game / 'lemmylevni-h024-history/state.json')
                row = dict(phase=label, mode=mode, status=state['status'], seal=None,
                           protected_sha256=dict(protected))
                if expected is None:
                    require(state['status'] == 'uninstalled' and fixture.matrix.inventory(game) == protected,
                            'Uninstall did not retain exactly the protected user files')
                else:
                    identity, manifest = packages[expected]
                    assets = read(runtime / 'OptiScaler/h024-assets.json')
                    require(state['status'] == 'installed' and
                            state['packageHash'] == assets['package_sha256'] == identity['critical_sha256'] and
                            assets['source_revision'] == identity['source_revision'] and
                            assets['product_version'] == manifest['version'], 'Wrong installed source, version or seal')
                    file_rows = {item['path']: item for item in manifest['files']}
                    selected = BINARIES if args.arch == 'x86' else [
                        ('version.dll', 'opennr/OptiScaler.dll', 'x64')]
                    installed = {}
                    for destination, source, architecture in selected:
                        expected_row, path = file_rows[source], game / destination
                        require(path.is_file() and path.stat().st_size == expected_row['bytes'] and
                                sha(path) == expected_row['sha256'] and
                                (not architecture or expected_row['architecture'] == architecture),
                                'Wrong installed binary: ' + destination)
                        installed[destination] = expected_row['sha256']
                    for item in manifest['runtime']:
                        relative = prefix + item['destination']
                        if relative not in protected and not relative.lower().endswith('.ini'):
                            path = game / relative
                            require(path.is_file() and sha(path) == item['sha256'], 'Installed runtime differs: ' + relative)
                    row.update(seal=identity['critical_sha256'], installed_sha256=installed)
                rows.append(row)
                write(output / 'results.json', proof)

            def configure():
                user = {}
                fixture.configure(runtime, user)
                settings = (runtime / 'OptiScaler.ini').read_bytes()
                for section, values in PROFILE.items():
                    for key, value in values.items():
                        settings = put_ini(settings, section, key, value)
                parsed = parse_ini(settings)
                require(all(parsed.get(section, {}).get(key) == value for section, values in PROFILE.items()
                            for key, value in values.items()), 'Fixture did not select active Daniel NR/FG')
                fixture.write_user(runtime, user, 'OptiScaler.ini', settings)
                protected.update({prefix + path: value for path, value in user.items()})
                path = output / ('configured-' + name + '.ini')
                path.write_bytes(settings)
                profiles[name] = dict(sha256=sha(path), profile=PROFILE)
                write(output / 'results.json', proof)

            if name == 'fresh':
                transaction('install', args.package, 'install', args.package, mode='mfg')
                configure()
                (runtime / fixture.MANAGED_TEST_FILE).unlink()
                transaction('repair', args.package, 'install', args.package)
            else:
                transaction('install-previous', args.previous, 'install', args.previous, mode='mfg')
                configure()
                transaction('update', args.package, 'install', args.package)
                fixture.add_models(game, protected, prefix + 'OptiScaler/PrivateNeuralHub/data', 'after-update')
                transaction('rollback', args.package, 'rollback', args.previous)
                transaction('reapply', args.package, 'install', args.package)
            transaction('uninstall', args.package, 'uninstall', None)

        # Distinct workspaces; execute sequentially to keep partial proof writes atomic.
        for name in release.lifecycle_phases(args.arch, current):
            scenario(name)
    require(builder.package_identity(args.package, layer.snapshot) == current and
            builder.package_identity(args.standard, layer.snapshot) == layer.standard_identity and
            builder.package_identity(args.previous, read(args.previous / release.PREVIOUS_SOURCE_MANIFEST)) == previous and
            release.source_snapshot() == layer.snapshot, 'Lifecycle source or package input changed')
    proof.update(passed=True, input_immutable=True, logs=[dict(path=path.name, bytes=path.stat().st_size, sha256=sha(path))
        for path in sorted(output.glob('*.log'))])
    write(output / 'results.json', proof)
    with tempfile.TemporaryDirectory(prefix='nr-submit-proof-check-', dir=output.parent) as check:
        release.save_lifecycle(output, Path(check) / 'verified', current, layer, args.arch)
    print(f'{args.arch} active Daniel lifecycle passed: {len(commands)} actual PowerShell commands', flush=True)


class CompositionContractTests(unittest.TestCase):
    """Small negative examples for the new boundary, without repeating the matrix."""

    def test_stale_seal_rejected_before_composition_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            tree = Path(temporary)
            (tree / 'original.txt').write_bytes(b'original bytes')
            builder.legacy.seal(tree, dict(runtime=[], source_revision='fixture'))
            builder.legacy.verify_seal(tree)
            (tree / 'original.txt').write_bytes(b'corrupted bytes')
            layer = release.Layer({}, {}, {}, {}, {})
            with self.assertRaisesRegex(RuntimeError, 'sealed file identity differs'):
                release.verify_tree(tree, layer)

    def test_relabelled_binary_source_rejected(self):
        snapshot = dict(revision='fresh-source', files={})
        info = dict(source_revision='fresh-source', binary_source_revision='old-binary-source')
        manifest = dict(source_revision='fresh-source')
        with self.assertRaisesRegex(RuntimeError, 'binary source differs'):
            release.source_bindings(info, manifest, snapshot)
        info['binary_source_revision'] = 'fresh-source'
        release.source_bindings(info, manifest, snapshot)

    def test_unexpected_resealed_delta_rejected(self):
        old = dict(source_revision='fixture', runtime=[], files=[dict(path='runtime.txt', sha256='original')])
        generated = {name: b'' for name in release.MUTABLE | {
            release.companion.BASE_METADATA, release.companion.PROVENANCE}}
        layer = release.Layer({}, {}, old, {}, generated)
        manifest = copy.deepcopy(old)
        manifest.update(nr_companion=release.companion.asset_record(), nr_submit={})
        manifest['files'].extend(dict(path=name) for name in sorted(release.ADDED))
        release.verify_delta(manifest, layer)
        manifest['files'].append(dict(path='unexpected-runtime.bin'))
        with self.assertRaisesRegex(RuntimeError, 'exact allowlist'):
            release.verify_delta(manifest, layer)

    def test_changed_inherited_runtime_rejected(self):
        old = dict(source_revision='fixture', runtime=[], files=[dict(path='runtime.txt', sha256='original')])
        generated = {name: b'' for name in release.MUTABLE | {
            release.companion.BASE_METADATA, release.companion.PROVENANCE}}
        layer = release.Layer({}, {}, old, {}, generated)
        manifest = copy.deepcopy(old)
        manifest.update(nr_companion=release.companion.asset_record(), nr_submit={})
        manifest['files'].extend(dict(path=name) for name in sorted(release.ADDED))
        manifest['files'][0]['sha256'] = 'changed'
        with self.assertRaisesRegex(RuntimeError, 'Standard package file changed'):
            release.verify_delta(manifest, layer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('contracts')
    for action, fields in {'matrix': ('base',), 'lifecycle': ('previous',)}.items():
        command = sub.add_parser(action)
        for name in ('package', 'standard', 'pwsh', 'out', *fields):
            command.add_argument('--' + name, type=lambda value: Path(value).resolve(), required=True)
        if action == 'matrix':
            command.add_argument('--jobs', type=int, default=4)
            command.add_argument('--cases', nargs='+', choices=sorted(installer.MATRIX_CASES), help=argparse.SUPPRESS)
        else:
            command.add_argument('--arch', choices=('x64', 'x86'), required=True)
    args = parser.parse_args()
    if args.action == 'contracts':
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(CompositionContractTests)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        raise SystemExit(0 if result.wasSuccessful() else 1)
    elif args.action == 'matrix':
        (matrix_shard if args.cases else matrix)(args)
    else:
        lifecycle(args)


if __name__ == '__main__':
    main()
