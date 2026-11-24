#!/usr/bin/env python3
"""Assemble, verify and deliver the private 2.3.6 NVIDIA NR companion edition."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import NamedTuple
import unicodedata
import zipfile


if __name__ == '__main__':
    sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXTRAS = 'Ekler/NeuralHub-NR/'
BASE_METADATA = EXTRAS + 'BUILD-INFO-original.json'
PROVENANCE = EXTRAS + 'SOURCE.json'

if 'finalizer' not in globals():
    spec = importlib.util.spec_from_file_location('release236_companion_finalizer', HERE / 'finalize.py')
    finalizer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(finalizer)
builder = finalizer.builder
DOCS = ROOT / getattr(builder.release, 'COMPANION_DOCS', 'docs/releases/2.3.6-nr-dahil')
PREFIX = f'Lemmylevni-{builder.VERSION}-NR-Dahil'
finalizer.PREFIX = PREFIX
require, sha, read, write = builder.require, builder.sha, builder.read, builder.write
safe_relative, assert_new_output = builder.common.safe_relative, builder.common.assert_new_output
MANIFEST, CRITICAL = builder.baseline.MANIFEST, builder.baseline.CRITICAL
INDICES = {MANIFEST, CRITICAL}
DOCUMENTS = {**builder.DOCUMENTS, EXTRAS + 'OKU.md': 'NR-OKU.md'}

BASE_PREFIX = 'Lemmylevni-2.3.6-final'
BASE_ARCHIVE = dict(path=BASE_PREFIX + '.zip', bytes=348521846,
    sha256='1739056de3f350c46550c52373bbd6aa9b8201d068e2926863778b46eaacdd44')
BASE_IDENTITY = dict(source_revision='76d3e8527a10703d212be4643746a12925d6f2f2',
    source_manifest_sha256='31648d9702fe8e783a9ce74c8770d32e8f1c9b5f4e2ad6359d77f419e1bc81d4',
    manifest_sha256='88b5973f3c75218670f5cb299b3d22ba6d5e47a25c79674d2e7094ca382ea20b',
    critical_sha256='a06f964e1cd66eb6a96f0aea17225a3a3142f8aebb5d7257d79e40b005d0377d',
    file_inventory_sha256='88169168f8d8838484af93ceb0c2158c72e5092747733cdc7b262bd09917282c',
    files=2324, bytes=632381917)
BASE_TESTS = dict(installer_cases=34,
    installer_results_sha256='4ba46fbf91b44f09911f02fac2997470412dd18807b5b44e00f27c2526afa15b',
    installer_receipt_sha256='865b972b6b575a70df783fdae5b91a6d6dda84101fcb36caf2d9829446126105',
    scope='Original package only')
BASE_SOURCE_MANIFEST = f'evidence/{builder.VERSION}/source-manifest.json'
PREVIOUS_COMPANION_REVISION = '6154419193d10708c8a48bd9b68c601a164837ce'
PREVIOUS_COMPANION_TREE_SHA = 'fd0b6d0c233efc85e1cd22b9bd59ea9530958b848a755b36ddfee3e2a39f988c'
MAX_ARCHIVE_BYTES = 512 * 1024 * 1024


class BaseRelease(NamedTuple):
    archive: dict
    identity: dict
    tests: dict
    snapshot: dict | None = None

NVIDIA_URL = 'https://github.com/NVIDIAGameWorks/rtx-remix/releases/download/remix-1.6.1/'
NVIDIA_ARCHIVE = dict(asset_id=663726280, path='rtx-remix-for-x64-games-release-remix-1.6.1.zip',
    bytes=557087446, sha256='7dd1d44492a609050e44b0e3581cec31135d1ed88b4a91123b4faae91955716a')
NVIDIA_INVENTORY = dict(asset_id=663728996, path='rtx-remix-for-x64-games-release-remix-1.6.1-crc.txt',
    bytes=12489, sha256='a6511078f8744951c8c03c4120182ab0f76c5e8c42e4dcc04944beac34382350')
MODEL = 'nvngx_dlssnr.dll'
ASSETS = {
    MODEL: dict(bytes=266424944, sha256='2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f'),
    'LICENSE.txt': dict(bytes=1147, sha256='374cf90c1e4f2b42451ecd6c0884e1253bd9aa980dcec732b717e4d872220a25'),
    'ThirdPartyLicenses-dxvk.txt': dict(bytes=145918,
        sha256='e1585c4a265b0d78f33e0c6d1fcd6d3ea5c9c2ca7737568572110c316cd2c909'),
}
MODEL_EXPORTS = 'cb725880e5f827713fbf5132b1e5c09b1c910ac6d21acffc839e6b440fdc1ca5'
INSTALLER_CHECKS = {'package_verify', 'fresh', 'same_version_update', 'rollback', 'repair',
                    'uninstall', 'companion_absent_from_game', 'protected_user_files_unchanged'}


def asset_record():
    return dict(path=EXTRAS + MODEL, version='310.9.16.0', architecture='x64', **ASSETS[MODEL],
        role='NVIDIA DLSSNR model import source', provenance=PROVENANCE,
        bundled=True, auto_install=False, import_required=True, physical_gpu_verified=False)


def release_documents(base):
    documents = {}
    for name in sorted(set(DOCUMENTS.values())):
        path = (DOCS / name).relative_to(ROOT).as_posix()
        if base.snapshot is None:
            # The legacy build did not contain the loader fix described by the latest docs.
            documents[path] = subprocess.check_output(
                ['git', '-C', str(ROOT), 'show', PREVIOUS_COMPANION_REVISION + ':' + path])
        else:
            documents[path] = (ROOT / path).read_bytes()
            require(base.snapshot['files'].get(path) == hashlib.sha256(documents[path]).hexdigest(),
                    'Companion document differs from the frozen binary source: ' + path)
    return documents


def provenance(base, documents):
    return dict(schema=1, edition=PREFIX, distribution='private', model=asset_record(),
        original=dict(archive=base.archive, package_identity=base.identity, test_evidence=base.tests,
                      build_info=BASE_METADATA),
        nvidia=dict(release='RTX Remix 1.6.1 x64',
                    archive=dict(**NVIDIA_ARCHIVE, url=NVIDIA_URL + NVIDIA_ARCHIVE['path']),
                    inventory=dict(**NVIDIA_INVENTORY, url=NVIDIA_URL + NVIDIA_INVENTORY['path']),
                    assets=ASSETS, inventory_model_path='runtime/' + MODEL, crc32='820ff100',
                    authenticode=dict(publisher='NVIDIA Corporation', timestamp_utc='2026-09-25T06:45:19Z',
                        signed_image_sha256='aceea45c8c9efd8b13ded6d442b0084d84e9bfff94e4f9a8187818142e435b0a')),
        recipe=dict(path='packaging/v236/nr_companion.py', sha256=sha(Path(__file__))),
        documents={path: hashlib.sha256(data).hexdigest() for path, data in documents.items()})


def file_matches(path, identity):
    return (path.is_file() and not path.is_symlink() and path.stat().st_size == identity['bytes']
            and sha(path) == identity['sha256'])


@contextmanager
def pinned_zip(path, identity):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == identity['bytes'],
            'Pinned archive missing or wrong size: ' + str(path))
    with path.open('rb') as data:
        require(hashlib.file_digest(data, 'sha256').hexdigest() == identity['sha256'],
                'Pinned archive SHA-256 differs: ' + str(path))
        with zipfile.ZipFile(data) as archive:
            yield archive


def check_member(entry):
    require(not entry.is_dir() and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
            and not entry.flag_bits & 1, 'ZIP member is not a regular unencrypted file: ' + entry.filename)


def base_release(receipt_path):
    if receipt_path is None:
        return BaseRelease(BASE_ARCHIVE, BASE_IDENTITY, BASE_TESTS)

    require(receipt_path.is_file() and not receipt_path.is_symlink(), 'Base delivery receipt missing or linked')
    raw = receipt_path.read_bytes()
    receipt = json.loads(raw)
    require(type(receipt.get('schema')) is int and receipt['schema'] == 1
            and receipt.get('version') == builder.VERSION and receipt.get('release_build') == builder.RELEASE_BUILD
            and receipt.get('installer_executed') is True and receipt.get('physical_gpu_executed') is False
            and receipt.get('game_executed') is False, 'Base delivery receipt contract differs')
    archive, identity = receipt['archive'], receipt['package_identity']
    snapshot = builder.frozen_source_snapshot(ROOT)
    require(archive['path'] == BASE_ARCHIVE['path'] and type(archive['bytes']) is int and archive['bytes'] > 0
            and identity['source_revision'] == snapshot['revision']
            and identity['source_manifest_sha256'] == builder.identity.snapshot_digest(snapshot),
            'Base delivery receipt source or archive differs')
    directory = receipt_path.parent / 'evidence/installer'
    report, _ = finalizer.verify_installer_evidence(directory, identity)
    tests = dict(installer_cases=len(report['cases']), installer_results_sha256=sha(directory / 'results.json'),
                 installer_receipt_sha256=sha(directory / 'receipt.json'))
    require(all(builder.same_json(receipt.get(key), value) for key, value in tests.items())
            and receipt.get('windows_installer_executed') is (report.get('windows_executed') is True),
            'Base delivery receipt and installer evidence differ')
    return BaseRelease(archive, identity, dict(**tests, scope='Standard package only',
                       delivery_receipt_sha256=hashlib.sha256(raw).hexdigest()), snapshot)


def read_base(archive, base):
    members = {}
    portable = {}
    for entry in archive.infolist():
        check_member(entry)
        path = safe_relative(entry.filename)
        require(len(path.parts) > 1 and path.parts[0] == BASE_PREFIX, 'Unexpected original archive root')
        relative = '/'.join(path.parts[1:])
        require(relative not in members, 'Duplicate original package member: ' + relative)
        members[relative] = entry
        for index in range(2, len(path.parts) + 1):
            prefix = '/'.join(path.parts[1:index])
            key = unicodedata.normalize('NFC', prefix).casefold()
            require(portable.setdefault(key, prefix) == prefix, 'Nonportable original path collision: ' + prefix)
    require(len(members) == base.identity['files']
            and sum(e.file_size for e in members.values()) == base.identity['bytes'], 'Original inventory differs')
    for name, field in ((MANIFEST, 'manifest_sha256'), (CRITICAL, 'critical_sha256')):
        require(hashlib.sha256(archive.read(members[name])).hexdigest() == base.identity[field],
                'Original seal identity differs: ' + name)
    manifest = json.loads(archive.read(members[MANIFEST]))
    rows = {row['path']: row for row in manifest['files']}
    require(set(rows) | INDICES == set(members) and len(rows) == len(manifest['files'])
            and all(row['bytes'] == members[name].file_size for name, row in rows.items()),
            'Original manifest and ZIP inventory differ')
    old_info = archive.read(members['BUILD-INFO.json'])
    snapshot = json.loads(archive.read(members[BASE_SOURCE_MANIFEST]))
    revision = base.identity['source_revision']
    require(snapshot['revision'] == manifest['source_revision'] == json.loads(old_info)['binary_source_revision']
            == revision and builder.identity.snapshot_digest(snapshot) == base.identity['source_manifest_sha256'],
            'Original binary source differs')
    if base.snapshot is not None:
        require(builder.same_json(snapshot, base.snapshot), 'Original source snapshot differs')
    return members, manifest, rows, old_info, snapshot


def extract(archive, entry, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with archive.open(entry) as source, target.open('xb') as sink:
        shutil.copyfileobj(source, sink, 1 << 20)
    require(target.stat().st_size == entry.file_size, 'Extracted member size differs: ' + entry.filename)


def stage_assets(official, tree):
    require(file_matches(official / 'remix-1.6.1-x64-crc.txt', NVIDIA_INVENTORY), 'NVIDIA inventory identity differs')
    with pinned_zip(official / NVIDIA_ARCHIVE['path'], NVIDIA_ARCHIVE) as archive:
        entries = [e for e in archive.infolist() if e.filename in ASSETS]
        require(len(entries) == len(ASSETS) and {e.filename for e in entries} == set(ASSETS),
                'NVIDIA model or original notice missing or duplicated')
        for entry in entries:
            check_member(entry)
            target = tree / EXTRAS / entry.filename
            extract(archive, entry, target)
            require(file_matches(target, ASSETS[entry.filename]), 'NVIDIA asset identity differs: ' + entry.filename)


def companion_info(old_info):
    info = json.loads(old_info)
    require(info['model_weights_included'] is False and 'nr_companion' not in info,
            'Unexpected original model metadata')
    info.update(model_weights_included=True, nr_companion=asset_record())
    return info


def verify_tree(tree, original, base, documents):
    require(tree.is_dir() and not tree.is_symlink(), 'Package directory is missing or linked')
    _, old_manifest, old_rows, old_info, snapshot = original
    manifest = builder.legacy.verify_seal(tree)
    rows = {row['path']: row for row in manifest['files']}
    manifest_metadata = {key: value for key, value in manifest.items() if key != 'files'}
    original_metadata = {key: value for key, value in old_manifest.items() if key != 'files'}
    require(builder.same_json(manifest_metadata, dict(**original_metadata, nr_companion=asset_record())),
            'Package manifest metadata or runtime routes changed')
    added = {EXTRAS + name for name in ASSETS} | {PROVENANCE, BASE_METADATA, EXTRAS + 'OKU.md'}
    require(not (set(old_rows) & added) and set(rows) == set(old_rows) | added,
            'Companion file additions differ from the allowlist')
    mutable = set(DOCUMENTS) | {'BUILD-INFO.json'}
    for name in set(old_rows) - mutable:
        require(builder.same_json(rows[name], old_rows[name]), 'Original package file changed: ' + name)
    for name, source in DOCUMENTS.items():
        path = (DOCS / source).relative_to(ROOT).as_posix()
        require(rows[name]['sha256'] == hashlib.sha256(documents[path]).hexdigest(),
                'Companion release document differs: ' + name)
    for name, expected in ASSETS.items():
        actual = rows[EXTRAS + name]
        require(all(actual[key] == value for key, value in expected.items()), 'NVIDIA asset identity differs: ' + name)
    model = rows[EXTRAS + MODEL]
    require(model['architecture'] == 'x64' and model['exports_sha256'] == MODEL_EXPORTS,
            'NVIDIA model executable identity differs')
    require((tree / BASE_METADATA).read_bytes() == old_info
            and builder.same_json(read(tree / 'BUILD-INFO.json'), companion_info(old_info))
            and builder.same_json(read(tree / PROVENANCE), provenance(base, documents)), 'Companion provenance differs')
    return builder.package_identity(tree, snapshot)


def output_path(path, *inputs):
    path = path.absolute()
    assert_new_output(path)
    path = path.resolve()
    require(not path.is_relative_to(ROOT) and not any(path.is_relative_to(p.resolve()) for p in inputs),
            'Output must be outside the source tree and inputs')
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def extract_base(archive, original, tree, base):
    for name, entry in original[0].items():
        extract(archive, entry, tree / name)
    if base.snapshot is not None:
        builder.verify_package(tree, base.snapshot)
        require(builder.same_json(builder.package_identity(tree, base.snapshot), base.identity),
                'Standard base package bytes differ from its delivery receipt')


def assemble(args, base, documents):
    output = output_path(args.out, args.official_dir)
    with pinned_zip(args.base_zip, base.archive) as archive:
        original = read_base(archive, base)
        _, original_manifest, _, old_info, _ = original
        with tempfile.TemporaryDirectory(prefix='nr-companion-', dir=output.parent) as temporary:
            tree = Path(temporary) / PREFIX
            extract_base(archive, original, tree, base)
            stage_assets(args.official_dir, tree)
            for name, source in DOCUMENTS.items():
                (tree / name).write_bytes(documents[(DOCS / source).relative_to(ROOT).as_posix()])
            (tree / BASE_METADATA).write_bytes(old_info)
            write(tree / 'BUILD-INFO.json', companion_info(old_info))
            write(tree / PROVENANCE, provenance(base, documents))
            builder.legacy.seal(tree, dict(**original_manifest, nr_companion=asset_record()))
            package_id = verify_tree(tree, original, base, documents)
            assert_new_output(output)
            tree.rename(output)
    return dict(package=str(output), package_identity=package_id)


def verify(args, base, documents):
    with pinned_zip(args.base_zip, base.archive) as archive:
        original = read_base(archive, base)
        if base.snapshot is not None:
            with tempfile.TemporaryDirectory(prefix='nr-companion-base-') as temporary:
                extract_base(archive, original, Path(temporary) / BASE_PREFIX, base)
        package_id = verify_tree(args.package, original, base, documents)
    return dict(package=str(args.package), package_identity=package_id)


def save_installer_evidence(evidence, output, package_id, base):
    require(evidence.is_file() and not evidence.is_symlink(), 'Installer evidence missing or linked')
    raw_result = evidence.read_bytes()
    result = json.loads(raw_result)
    require(result.get('passed') is True and result.get('powershell_executed') is True
            and builder.same_json(result.get('package_identity'), package_id)
            and builder.same_json(result.get('original_package_identity'), base.identity)
            and result.get('source_revision') == base.identity['source_revision']
            and result.get('model_sha256') == ASSETS[MODEL]['sha256']
            and all(result.get('checks', {}).get(name) is True for name in INSTALLER_CHECKS),
            'Installer evidence does not cover the companion package')
    previous = result.get('upgrade_package_identity', base.identity)
    if base.snapshot is not None:
        require(previous.get('file_inventory_sha256') == PREVIOUS_COMPANION_TREE_SHA
                and previous.get('source_revision') == BASE_IDENTITY['source_revision'],
                'Installer evidence did not migrate the previously delivered NR companion')
    else:
        require(builder.same_json(previous, base.identity), 'Legacy installer upgrade input differs')
    old, new = previous['critical_sha256'], package_id['critical_sha256']
    phases = {
        'fresh': [('install', new), ('repair', new), ('uninstall', None)],
        'same-version': [('base-install', old), ('full-package-update', new), ('rollback', old),
                         ('reapply', new), ('uninstall', None)],
    }
    require(set(result.get('scenarios', {})) == set(phases), 'Installer lifecycle scenarios differ')
    names = {'package-verify'}
    for scenario, expected in phases.items():
        rows = result['scenarios'][scenario]
        require([(row['phase'], row['seal']) for row in rows] == expected
                and all(row['status'] == ('uninstalled' if seal is None else 'installed')
                        for row, (_, seal) in zip(rows, expected)), 'Installer lifecycle seals differ: ' + scenario)
        names.update(scenario + '-' + phase for phase, _ in expected)
    logs = result.get('logs', [])
    commands = result.get('commands', [])
    require(len(logs) == len(commands) == len(names) and {row['name'] for row in commands} == names
            and {row['path'] for row in logs} == {row['log'] for row in commands}
            and all(row['log'] == row['name'] + '.log' and type(row.get('exit_code')) is int
                    and row['exit_code'] == 0 for row in commands),
            'Installer evidence command or log inventory differs')
    seen = set()
    output.mkdir()
    for log in logs:
        name = log['path']
        require(len(safe_relative(name).parts) == 1 and name.endswith('.log') and name.casefold() not in seen,
                'Installer evidence log path is invalid or duplicated')
        source = evidence.parent / name
        require(file_matches(source, log), 'Installer evidence log differs: ' + name)
        shutil.copyfile(source, output / name)
        require(file_matches(output / name, log), 'Copied installer evidence log differs: ' + name)
        seen.add(name.casefold())
    (output / 'results.json').write_bytes(raw_result)
    return result


def write_archive(tree, archive, inventory):
    with zipfile.ZipFile(archive, 'x') as stream:
        for name in sorted(inventory):
            path = tree / safe_relative(name)
            require(path.is_file() and not path.is_symlink(), 'Package ZIP input missing or linked')
            entry = zipfile.ZipInfo(PREFIX + '/' + name, finalizer.ZIP_TIME)
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry._compresslevel = 9
            with path.open('rb') as source, stream.open(entry, 'w', force_zip64=True) as target:
                shutil.copyfileobj(source, target, 1 << 20)
    if builder.VERSION == '2.3.6':
        require(archive.stat().st_size <= MAX_ARCHIVE_BYTES, 'Companion archive exceeds 512 MiB')


def finalize(args, base, documents):
    output = output_path(args.out, args.package, args.installer_evidence.parent)
    package_id = verify(args, base, documents)['package_identity']
    inventory = finalizer.file_inventory(args.package)
    with tempfile.TemporaryDirectory(prefix='nr-companion-delivery-', dir=output.parent) as temporary:
        delivery = Path(temporary) / 'delivery'
        delivery.mkdir()
        installer = save_installer_evidence(args.installer_evidence, delivery / 'installer-evidence', package_id, base)
        archive = delivery / (PREFIX + '.zip')
        write_archive(args.package, archive, inventory)
        finalizer.verify_zip(archive, inventory)
        snapshot = base.snapshot or read(args.package / BASE_SOURCE_MANIFEST)
        require(finalizer.file_inventory(args.package) == inventory
                and builder.same_json(builder.package_identity(args.package, snapshot), package_id),
                'Package changed during delivery')
        source = provenance(base, documents)
        receipt = dict(schema=1, edition=PREFIX, version=builder.VERSION, binary_source_revision=base.identity['source_revision'],
            archive=dict(path=archive.name, bytes=archive.stat().st_size, sha256=sha(archive)), package_identity=package_id,
            original_archive=base.archive, model=asset_record(), authenticode=source['nvidia']['authenticode'],
            recipe=source['recipe'], documents=source['documents'],
            installer_results_sha256=sha(delivery / 'installer-evidence/results.json'),
            installer_checks=installer['checks'], powershell_executed=True,
            windows_installer_executed=installer.get('windows_executed') is True,
            physical_gpu_executed=False, game_executed=False)
        if base.snapshot is not None:
            require(builder.same_json(builder.frozen_source_snapshot(ROOT), base.snapshot),
                    'Source changed during companion delivery')
            receipt.update(upgrade_package_identity=installer['upgrade_package_identity'],
                           standard_delivery_receipt_sha256=base.tests['delivery_receipt_sha256'])
        write(delivery / 'delivery-receipt.json', receipt)
        assert_new_output(output)
        delivery.rename(output)
    return dict(delivery=str(output), **receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    options = {
        assemble: ('base-zip', 'official-dir', 'out'), verify: ('base-zip', 'package'),
        finalize: ('base-zip', 'package', 'installer-evidence', 'out'),
    }
    for action, names in options.items():
        command = commands.add_parser(action.__name__)
        for name in names:
            command.add_argument('--' + name, type=Path, required=True)
        command.add_argument('--base-receipt', type=Path, help='Exact current standard delivery receipt and its sibling evidence')
        command.set_defaults(action=action)
    args = parser.parse_args()
    try:
        base = base_release(args.base_receipt)
        result = args.action(args, base, release_documents(base))
    except (KeyError, OSError, RuntimeError, subprocess.CalledProcessError, TypeError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, 'NR companion: ' + str(error) + '\n')
    print(json.dumps(dict(passed=True, **result), ensure_ascii=False))


if __name__ == '__main__':
    main()
