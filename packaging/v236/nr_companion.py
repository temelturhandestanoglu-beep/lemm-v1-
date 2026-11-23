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
import sys
import tempfile
import unicodedata
import zipfile


if __name__ == '__main__':
    sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOCS = ROOT / 'docs/releases/2.3.6-nr-dahil'
PREFIX = 'Lemmylevni-2.3.6-NR-Dahil'
EXTRAS = 'Ekler/NeuralHub-NR/'
BASE_METADATA = EXTRAS + 'BUILD-INFO-original.json'
PROVENANCE = EXTRAS + 'SOURCE.json'

spec = importlib.util.spec_from_file_location('release236_companion_finalizer', HERE / 'finalize.py')
finalizer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(finalizer)
finalizer.PREFIX = PREFIX
builder = finalizer.builder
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
BASE_SOURCE_MANIFEST = 'evidence/2.3.6/source-manifest.json'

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


def provenance():
    documents = {str(path.relative_to(ROOT)): sha(path)
                 for path in (DOCS / name for name in sorted(set(DOCUMENTS.values())))}
    return dict(schema=1, edition=PREFIX, distribution='private', model=asset_record(),
        original=dict(archive=BASE_ARCHIVE, package_identity=BASE_IDENTITY, test_evidence=BASE_TESTS,
                      build_info=BASE_METADATA),
        nvidia=dict(release='RTX Remix 1.6.1 x64',
                    archive=dict(**NVIDIA_ARCHIVE, url=NVIDIA_URL + NVIDIA_ARCHIVE['path']),
                    inventory=dict(**NVIDIA_INVENTORY, url=NVIDIA_URL + NVIDIA_INVENTORY['path']),
                    assets=ASSETS, inventory_model_path='runtime/' + MODEL, crc32='820ff100',
                    authenticode=dict(publisher='NVIDIA Corporation', timestamp_utc='2026-09-25T06:45:19Z',
                        signed_image_sha256='aceea45c8c9efd8b13ded6d442b0084d84e9bfff94e4f9a8187818142e435b0a')),
        recipe=dict(path='packaging/v236/nr_companion.py', sha256=sha(Path(__file__))), documents=documents)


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


def read_base(archive):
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
    require(len(members) == BASE_IDENTITY['files']
            and sum(e.file_size for e in members.values()) == BASE_IDENTITY['bytes'], 'Original inventory differs')
    for name, field in ((MANIFEST, 'manifest_sha256'), (CRITICAL, 'critical_sha256')):
        require(hashlib.sha256(archive.read(members[name])).hexdigest() == BASE_IDENTITY[field],
                'Original seal identity differs: ' + name)
    manifest = json.loads(archive.read(members[MANIFEST]))
    rows = {row['path']: row for row in manifest['files']}
    require(set(rows) | INDICES == set(members) and len(rows) == len(manifest['files'])
            and all(row['bytes'] == members[name].file_size for name, row in rows.items()),
            'Original manifest and ZIP inventory differ')
    old_info = archive.read(members['BUILD-INFO.json'])
    snapshot = json.loads(archive.read(members[BASE_SOURCE_MANIFEST]))
    revision = BASE_IDENTITY['source_revision']
    require(snapshot['revision'] == manifest['source_revision'] == json.loads(old_info)['binary_source_revision']
            == revision and builder.identity.snapshot_digest(snapshot) == BASE_IDENTITY['source_manifest_sha256'],
            'Original binary source differs')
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


def verify_tree(tree, original):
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
        require(rows[name]['sha256'] == sha(DOCS / source), 'Companion release document differs: ' + name)
    for name, expected in ASSETS.items():
        actual = rows[EXTRAS + name]
        require(all(actual[key] == value for key, value in expected.items()), 'NVIDIA asset identity differs: ' + name)
    model = rows[EXTRAS + MODEL]
    require(model['architecture'] == 'x64' and model['exports_sha256'] == MODEL_EXPORTS,
            'NVIDIA model executable identity differs')
    require((tree / BASE_METADATA).read_bytes() == old_info
            and builder.same_json(read(tree / 'BUILD-INFO.json'), companion_info(old_info))
            and builder.same_json(read(tree / PROVENANCE), provenance()), 'Companion provenance differs')
    return builder.package_identity(tree, snapshot)


def output_path(path, *inputs):
    path = path.absolute()
    assert_new_output(path)
    path = path.resolve()
    require(not path.is_relative_to(ROOT) and not any(path.is_relative_to(p.resolve()) for p in inputs),
            'Output must be outside the source tree and inputs')
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def assemble(args):
    output = output_path(args.out, args.official_dir)
    with pinned_zip(args.base_zip, BASE_ARCHIVE) as archive:
        original = read_base(archive)
        members, original_manifest, _, old_info, _ = original
        with tempfile.TemporaryDirectory(prefix='nr-companion-', dir=output.parent) as temporary:
            tree = Path(temporary) / PREFIX
            for name, entry in members.items():
                extract(archive, entry, tree / name)
            stage_assets(args.official_dir, tree)
            for name, source in DOCUMENTS.items():
                shutil.copyfile(DOCS / source, tree / name)
            (tree / BASE_METADATA).write_bytes(old_info)
            write(tree / 'BUILD-INFO.json', companion_info(old_info))
            write(tree / PROVENANCE, provenance())
            builder.legacy.seal(tree, dict(**original_manifest, nr_companion=asset_record()))
            package_id = verify_tree(tree, original)
            assert_new_output(output)
            tree.rename(output)
    return dict(package=str(output), package_identity=package_id)


def verify(args):
    with pinned_zip(args.base_zip, BASE_ARCHIVE) as archive:
        package_id = verify_tree(args.package, read_base(archive))
    return dict(package=str(args.package), package_identity=package_id)


def save_installer_evidence(evidence, output, package_id):
    require(evidence.is_file() and not evidence.is_symlink(), 'Installer evidence missing or linked')
    raw_result = evidence.read_bytes()
    result = json.loads(raw_result)
    require(result.get('passed') is True and result.get('powershell_executed') is True
            and builder.same_json(result.get('package_identity'), package_id)
            and builder.same_json(result.get('original_package_identity'), BASE_IDENTITY)
            and result.get('source_revision') == BASE_IDENTITY['source_revision']
            and result.get('model_sha256') == ASSETS[MODEL]['sha256']
            and all(result.get('checks', {}).get(name) is True for name in INSTALLER_CHECKS),
            'Installer evidence does not cover the companion package')
    logs = result.get('logs', [])
    commands = result.get('commands', [])
    require(logs and len(logs) == len(commands) and {row['path'] for row in logs} == {row['log'] for row in commands}
            and all(type(row.get('exit_code')) is int and row['exit_code'] == 0 for row in commands),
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


def finalize(args):
    output = output_path(args.out, args.package, args.installer_evidence.parent)
    package_id = verify(args)['package_identity']
    inventory = finalizer.file_inventory(args.package)
    with tempfile.TemporaryDirectory(prefix='nr-companion-delivery-', dir=output.parent) as temporary:
        delivery = Path(temporary) / 'delivery'
        delivery.mkdir()
        installer = save_installer_evidence(args.installer_evidence, delivery / 'installer-evidence', package_id)
        archive = delivery / (PREFIX + '.zip')
        finalizer.write_zip(args.package, archive, inventory)
        finalizer.verify_zip(archive, inventory)
        require(builder.same_json(verify(args)['package_identity'], package_id), 'Package changed during delivery')
        source = provenance()
        receipt = dict(schema=1, edition=PREFIX, version=builder.VERSION, binary_source_revision=BASE_IDENTITY['source_revision'],
            archive=dict(path=archive.name, bytes=archive.stat().st_size, sha256=sha(archive)), package_identity=package_id,
            original_archive=BASE_ARCHIVE, model=asset_record(), authenticode=source['nvidia']['authenticode'],
            recipe=source['recipe'], documents=source['documents'],
            installer_results_sha256=sha(delivery / 'installer-evidence/results.json'),
            installer_checks=installer['checks'], powershell_executed=True,
            windows_installer_executed=installer.get('windows_executed') is True,
            physical_gpu_executed=False, game_executed=False)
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
        command.set_defaults(action=action)
    args = parser.parse_args()
    try:
        result = args.action(args)
    except (KeyError, OSError, RuntimeError, TypeError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, 'NR companion: ' + str(error) + '\n')
    print(json.dumps(dict(passed=True, **result), ensure_ascii=False))


if __name__ == '__main__':
    main()
