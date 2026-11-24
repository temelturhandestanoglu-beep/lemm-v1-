#!/usr/bin/env python3
"""Compose fresh same-source 2.3.6 builds, bundled NR and the proven H024 profile fix.

The standard package must pass the unchanged source/build/CPU/baseline verifier.
Only the explicit companion/profile delta is then allowed. The final delivery
requires the full installer matrix and active Daniel x64/x86 migration evidence.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import NamedTuple
import zipfile

sys.dont_write_bytecode = True
if 'companion' not in globals():
    import nr_companion as companion
import nr_profile_fix

ROOT = Path(__file__).resolve().parents[2]
builder, finalizer = companion.builder, companion.finalizer
require, sha, read, write = builder.require, builder.sha, builder.read, builder.write
PREFIX, MANIFEST, CRITICAL = companion.PREFIX, companion.MANIFEST, companion.CRITICAL
INSTALLER_ANCESTOR = 'e0bb181f09b6728221726fc6beda77a5f300d3bc'
PREVIOUS_PRODUCT_VERSION = '2.3.6'
PREVIOUS_SOURCE_MANIFEST = f'evidence/{PREVIOUS_PRODUCT_VERSION}/source-manifest.json'
PREVIOUS_IDENTITY = getattr(builder.release, 'UPGRADE_PACKAGE_IDENTITY', dict(
    source_revision='e5292495b9e941674ee9d2f799bceb2d9ad8f08e',
    source_manifest_sha256='f3b9e366a059c287604656e6b5ada1f21bd90bfa7868436d16ad2d9c3fccdb5c',
    manifest_sha256='af2d5b026e59d7aabd4502284e589e477da0837f7e9f7234c5ff1290b20b9cb7',
    critical_sha256='bd518c127f4ebc1386ef86bd9ea00e690d57df3a49b0e24bf4148dbba8a3be18',
    file_inventory_sha256='e90ea00bf3d68b1f4985b837869bf737a30e06825a5d14b910190b7c0469998c',
    files=2331, bytes=899175538))
PREVIOUS_INSTALLER_REVISION = getattr(builder.release, 'UPGRADE_INSTALLER_REVISION',
                                      'e5292495b9e941674ee9d2f799bceb2d9ad8f08e')
PATCH_SHA256 = {
    nr_profile_fix.TRANSACTION: 'd795376001591746abdd110f806aa86c1cc76302411f1bc67692ce4de9bfac4e',
    nr_profile_fix.ASSETS: '8eee5b93182acbd235217998be054f88aaea6c470bb07c020cfb95f0ab8b7e78',
}
DOCUMENT = 'NR-GONDERIM-DUZELTMESI.md'
DOCUMENTS = {**companion.DOCUMENTS, DOCUMENT: DOCUMENT}
METADATA = {'BUILD-INFO.json', 'installer/h024/payload.json'}
ADDED = {companion.EXTRAS + name for name in companion.ASSETS} | {
    companion.PROVENANCE, companion.BASE_METADATA, companion.EXTRAS + 'OKU.md', DOCUMENT}
MUTABLE = set(DOCUMENTS) | set(PATCH_SHA256) | METADATA
FIXTURE = 'packaging/v236/test_nr_submit.py'
RECIPE = 'packaging/v236/nr_submit.py'


class Layer(NamedTuple):
    snapshot: dict
    standard_identity: dict
    manifest: dict
    record: dict
    generated: dict


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def source_snapshot():
    snapshot = builder.frozen_source_snapshot(ROOT)
    require(snapshot['revision'] != INSTALLER_ANCESTOR and subprocess.run(
        ['git', '-C', str(ROOT), 'merge-base', '--is-ancestor', INSTALLER_ANCESTOR, snapshot['revision']],
        check=False).returncode == 0, 'New source must descend from the proven installer correction')
    return snapshot


def source_bindings(info, manifest, snapshot, *, composed=False):
    """Reject a validly sealed package that claims binaries from another source."""
    revision = snapshot['revision']
    require(info.get('source_revision') == info.get('binary_source_revision') ==
            manifest.get('source_revision') == revision, 'Package binary source differs from frozen source')
    if composed:
        require(info.get('installer_source_revision') == revision and
                info.get('installer_source_manifest_sha256') == builder.identity.snapshot_digest(snapshot),
                'Package installer source differs from frozen source')


def relabel_receipt(data, before, after):
    old = f"product_version='{before}'".encode('ascii')
    new = f"product_version='{after}'".encode('ascii')
    require(data.count(old) == 1, 'Installer receipt version missing or ambiguous')
    return data.replace(old, new, 1)


def installer_profile(standard):
    """Check the proven profile patch before deriving the current receipt version."""
    generated, derivation = {}, {}
    for name, expected in PATCH_SHA256.items():
        path = standard / name
        require(path.is_file() and not path.is_symlink(), 'Installer input missing or linked: ' + name)
        before = path.read_bytes()
        relabel = name == nr_profile_fix.TRANSACTION and builder.VERSION != '2.3.6'
        pinned = relabel_receipt(before, builder.VERSION, '2.3.6') if relabel else before
        corrected = nr_profile_fix.render(name, pinned)
        require(digest(corrected) == expected, 'Installer correction differs from the shipped e0bb profile fix')
        after = relabel_receipt(corrected, '2.3.6', builder.VERSION) if relabel else corrected
        generated[name] = after
        derivation[name] = dict(before_sha256=digest(before), after_sha256=digest(after))
    return generated, derivation


def open_layer(standard):
    snapshot = source_snapshot()
    manifest = builder.verify_package(standard, snapshot)
    info = read(standard / 'BUILD-INFO.json')
    source_bindings(info, manifest, snapshot)
    identity = builder.package_identity(standard, snapshot)
    generated, installer_derivation = installer_profile(standard)
    documents = {}
    for destination, source in DOCUMENTS.items():
        relative = (companion.DOCS / source).relative_to(ROOT).as_posix()
        data = (ROOT / relative).read_bytes()
        require(snapshot['files'].get(relative) == digest(data), 'Release document differs from frozen source')
        generated[destination] = data
        documents[relative] = digest(data)
    source_sha = builder.identity.snapshot_digest(snapshot)
    record = dict(schema=1, source_revision=snapshot['revision'], binary_source_revision=snapshot['revision'],
                  installer_source_revision=snapshot['revision'], source_manifest_sha256=source_sha,
                  source_manifest=companion.BASE_SOURCE_MANIFEST, standard_package_identity=identity,
                  standard_gate='packaging/v236/build.py:verify_package',
                  standard_installer_tested=False, final_installer_evidence='delivery-receipt.json',
                  installer_fix_origin=INSTALLER_ANCESTOR,
                  installer_derivation=installer_derivation,
                  recipe=dict(path=RECIPE, sha256=snapshot['files'][RECIPE]),
                  fixture=dict(path=FIXTURE, sha256=snapshot['files'][FIXTURE]), documents=documents)
    # Both installed metadata and top-level metadata describe the same source.
    # The NVIDIA companion stays outside runtime routes and is never auto-installed.
    for name in sorted(METADATA):
        original = (standard / name).read_bytes()
        value = companion.companion_info(original)
        source_bindings(value, manifest, snapshot)
        transaction = installer_derivation[nr_profile_fix.TRANSACTION]
        require(value['installer_user_preservation']['packaged_sha256'] == transaction['before_sha256'],
                'Original installer binding differs')
        value['installer_user_preservation']['packaged_sha256'] = transaction['after_sha256']
        if builder.VERSION != '2.3.6':
            for target, metadata in value['installer_model_selection']['targets'].items():
                if target in installer_derivation:
                    metadata['packaged_sha256'] = installer_derivation[target]['after_sha256']
        value.update(installer_source_revision=snapshot['revision'],
                     installer_source_manifest_sha256=source_sha, nr_submit=record)
        generated[name] = json_bytes(value)
    generated[companion.BASE_METADATA] = (standard / 'BUILD-INFO.json').read_bytes()
    base = companion.BaseRelease({}, identity, {}, snapshot)
    nvidia = companion.provenance(base, {})['nvidia']
    generated[companion.PROVENANCE] = json_bytes(dict(
        schema=2, edition=PREFIX, distribution='private', model=companion.asset_record(), nvidia=nvidia,
        standard=dict(package_identity=identity, build_info=companion.BASE_METADATA,
                      archive_created=False, installer_tested=False), composition=record))
    return Layer(snapshot, identity, manifest, record, generated)


def verify_delta(manifest, layer):
    metadata = {key: value for key, value in manifest.items() if key != 'files'}
    expected = {key: value for key, value in layer.manifest.items() if key != 'files'}
    expected.update(nr_companion=companion.asset_record(), nr_submit=layer.record)
    require(builder.same_json(metadata, expected), 'Composed manifest runtime routes or provenance differ')
    rows = {row['path']: row for row in manifest['files']}
    old = {row['path']: row for row in layer.manifest['files']}
    require(not set(old) & ADDED and set(rows) == set(old) | ADDED,
            'Composed file additions differ from the exact allowlist')
    for name in set(old) - MUTABLE:
        require(builder.same_json(rows[name], old[name]), 'Standard package file changed: ' + name)
    require(set(layer.generated) == MUTABLE | {companion.BASE_METADATA, companion.PROVENANCE},
            'Generated file delta differs from the exact allowlist')
    return rows


def verify_tree(package, layer):
    require(package.is_dir() and not package.is_symlink(), 'Composed package missing or linked')
    manifest = builder.legacy.verify_seal(package)
    rows = verify_delta(manifest, layer)
    for name, data in layer.generated.items():
        require((package / name).read_bytes() == data, 'Generated package bytes differ: ' + name)
    for name, expected in companion.ASSETS.items():
        actual = rows[companion.EXTRAS + name]
        require(all(actual.get(key) == value for key, value in expected.items()), 'Bundled NVIDIA asset differs: ' + name)
    model = rows[companion.EXTRAS + companion.MODEL]
    require(model['architecture'] == 'x64' and model['exports_sha256'] == companion.MODEL_EXPORTS,
            'Bundled NVIDIA model PE identity differs')
    source_bindings(read(package / 'BUILD-INFO.json'), manifest, layer.snapshot, composed=True)
    return builder.package_identity(package, layer.snapshot)


def verify_package(package, standard):
    layer = open_layer(standard)
    return verify_tree(package, layer)


def verify_previous(package):
    builder.legacy.verify_seal(package)
    snapshot = read(package / PREVIOUS_SOURCE_MANIFEST)
    identity = builder.package_identity(package, snapshot)
    require(identity == PREVIOUS_IDENTITY, 'Upgrade input differs from the pinned delivered full package')
    require(read(package / 'BUILD-INFO.json')['installer_source_revision'] == PREVIOUS_INSTALLER_REVISION,
            'Previous package installer source differs from the pinned delivered revision')
    return identity


def assemble(args):
    output = companion.output_path(args.out, args.standard, args.official_dir)
    layer = open_layer(args.standard)
    with tempfile.TemporaryDirectory(prefix='nr-submit-', dir=output.parent) as temporary:
        tree = Path(temporary) / PREFIX
        shutil.copytree(args.standard, tree)
        companion.stage_assets(args.official_dir, tree)
        for name, data in layer.generated.items():
            path = tree / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        manifest = copy.deepcopy(layer.manifest)
        manifest.update(nr_companion=companion.asset_record(), nr_submit=layer.record)
        builder.legacy.seal(tree, manifest)
        identity = verify_tree(tree, layer)
        require(builder.package_identity(args.standard, layer.snapshot) == layer.standard_identity and
                source_snapshot() == layer.snapshot, 'Standard input or source changed during assembly')
        companion.assert_new_output(output)
        tree.rename(output)
    return dict(package=str(output), package_identity=identity)


def save_matrix(source, target, identity, layer):
    report, receipt = finalizer.verify_installer_evidence(source, identity)
    require(report['anr_update']['standard_package_identity'] == layer.standard_identity and
            report['anr_update']['fixture_sha256'] == layer.snapshot['files'][FIXTURE],
            'Installer matrix did not use this composition fixture and standard package')
    target.mkdir()
    for name in ('results.json', 'receipt.json', *(row['path'] for row in receipt['logs'])):
        shutil.copyfile(source / name, target / name)
    finalizer.verify_installer_evidence(target, identity)
    return dict(cases=len(report['cases']), commands=len(report['commands']), results_sha256=sha(target / 'results.json'),
                receipt_sha256=sha(target / 'receipt.json'), windows_executed=report['windows_executed'])


def lifecycle_phases(arch, current):
    old, new = PREVIOUS_IDENTITY['critical_sha256'], current['critical_sha256']
    migration = 'same-version' if builder.VERSION == PREVIOUS_PRODUCT_VERSION else 'upgrade'
    phases = {migration: [('install-previous', old), ('update', new), ('rollback', old),
                          ('reapply', new), ('uninstall', None)]}
    if arch == 'x64':
        phases = {'fresh': [('install', new), ('repair', new), ('uninstall', None)], **phases}
    return phases


def save_lifecycle(source, target, identity, layer, arch):
    from test_nr_daniel_install import PROFILE, parse_ini

    report_path = source / 'results.json'
    require(report_path.is_file() and not report_path.is_symlink(), 'Lifecycle report missing or linked')
    raw = report_path.read_bytes()
    report = json.loads(raw)
    require(report.get('passed') is True and report.get('powershell_executed') is True and
            report.get('arch') == arch and report.get('source_revision') == layer.snapshot['revision'] and
            report.get('fixture_sha256') == layer.snapshot['files'][FIXTURE] and
            report.get('profile_fixture_sha256') == layer.snapshot['files']['packaging/v236/test_nr_daniel_install.py'] and
            report.get('package_identity') == identity and report.get('standard_package_identity') == layer.standard_identity and
            report.get('previous_package_identity') == PREVIOUS_IDENTITY and report.get('input_immutable') is True,
            'Active Daniel lifecycle evidence differs from package/source inputs')
    expected = lifecycle_phases(arch, identity)
    scenarios = report.get('scenarios', {})
    require(set(scenarios) == set(expected), 'Lifecycle scenarios differ')
    names = {'package-verify'} if arch == 'x64' else set()
    profiles = report.get('profiles', {})
    require(set(profiles) == set(expected), 'Active Daniel profile evidence missing')
    target.mkdir()
    for scenario, phases in expected.items():
        rows = scenarios[scenario]
        require([(row['phase'], row['seal']) for row in rows] == phases and
                all(row['status'] == ('uninstalled' if seal is None else 'installed')
                    for row, (_, seal) in zip(rows, phases)), 'Lifecycle package states differ')
        name = 'configured-' + scenario + '.ini'
        path = source / name
        data = path.read_bytes()
        parsed = parse_ini(data)
        profile = profiles[scenario]
        require(not path.is_symlink() and digest(data) == profile['sha256'] and profile['profile'] == PROFILE and
                all(parsed.get(section, {}).get(key) == value for section, values in PROFILE.items()
                    for key, value in values.items()), 'Configured active Daniel INI differs')
        key = 'OptiScaler64/OptiScaler.ini' if arch == 'x86' else 'OptiScaler.ini'
        require(all(row['protected_sha256'].get(key) == profile['sha256'] for row in rows[1:]),
                'Active Daniel INI was not byte-preserved through every later phase')
        (target / name).write_bytes(data)
        names.update(scenario + '-' + phase for phase, _ in phases)
    commands, logs = report.get('commands', []), report.get('logs', [])
    require(len(commands) == len(logs) == len(names) and {row['name'] for row in commands} == names and
            {row['path'] for row in logs} == {name + '.log' for name in names} and
            all(row['log'] == row['name'] + '.log' and type(row['exit_code']) is int and row['exit_code'] == 0
                for row in commands), 'Lifecycle command/log inventory differs')
    for log in logs:
        name = log['path']
        require(len(companion.safe_relative(name).parts) == 1 and companion.file_matches(source / name, log),
                'Lifecycle command log bytes differ')
        shutil.copyfile(source / name, target / name)
        require(companion.file_matches(target / name, log), 'Copied lifecycle log differs')
    (target / 'results.json').write_bytes(raw)
    return dict(commands=len(commands), results_sha256=sha(target / 'results.json'),
                windows_executed=report['windows_executed'], previous_package_identity=PREVIOUS_IDENTITY)


def finalize(args):
    output = companion.output_path(args.out, args.standard, args.package, args.installer_evidence,
                                   args.x64_evidence, args.x86_evidence)
    layer = open_layer(args.standard)
    identity = verify_tree(args.package, layer)
    inventory = finalizer.file_inventory(args.package)
    with tempfile.TemporaryDirectory(prefix='nr-submit-delivery-', dir=output.parent) as temporary:
        stage = Path(temporary) / 'delivery'
        stage.mkdir()
        evidence = dict(full=save_matrix(args.installer_evidence, stage / 'installer-evidence', identity, layer),
                        daniel_x64=save_lifecycle(args.x64_evidence, stage / 'x64-evidence', identity, layer, 'x64'),
                        daniel_x86=save_lifecycle(args.x86_evidence, stage / 'x86-evidence', identity, layer, 'x86'))
        archive = stage / (PREFIX + '.zip')
        companion.write_archive(args.package, archive, inventory)
        finalizer.verify_zip(archive, inventory)
        require(finalizer.file_inventory(args.package) == inventory and
                builder.package_identity(args.standard, layer.snapshot) == layer.standard_identity and
                source_snapshot() == layer.snapshot, 'Tested package, standard input or source changed during delivery')
        receipt = dict(schema=1, edition=PREFIX, version=builder.VERSION,
                       source_revision=layer.snapshot['revision'], binary_source_revision=layer.snapshot['revision'],
                       installer_source_revision=layer.snapshot['revision'],
                       source_manifest_sha256=builder.identity.snapshot_digest(layer.snapshot),
                       archive=dict(path=archive.name, bytes=archive.stat().st_size, sha256=sha(archive)),
                       package_identity=identity, composition=layer.record, model=companion.asset_record(),
                       installer_evidence=evidence, upgrade_package_identity=PREVIOUS_IDENTITY,
                       powershell_executed=True, physical_gpu_executed=False, game_executed=False)
        write(stage / 'delivery-receipt.json', receipt)
        companion.assert_new_output(output)
        stage.rename(output)
    return dict(delivery=str(output), **receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action, options in {
        'assemble': ('official-dir', 'out'), 'verify': ('package',),
        'finalize': ('package', 'installer-evidence', 'x64-evidence', 'x86-evidence', 'out'),
    }.items():
        command = sub.add_parser(action)
        for name in ('standard', *options):
            command.add_argument('--' + name, type=lambda value: Path(value).resolve(), required=True)
    args = parser.parse_args()
    try:
        result = (dict(package=str(args.package), package_identity=verify_package(args.package, args.standard))
                  if args.action == 'verify' else (assemble if args.action == 'assemble' else finalize)(args))
    except (KeyError, OSError, RuntimeError, TypeError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, 'NR submit release: ' + str(error) + '\n')
    print(json.dumps(dict(passed=True, **result), ensure_ascii=False))


if __name__ == '__main__':
    main()
