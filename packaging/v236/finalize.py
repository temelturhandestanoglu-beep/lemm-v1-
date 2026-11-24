#!/usr/bin/env python3
"""Seal one installer ZIP only after the complete matrix tested these exact package bytes."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import zipfile

if __name__ == '__main__':
    sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


builder = globals().get('builder') or load('release236_finalizer_builder', HERE / 'build.py')
installer = globals().get('installer') or load('release236_finalizer_installer', HERE / 'test_install.py')
require, sha = builder.require, builder.sha
PREFIX = 'Lemmylevni-' + builder.VERSION + '-' + builder.RELEASE_BUILD
ZIP_TIME = (2026, 11, 23, 0, 0, 0)


def file_inventory(tree):
    require(tree.is_dir() and not tree.is_symlink(), 'Package root is missing or linked')
    result = {}
    for path in sorted(tree.rglob('*')):
        require(not path.is_symlink(), 'Linked package ZIP input')
        if path.is_file():
            name = path.relative_to(tree).as_posix()
            builder.common.safe_relative(name)
            result[name] = dict(bytes=path.stat().st_size, sha256=sha(path))
    require(result and len({name.casefold() for name in result}) == len(result), 'Empty or colliding ZIP inventory')
    return result


def write_zip(tree, output, inventory):
    builder.common.assert_new_output(output)
    actual = {p.relative_to(tree).as_posix() for p in tree.rglob('*') if p.is_file()}
    require(actual == set(inventory), 'Package source changed before ZIP creation')
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as stream:
        for name, expected in sorted(inventory.items()):
            path = tree / builder.common.safe_relative(name)
            require(path.is_file() and not path.is_symlink(), 'Package source changed before ZIP creation')
            row = zipfile.ZipInfo(PREFIX + '/' + name, ZIP_TIME)
            row.create_system = 3
            row.external_attr = (stat.S_IFREG | 0o644) << 16
            row.compress_type = zipfile.ZIP_DEFLATED
            digest, size = hashlib.sha256(), 0
            with path.open('rb') as source, stream.open(row, 'w', force_zip64=True) as sink:
                for block in iter(lambda: source.read(1 << 20), b''):
                    digest.update(block); size += len(block); sink.write(block)
            require(size == expected['bytes'] and digest.hexdigest() == expected['sha256'],
                    'Package source changed during ZIP creation: ' + name)


def verify_zip(path, inventory):
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        names = [row.filename for row in members]
        require(len(names) == len(inventory) and len(set(names)) == len(names)
                and set(names) == {PREFIX + '/' + name for name in inventory}, 'Final ZIP inventory differs')
        for row in members:
            name = row.filename[len(PREFIX) + 1:]
            expected = inventory[name]
            require(not row.is_dir() and stat.S_IFMT(row.external_attr >> 16) == stat.S_IFREG
                    and row.file_size == expected['bytes'] and not row.flag_bits & 1,
                    'Final ZIP file identity differs: ' + name)
            digest, size = hashlib.sha256(), 0
            with archive.open(row) as stream:
                for block in iter(lambda: stream.read(1 << 20), b''):
                    digest.update(block); size += len(block)
            require(size == expected['bytes'] and digest.hexdigest() == expected['sha256'],
                    'Final ZIP file identity differs: ' + name)


def verify_installer_evidence(directory, package_identity):
    result_path, receipt_path = directory / 'results.json', directory / 'receipt.json'
    require(all(path.is_file() and not path.is_symlink() for path in (result_path, receipt_path)),
            'Installer result and receipt are required')
    report, receipt = builder.read(result_path), builder.read(receipt_path)
    require(type(receipt.get('schema')) is int and receipt['schema'] == 1
            and receipt.get('version') == builder.VERSION and receipt.get('results_sha256') == sha(result_path)
            and builder.same_json(receipt.get('package_identity'), package_identity),
            'Installer receipt or tested package identity differs')
    require(type(report.get('schema')) is int and report['schema'] == 1
            and report.get('version') == builder.VERSION
            and report.get('source_revision') == package_identity['source_revision']
            and report.get('passed') is True and report.get('fixture_payload') is False
            and report.get('input_immutable') is True and report.get('powershell_executed') is True,
            'Installer matrix did not execute successfully on these source/package bytes')
    expected, cases = report.get('expected_cases'), report.get('cases')
    require(isinstance(expected, list) and len(expected) == len(installer.MATRIX_CASES)
            and set(expected) == installer.MATRIX_CASES and isinstance(cases, list)
            and len(cases) == len(installer.MATRIX_CASES)
            and {case.get('name') for case in cases} == installer.MATRIX_CASES
            and all(case.get('passed') is True for case in cases), 'Complete installer matrix is required')
    upgrade = report.get('anr_update', {})
    require(upgrade.get('baseline_product_version') == '2.3.1'
            and upgrade.get('baseline_manifest_sha256') == builder.baseline.MANIFEST_SHA256
            and upgrade.get('baseline_source_revision') == builder.baseline.REVISION
            and upgrade.get('whole_set_verified') is True and upgrade.get('core_changed') is True
            and type(upgrade.get('files')) is int and upgrade['files'] == 32
            and type(upgrade.get('added_runtime_files')) is int and upgrade['added_runtime_files'] == 0
            and builder.same_json(upgrade.get('package_identity'), package_identity),
            'Final installer proof must use the pinned 2.3.1 upgrade baseline')
    commands, logs = report.get('commands', []), receipt.get('logs', [])
    require(commands and isinstance(logs, list) and len(commands) == len(logs)
            and len({row.get('path') for row in logs}) == len(logs), 'Installer log inventory differs')
    command_names = [command.get('name') for command in commands]
    require(all(isinstance(name, str) and name for name in command_names)
            and len(set(command_names)) == len(command_names), 'Installer command names differ')
    for case in cases:
        name = case['name']
        if case.get('applicable') is False:
            require(name.startswith('mixed-') and name != 'mixed-core'
                    and case.get('byte_identical_to_baseline') is True
                    and case.get('previous_release_binary_rejected') is False
                    and name not in command_names, 'Inapplicable installer case differs')
        else:
            require(name in command_names, 'Installer case command is absent: ' + name)
    for command, row in zip(commands, logs):
        name = row.get('path')
        require(isinstance(name, str) and Path(name).name == name and name not in ('', '.', '..')
                and '\\' not in name and command.get('log') == name == command['name'] + '.log',
                'Unsafe installer command log route')
        negative = command['name'].startswith(('missing-', 'tampered-', 'mixed-'))
        require(type(command.get('exit_code')) is int
                and (command['exit_code'] != 0 if negative else command['exit_code'] == 0),
                'Installer command exit evidence differs')
        builder.common.safe_relative(name)
        path = directory / name
        require(path.is_file() and not path.is_symlink() and type(row.get('bytes')) is int
                and row['bytes'] == path.stat().st_size and row.get('sha256') == sha(path),
                'Installer command log differs: ' + name)
    return report, receipt


def finalize(args):
    package, output, evidence = args.package.resolve(), args.out.resolve(), args.installer_evidence.resolve()
    builder.common.assert_new_output(output)
    require(not output.is_relative_to(package) and not output.is_relative_to(builder.ROOT)
            and not output.is_relative_to(evidence), 'Delivery output must be outside all inputs')
    snapshot = builder.frozen_source_snapshot(builder.ROOT)
    builder.verify_package(package, snapshot)
    package_id = builder.package_identity(package, snapshot)
    report, receipt = verify_installer_evidence(evidence, package_id)
    inventory = file_inventory(package)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='release236-delivery-', dir=output.parent) as temporary:
        delivery = Path(temporary) / 'delivery'; delivery.mkdir()
        archive = delivery / (PREFIX + '.zip')
        write_zip(package, archive, inventory)
        verify_zip(archive, inventory)
        require(builder.same_json(builder.package_identity(package, snapshot), package_id),
                'Tested package changed during finalization')
        saved = delivery / 'evidence/installer'; saved.mkdir(parents=True)
        for name in ('results.json', 'receipt.json', *(row['path'] for row in receipt['logs'])):
            shutil.copyfile(evidence / name, saved / name)
        verify_installer_evidence(saved, package_id)
        delivery_receipt = dict(schema=1, version=builder.VERSION, release_build=builder.RELEASE_BUILD,
            archive=dict(path=archive.name, bytes=archive.stat().st_size, sha256=sha(archive)),
            package_identity=package_id, installer_results_sha256=sha(saved / 'results.json'),
            installer_receipt_sha256=sha(saved / 'receipt.json'),
            installer_cases=len(report['cases']), installer_executed=True,
            windows_installer_executed=report.get('windows_executed') is True,
            physical_gpu_executed=False, game_executed=False,
            scope='Exact sealed package bytes, complete PowerShell matrix and independently reopened final ZIP')
        builder.write(delivery / 'delivery-receipt.json', delivery_receipt)
        require(builder.same_json(builder.identity.source_snapshot(builder.ROOT), snapshot),
                'Frozen source changed during finalization')
        builder.common.assert_new_output(output)
        delivery.rename(output)
    print(json.dumps(dict(passed=True, delivery=str(output), **delivery_receipt), ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'installer-evidence', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    finalize(parser.parse_args())


if __name__ == '__main__':
    main()
