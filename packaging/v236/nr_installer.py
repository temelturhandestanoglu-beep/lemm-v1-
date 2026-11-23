#!/usr/bin/env python3
"""Derive one installer-only correction from the immutable e472547 NR candidate."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import NamedTuple
import unicodedata
import zipfile

sys.dont_write_bytecode = True
import nr_companion as companion

ROOT = Path(__file__).resolve().parents[2]
builder = companion.builder
finalizer = companion.finalizer
require, sha, read, write = builder.require, builder.sha, builder.read, builder.write
PREFIX, MANIFEST, CRITICAL = companion.PREFIX, companion.MANIFEST, companion.CRITICAL
BINARY_REVISION = 'e4725475d344b6f0af207fd017bb48e8b6f69158'
BASE_ARCHIVE = dict(path=PREFIX + '.zip', bytes=535334969,
                    sha256='acba79cd0c05316012c3ea13de40151fb109a619970bb87df13e3e76c61d25d3')
BASE_RECEIPT_SHA = 'd2f6932258db47139ff8574c45c10dd22769abedd3d1964d3b044f2e7777039d'
BASE_IDENTITY = dict(source_revision=BINARY_REVISION,
    source_manifest_sha256='3c954108618a88a6bc794c6033478213e0690e82f83d56473551a47772203d14',
    manifest_sha256='57e447303b90d80d1a7dbc1978eb281214f43477b70abf35407806090e72188d',
    critical_sha256='04a60cffbf684d3fbb622ba5cc2a1e4b31dc870d4033e3987b4376f35232274e',
    file_inventory_sha256='5de816771654c09c1dcf90f4a05094304734bd62c62b677b2aa8f1e7d9956ff3',
    files=2330, bytes=899159351)
STANDARD_IDENTITY = dict(source_revision=BINARY_REVISION,
    source_manifest_sha256=BASE_IDENTITY['source_manifest_sha256'],
    manifest_sha256='3e370132622c69e362ea41e8ddeb3e28213d403dea8fc2d382e7cb4e7fdb48e7',
    critical_sha256='a60dab431aa4e345f97e4d5a437f71eb32547de5cece1274fc46a75d92bd84b6',
    file_inventory_sha256='b019a98c1a357c53f839a7ec34bab186a5343a69156a8bd805b73e43b4d15ffe',
    files=2324, bytes=632390292)
LAYER = 'evidence/2.3.6/nr-installer-overlay/'
SOURCE_MANIFEST = LAYER + 'source-manifest.json'
SOURCE_RECORD = LAYER + 'SOURCE.json'
ORIGINAL_RECEIPT = LAYER + 'base-delivery-receipt.json'
DOCUMENT = 'NR-KURULUM-DUZELTMESI.md'
DOCUMENT_SOURCE = 'docs/releases/2.3.6-nr-dahil/' + DOCUMENT
PATCHED = {'installer/h024/transaction.ps1', 'installer/h024/assets.ps1'}
METADATA = {'BUILD-INFO.json', 'installer/h024/payload.json'}
ADDED = {SOURCE_MANIFEST, SOURCE_RECORD, ORIGINAL_RECEIPT, DOCUMENT}


class Layer(NamedTuple):
    items: dict
    original_manifest: dict
    binary_snapshot: dict
    installer_snapshot: dict
    record: dict
    generated: dict


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def installer_snapshot():
    snapshot = builder.frozen_source_snapshot(ROOT)
    require(snapshot['revision'] != BINARY_REVISION and subprocess.run(
        ['git', '-C', str(ROOT), 'merge-base', '--is-ancestor', BINARY_REVISION, snapshot['revision']],
        check=False).returncode == 0, 'Installer source must be a new descendant of the binary source')
    return snapshot


@contextmanager
def open_layer(base_zip, receipt_path):
    import nr_profile_fix

    snapshot = installer_snapshot()
    receipt_raw = receipt_path.read_bytes()
    require(not receipt_path.is_symlink() and digest(receipt_raw) == BASE_RECEIPT_SHA,
            'Pinned binary package receipt differs')
    receipt = json.loads(receipt_raw)
    require(receipt['archive'] == BASE_ARCHIVE and receipt['package_identity'] == BASE_IDENTITY,
            'Pinned binary package archive or identity differs')
    with companion.pinned_zip(base_zip, BASE_ARCHIVE) as archive:
        items, portable = {}, {}
        for entry in archive.infolist():
            companion.check_member(entry)
            path = companion.safe_relative(entry.filename)
            require(path.parts[0] == PREFIX and len(path.parts) > 1, 'Binary archive package root differs')
            name = '/'.join(path.parts[1:])
            require(name not in items, 'Duplicate binary archive member: ' + name)
            items[name] = entry
            for n in range(2, len(path.parts) + 1):
                prefix = '/'.join(path.parts[1:n])
                key = unicodedata.normalize('NFC', prefix).casefold()
                require(portable.setdefault(key, prefix) == prefix, 'Nonportable binary archive member: ' + prefix)
        require(len(items) == BASE_IDENTITY['files']
                and sum(e.file_size for e in items.values()) == BASE_IDENTITY['bytes'], 'Binary archive inventory differs')
        def get(name):
            return archive.read(items[name])

        manifest_bytes = get(MANIFEST)
        require(digest(manifest_bytes) == BASE_IDENTITY['manifest_sha256']
                and digest(get(CRITICAL)) == BASE_IDENTITY['critical_sha256'], 'Pinned binary archive seal differs')
        manifest = json.loads(manifest_bytes)
        rows = {row['path']: row for row in manifest['files']}
        require(len(rows) == len(manifest['files']) and set(items) == set(rows) | companion.INDICES
                and all(items[name].file_size == row['bytes'] for name, row in rows.items())
                and not (set(items) & ADDED), 'Pinned binary archive file manifest differs')
        require(manifest['source_revision'] == BINARY_REVISION and len(manifest['runtime']) == 1182,
                'Pinned runtime route or binary revision differs')
        binary_snapshot = json.loads(get(companion.BASE_SOURCE_MANIFEST))
        require(binary_snapshot['revision'] == BINARY_REVISION
                and builder.identity.snapshot_digest(binary_snapshot) == BASE_IDENTITY['source_manifest_sha256'],
                'Pinned binary source manifest differs')
        require(set(nr_profile_fix.BASE_SHA256) == PATCHED, 'Unexpected installer patch target')
        require(not any(row['source'] in PATCHED | METADATA | ADDED for row in manifest['runtime']),
                'Installer delta would change a runtime source')
        generated = {name: nr_profile_fix.render(name, get(name)) for name in sorted(PATCHED)}
        changed = {name: dict(before_sha256=digest(get(name)), after_sha256=digest(data))
                   for name, data in generated.items()}
        require(all(row['before_sha256'] != row['after_sha256'] for row in changed.values()),
                'Every installer patch target must change')
        installer_source_sha = builder.identity.snapshot_digest(snapshot)
        record = dict(schema=1, binary_source_revision=BINARY_REVISION, installer_source_revision=snapshot['revision'],
                      installer_source_manifest_sha256=installer_source_sha, base_archive=BASE_ARCHIVE,
                      base_package_identity=BASE_IDENTITY, base_delivery_receipt_sha256=BASE_RECEIPT_SHA,
                      base_installer_superseded=True,
                      patched_installers=changed, source_manifest=SOURCE_MANIFEST)
        for path in sorted(METADATA):
            info = json.loads(get(path))
            require(info['binary_source_revision'] == BINARY_REVISION and 'installer_overlay' not in info,
                    'Original installer metadata differs')
            tx = changed['installer/h024/transaction.ps1']
            require(info['installer_user_preservation']['packaged_sha256'] == tx['before_sha256'],
                    'Original installer metadata did not bind the patched transaction')
            info['installer_user_preservation']['packaged_sha256'] = tx['after_sha256']
            info.update(installer_source_revision=snapshot['revision'],
                        installer_source_manifest_sha256=installer_source_sha, installer_overlay=record)
            generated[path] = json_bytes(info)
        document = (ROOT / DOCUMENT_SOURCE).read_bytes()
        require(snapshot['files'].get(DOCUMENT_SOURCE) == digest(document), 'Installer document source differs')
        generated.update({SOURCE_MANIFEST: json_bytes(snapshot), SOURCE_RECORD: json_bytes(record),
                          ORIGINAL_RECEIPT: receipt_raw, DOCUMENT: document})
        yield archive, Layer(items, manifest, binary_snapshot, snapshot, record, generated)


def verify_tree(package, layer):
    require(package.is_dir() and not package.is_symlink(), 'Derived package directory missing or linked')
    manifest = builder.legacy.verify_seal(package)
    old = layer.original_manifest
    require(builder.same_json({k: v for k, v in manifest.items() if k != 'files'},
                              dict({k: v for k, v in old.items() if k != 'files'}, installer_overlay=layer.record)),
            'Derived manifest changed the original runtime routes or provenance')
    files = {row['path']: row for row in manifest['files']}
    original = {row['path']: row for row in old['files']}
    require(set(files) == set(original) | ADDED and set(layer.generated) == PATCHED | METADATA | ADDED,
            'Installer layer file allowlist differs')
    for name in set(original) - PATCHED - METADATA:
        require(builder.same_json(files[name], original[name]), 'Pinned binary candidate file changed: ' + name)
    for name, data in layer.generated.items():
        require((package / name).read_bytes() == data, 'Generated installer layer bytes differ: ' + name)
    return builder.package_identity(package, layer.binary_snapshot)


def verify_package(package: Path, base_zip: Path, base_receipt: Path) -> dict:
    with open_layer(base_zip, base_receipt) as (_, layer):
        return verify_tree(package, layer)


def assemble(args):
    output = companion.output_path(args.out)
    with open_layer(args.base_zip, args.base_receipt) as (archive, layer):
        with tempfile.TemporaryDirectory(prefix='nr-installer-', dir=output.parent) as temporary:
            tree = Path(temporary) / PREFIX
            for name, row in layer.items.items():
                companion.extract(archive, row, tree / name)
            require(builder.same_json(builder.package_identity(tree, layer.binary_snapshot), BASE_IDENTITY),
                    'Extracted binary candidate differs from original delivery')
            for name, data in layer.generated.items():
                path = tree / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            builder.legacy.seal(tree, dict(layer.original_manifest, installer_overlay=layer.record))
            identity = verify_tree(tree, layer)
            require(builder.same_json(installer_snapshot(), layer.installer_snapshot), 'Installer source changed during assembly')
            companion.assert_new_output(output)
            tree.rename(output)
    return dict(package=str(output), package_identity=identity, installer_source_revision=layer.installer_snapshot['revision'])


def save_matrix(source, target, identity, layer):
    report, receipt = finalizer.verify_installer_evidence(source, identity)
    require(report['anr_update']['installer_source_revision'] == layer.installer_snapshot['revision']
            and report['anr_update']['installer_source_manifest_sha256'] == layer.record['installer_source_manifest_sha256'],
            'Full installer matrix tested a different installer source')
    target.mkdir()
    for name in ('results.json', 'receipt.json', *(row['path'] for row in receipt['logs'])):
        shutil.copyfile(source / name, target / name)
    finalizer.verify_installer_evidence(target, identity)
    return dict(cases=len(report['cases']), commands=len(report['commands']), results_sha256=sha(target / 'results.json'),
                receipt_sha256=sha(target / 'receipt.json'), windows_executed=report['windows_executed'])


def save_x64(source, target, identity, layer):
    from test_nr_daniel_install import PROFILE, parse_ini

    base = companion.BaseRelease({}, STANDARD_IDENTITY, {}, layer.binary_snapshot)
    report = companion.save_installer_evidence(source / 'results.json', target, identity, base)
    proof_path = source / 'daniel-selection.json'
    require(not proof_path.is_symlink(), 'x64 selection proof is linked')
    proof_raw = proof_path.read_bytes()
    proof = json.loads(proof_raw)
    require(proof['passed'] is True and proof['powershell_executed'] is True and proof['exact_byte_protection'] is True
            and proof['installer_source_revision'] == layer.installer_snapshot['revision']
            and proof['binary_source_revision'] == BINARY_REVISION
            and proof['fixture_sha256'] == layer.installer_snapshot['files']['packaging/v236/test_nr_daniel_install.py']
            and proof['results_sha256'] == sha(target / 'results.json') and proof['package_identity'] == identity,
            'x64 active Daniel evidence differs')
    profiles = proof['configured_profiles']
    require(len(profiles) == 2 and {row['scenario'] for row in profiles} == {'fresh', 'same-version'},
            'x64 active Daniel fixture did not exercise both scenarios')
    for row in profiles:
        name = 'configured-' + row['scenario'] + '.ini'
        path = source / name
        data = path.read_bytes()
        parsed = parse_ini(data)
        require(not path.is_symlink() and digest(data) == row['protected_ini_sha256'] and row['profile'] == PROFILE
                and all(parsed.get(section, {}).get(key) == value for section, values in PROFILE.items()
                        for key, value in values.items()), 'x64 configured active Daniel profile differs')
        (target / name).write_bytes(data)
    (target / proof_path.name).write_bytes(proof_raw)
    return dict(commands=len(report['commands']), results_sha256=sha(target / 'results.json'),
                proof_sha256=sha(target / 'daniel-selection.json'), windows_executed=report['windows_executed'],
                upgrade_package_identity=report['upgrade_package_identity'])


def save_x86(source, target, identity, layer):
    from test_nr_daniel_install import PROFILE, parse_ini

    proof_path = source / 'results.json'
    require(not proof_path.is_symlink(), 'x86 migration proof is linked')
    proof_raw = proof_path.read_bytes()
    proof = json.loads(proof_raw)
    previous = proof['previous_package_identity']
    require(proof['passed'] is True and proof['scope'] == 'full-migration' and proof['frozen_source'] == BINARY_REVISION
            and proof['current_package_identity'] == identity
            and proof['installer_source_revision'] == layer.installer_snapshot['revision']
            and proof['fixture_sha256'] == layer.installer_snapshot['files']['packaging/v236/test_nr_daniel_x86.py']
            and proof['profile_fixture_sha256'] == layer.installer_snapshot['files']['packaging/v236/test_nr_daniel_install.py']
            and previous['file_inventory_sha256'] == companion.PREVIOUS_COMPANION_TREE_SHA
            and previous['source_revision'] == companion.BASE_IDENTITY['source_revision'], 'x86 migration input differs')
    old, new = previous['critical_sha256'], identity['critical_sha256']
    phases = proof['phases']
    expected = [('install-previous', old), ('update', new), ('rollback', old), ('reapply', new), ('uninstall', None)]
    require([(row['phase'], row.get('seal')) for row in phases] == expected
            and [row['status'] for row in phases] == ['installed'] * 4 + ['uninstalled'],
            'x86 installer phases or seals differ')
    target.mkdir()
    for row in phases:
        name = row['phase'] + '.log'
        path = source / name
        data = path.read_bytes()
        require(type(row['exit_code']) is int and row['exit_code'] == 0 and row['log'] == name
                and not path.is_symlink() and digest(data) == row['log_sha256'], 'x86 installer log differs: ' + name)
        (target / name).write_bytes(data)
    config = 'OptiScaler64/OptiScaler.ini'
    configured = source / 'configured-daniel.ini'
    data = configured.read_bytes()
    parsed = parse_ini(data)
    require(not configured.is_symlink() and digest(data) == proof['configured_ini_sha256']
            and all(parsed.get(section, {}).get(key) == value for section, values in PROFILE.items()
                    for key, value in values.items())
            and all(row['protected_sha256'].get(config) == proof['configured_ini_sha256']
                    for row in phases[1:]), 'x86 active Daniel configuration was not protected during migration')
    (target / configured.name).write_bytes(data)
    (target / proof_path.name).write_bytes(proof_raw)
    return dict(commands=len(phases), results_sha256=sha(target / 'results.json'), windows_executed=proof['windows_executed'])


def finalize(args):
    output = companion.output_path(args.out, args.package, args.installer_evidence, args.x64_evidence, args.x86_evidence)
    with open_layer(args.base_zip, args.base_receipt) as (_, layer):
        identity = verify_tree(args.package, layer)
        inventory = finalizer.file_inventory(args.package)
        with tempfile.TemporaryDirectory(prefix='nr-installer-delivery-', dir=output.parent) as temporary:
            stage = Path(temporary) / 'delivery'
            stage.mkdir()
            evidence = dict(full=save_matrix(args.installer_evidence, stage / 'installer-evidence', identity, layer),
                            daniel_x64=save_x64(args.x64_evidence, stage / 'x64-evidence', identity, layer),
                            daniel_x86=save_x86(args.x86_evidence, stage / 'x86-evidence', identity, layer))
            archive = stage / (PREFIX + '.zip')
            companion.write_archive(args.package, archive, inventory)
            finalizer.verify_zip(archive, inventory)
            require(finalizer.file_inventory(args.package) == inventory
                    and builder.same_json(verify_tree(args.package, layer), identity)
                    and builder.same_json(installer_snapshot(), layer.installer_snapshot),
                    'Tested package or installer source changed while writing ZIP')
            record = dict(schema=1, edition=PREFIX, version=builder.VERSION, binary_source_revision=BINARY_REVISION,
                          installer_source_revision=layer.installer_snapshot['revision'],
                          installer_source_manifest_sha256=layer.record['installer_source_manifest_sha256'],
                          archive=dict(path=archive.name, bytes=archive.stat().st_size, sha256=sha(archive)),
                          package_identity=identity, installer_overlay=layer.record,
                          model=companion.asset_record(), installer_evidence=evidence,
                          upgrade_package_identity=evidence['daniel_x64']['upgrade_package_identity'],
                          powershell_executed=True, physical_gpu_executed=False, game_executed=False)
            write(stage / 'delivery-receipt.json', record)
            companion.assert_new_output(output)
            stage.rename(output)
    return dict(delivery=str(output), **record)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action, options in {'assemble': ('out',), 'verify': ('package',),
            'finalize': ('package', 'installer-evidence', 'x64-evidence', 'x86-evidence', 'out')}.items():
        command = sub.add_parser(action)
        for name in ('base-zip', 'base-receipt', *options):
            command.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == 'verify':
            identity = verify_package(args.package, args.base_zip, args.base_receipt)
            result = dict(package=str(args.package), package_identity=identity)
        else:
            result = (assemble if args.action == 'assemble' else finalize)(args)
    except (KeyError, OSError, RuntimeError, TypeError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, 'NR installer release: ' + str(error) + '\n')
    print(json.dumps(dict(passed=True, **result), ensure_ascii=False))


if __name__ == '__main__':
    main()
