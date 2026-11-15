#!/usr/bin/env python3
"""Build full 1.6.3 from pinned 1.6.2, official B18 and five final-source builds."""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


support = load('release163_support', ROOT / 'packaging/v155patch/build.py')
common = support.v155
sha, read, write, require = common.sha, common.read, common.write, common.require
VERSION, BASE_VERSION = '1.6.3', '1.6.2'
RELEASE_BUILD = 'R3'
BASE_REVISION = '20e9b2814b85f09ac7ac3ee329950aef7f94acc7'
BASE_RESTORED_REVISION = 'fafa40b7a151dc551b1390681b8a67cde8eb950f'
BASE_TREE = '04b4ca23615be466842e9daa658c1f4ec2343561'
BASE_PACKAGE_SHA256 = '03a2fa490ed24da1eef50b295dd02820cced37deeeba0f45e3d06925ee08ed71'
BASE_MANIFEST_SHA256 = 'd0a431312b03334e817888dd282c159e1c19fa5ba495625784a5dc058aa976f5'
BASE_CRITICAL_SHA256 = '1013aac53d9d44f71b66a61b01ab0efc5c7725076bfca3c256a4d3fa780d5ab8'
CORE = 'opennr/OptiScaler.dll'
HOST = 'opennr/x86/OptiScalerDx9Host.exe'
PROXIES = ('dxgi', 'd3d9', 'opengl32')
ROUTES = {'core': CORE, 'host': HOST, **{kind: f'opennr/x86/{kind}.dll' for kind in PROXIES}}
LABELS = ('installer/h024/diagnostics.ps1', 'installer/h024/components.ps1',
          'installer/h024/transaction.ps1', 'installer/h024/v156-metadata.ps1',
          'installer/tr-TR.json', 'EK-DOSYALAR/OKU.txt')
REQUIRED_REGRESSIONS = {
    'test_bridge_copy_162', 'test_bridge_deferred_162', 'test_bridge_recovery_162',
    'test_bridge_host_proxy_162', 'test_depth_crossing_recovery', 'test_native_guides162',
    'test_frame_drop_trace', 'test_diagnostic_report', 'test_f5_continuity',
    'test_bridge_trace_162', 'test_canvas_lifetime162', 'full-package-162-builder',
    'test_dlssg_present_packets', 'test_dlssg_present_intervals', 'test_smooth_region163', 'test_f5_guide_safety',
    'test_dlssg_output_rate', 'test_overlay_1471', 'full-package-163-builder',
    'test_smooth_region163_vulkan',
    'test_f5_smooth_bytecode163',
    'test_game_test_report',
}


def release_version(header=None):
    text = (header or ROOT / 'OptiScaler/resource.h').read_text(encoding='utf-8-sig')
    versions = re.findall(r'^\s*#\s*define\s+VER_FORK_VERSION\s+"([^"]+)"\s*$', text, re.M)
    require(versions == [VERSION], 'shared release version must be exactly ' + VERSION)
    return versions[0]


def validate_core_version(data):
    require((VERSION + '-lemmylevni').encode() in data, 'core version banner differs')
    require(('Lemmylevni ' + VERSION).encode() in data, 'core menu title differs')
    require(b'Lemmylevni 1.4.0' not in data, 'obsolete live menu title remains')


def verify_base(base):
    base = Path(base)
    for relative, pin, label in (
        ('installer/release-manifest.json', BASE_MANIFEST_SHA256, 'manifest'),
        ('installer/critical-files.txt', BASE_CRITICAL_SHA256, 'critical inventory'),
    ):
        path = base / relative
        require(path.is_file() and not path.is_symlink() and sha(path) == pin,
                'baseline ' + label + ' identity mismatch')
    manifest = read(base / 'installer/release-manifest.json')
    require(manifest.get('version') == BASE_VERSION and manifest.get('source_revision') == BASE_REVISION
            and manifest.get('package_kind') == 'full', 'baseline release identity mismatch')
    rows = manifest['files']
    names = [str(common.safe_relative(row['path'])) for row in rows]
    require(len({name.casefold() for name in names}) == len(names), 'baseline path collision')
    paths = list(base.rglob('*'))
    require(not base.is_symlink() and all(not p.is_symlink() for p in paths), 'linked baseline input')
    actual = {p.relative_to(base).as_posix() for p in paths if p.is_file()}
    require(actual == set(names) | {'installer/release-manifest.json', 'installer/critical-files.txt'},
            'baseline file inventory differs')
    for row in rows:
        path = base / row['path']
        require(path.stat().st_size == row['bytes'] and sha(path) == row['sha256'],
                'baseline asset identity mismatch: ' + row['path'])
    return manifest


def validate_regression(tests, revision, evidence_dir):
    cases = tests.get('cases')
    require(tests.get('passed') is True and tests.get('version') == VERSION
            and tests.get('source_revision') == revision and tests.get('source_unchanged') is True
            and tests.get('fixture_payload') is not True and tests.get('fixture') is not True
            and tests.get('fixture_build') is not True
            and isinstance(cases, list) and cases, 'same-revision nonfixture passing regression report required')
    names = [case.get('name') for case in cases]
    require(all(isinstance(name, str) and name for name in names) and len(set(names)) == len(names)
            and REQUIRED_REGRESSIONS <= set(names), 'required regression cases missing or duplicated')
    for case in cases:
        require(case.get('passed') is True and type(case.get('exit_code')) is int
                and type(case.get('expected_exit')) is int and case['exit_code'] == case['expected_exit']
                and isinstance(case.get('command'), list) and case['command'], 'regression execution evidence differs')
        if case['name'] in REQUIRED_REGRESSIONS:
            require(case['exit_code'] == case['expected_exit'] == 0,
                    'required positive regression must exit zero: ' + case['name'])
        relative = case.get('log', '')
        require(isinstance(relative, str) and '/' not in relative and '\\' not in relative
                and relative not in ('', '.', '..'), 'unsafe regression log route')
        path = Path(evidence_dir) / relative
        require(path.is_file() and not path.is_symlink() and sha(path) == case.get('log_sha256'),
                'regression log identity differs: ' + relative)


def validate_binary(binary, report, revision, role, expected_sources, *, baseline_exports=None):
    require(role in ROUTES, 'unknown build role')
    binary = Path(binary)
    require(binary.is_file() and not binary.is_symlink(), role + ' build binary missing or linked')
    require(report.get('passed') is True and report.get('fixture') is not True
            and report.get('fixture_payload') is not True and report.get('fixture_build') is not True
            and report.get('source_revision') == revision
            and report.get('sha256') == sha(binary) and report.get('bytes') == binary.stat().st_size
            and report.get('source_matches_revision') is True and report.get('source_unchanged') is True,
            role + ' build identity mismatch')
    if role in PROXIES:
        require(report.get('proxy_kind') == role, 'proxy build kind mismatch')
    if role == 'core':
        identity_recipe = load('release163_source_identity', ROOT / 'packaging/h025/rebuild/source_identity.py')
        require(expected_sources.get('schema') == 1 and expected_sources.get('revision') == revision
                and expected_sources.get('files'), 'core source snapshot is incomplete')
        digest = identity_recipe.snapshot_digest(expected_sources)
        require(report.get('full_clean_build') is True, 'core full clean build required')
        require(report.get('source_manifest_sha256') == report.get('source_manifest_sha256_after') == digest
                and report.get('source_file_count') == len(expected_sources['files']), 'core source snapshot differs')
    else:
        require(expected_sources and report.get('source_sha256') == expected_sources
                and report.get('source_sha256_after') == expected_sources, role + ' source hash manifest mismatch')
    identity = common.file_identity(binary)
    require(identity['architecture'] == ('x86' if role in PROXIES else 'x64'), role + ' architecture differs')
    if baseline_exports is not None:
        require(identity['exports_sha256'] == baseline_exports, role + ' rebuilt export identity differs')
    if role == 'core':
        validate_core_version(binary.read_bytes())
        shader_recipe = load('release163_smooth_identity', ROOT / 'tools/build-f5-smooth-shader.py')
        shader, bytecode = shader_recipe.read_checked(ROOT)
        verified = report.get('f5_smooth_shader', {})
        require(all(verified.get(key) is True for key in ('passed', 'shader_compiled', 'source_unchanged'))
                and all(verified.get(key) == shader[key] for key in
                    ('profile', 'entrypoint', 'bytecode_sha256', 'bytes', 'compiler'))
                and bytecode in binary.read_bytes(), 'core Smooth shader was not recompiled and linked')
    return identity


def refresh_proxy_pins(layout, original, replacement):
    require(set(original) == set(replacement) == set(PROXIES), 'all three proxy pins required')
    data = layout.read_bytes()
    edits = []
    for kind in PROXIES:
        require(re.fullmatch('[0-9a-f]{64}', original[kind]) and
                re.fullmatch('[0-9a-f]{64}', replacement[kind]), 'invalid proxy pin')
        before = (f"'{kind}.dll'='" + original[kind] + "'").encode('ascii')
        after = (f"'{kind}.dll'='" + replacement[kind] + "'").encode('ascii')
        require(data.count(before) == 1, 'expected exact baseline ' + kind + ' pin missing or ambiguous')
        edits.append((before, after))
    for before, after in edits:
        data = data.replace(before, after)
    layout.write_bytes(data)


def read_addon(archive, lock):
    artifact = lock.get('artifact', {})
    require(lock.get('schema') == 1 and artifact.get('id') == 'anr' and artifact.get('version') == 'V.B18'
            and artifact.get('extract_to') == 'anr-addon', 'invalid B18 lock identity')
    require(archive.is_file() and not archive.is_symlink() and sha(archive) == artifact.get('sha256')
            and archive.stat().st_size == artifact.get('bytes'), 'B18 addon archive identity mismatch')
    original = read(ROOT / 'packaging/v158/anr-b16.json')
    requested = []
    for key, count in (('files', 19), ('licenses', 2)):
        rows = lock.get(key, [])
        require(len(rows) == count and {(row['source'], row['destination']) for row in rows} ==
                {(row['source'], row['destination']) for row in original[key]}, 'ANR whole-set route mismatch')
        requested += rows
    require(all(row.get('artifact') == 'anr' for row in requested), 'ANR artifact route mismatch')
    assets = {}
    with zipfile.ZipFile(archive) as z:
        entries = [entry for entry in z.infolist() if not entry.is_dir()]
        names = [str(common.safe_relative(entry.filename)) for entry in entries]
        require(len(set(name.casefold() for name in names)) == len(names), 'B18 archive path collision')
        require(all((entry.external_attr >> 16) & 0o170000 != 0o120000 for entry in entries),
                'B18 archive linked input')
        members = {row['source'].removeprefix('anr-addon/') for row in requested}
        scripts = {action + suffix for action in ('install', 'uninstall') for suffix in ('.ps1', '.cmd', '.sh')}
        require(members <= set(names) and set(names) <= members | scripts, 'B18 archive asset inventory differs')
        for row in requested:
            member = row['source'].removeprefix('anr-addon/')
            data = z.read(member)
            require(common.sha_bytes(data) == row['sha256'] and len(data) == row['bytes'],
                    'ANR asset identity mismatch: ' + member)
            assets[row['destination']] = data
    return assets


def stage_anr_assets(tree, catalog, lock, assets):
    sections = [c for c in catalog['components'] if c['id'] == 'anr']
    require(len(sections) == 1 and sections[0]['version'] == 'V.B18', 'unexpected starting ANR component')
    section = sections[0]
    rows = {row['path']: row for row in section['files']}
    require(len(rows) == len(section['files']) == 21 and set(rows) == set(assets), 'ANR catalog routes differ')
    for dest, row in rows.items():
        require(row['source'] == 'bundled/' + dest, 'ANR catalog source differs')
        path = tree / row['source']
        require(path.is_file() and not path.is_symlink() and sha(path) == row['sha256'],
                'dirty starting ANR component: ' + dest)
        require(row['sha256'] == common.sha_bytes(assets[dest]),
                'B18 assets must remain byte-identical to the baseline: ' + dest)
    for dest, row in rows.items():
        path = tree / row['source']
        # The 1.6.2 baseline already contains this exact B18 set.
        identity = common.file_identity(path)
        if dest.endswith('.dll'):
            require(identity['architecture'] == 'x64', 'ANR provider must be x64')
        row.update(identity)
    section['version'] = lock['artifact']['version']


def replace_binaries(tree, catalog, info, replacements, revision):
    require(set(replacements) == set(ROUTES), 'all five rebuilt binary roles are required')
    rows = {}
    for role, relative in ROUTES.items():
        found = [(component, row) for component in catalog['components'] for row in component['files']
                 if row['source'] == relative]
        require(len(found) == 1, 'rebuilt catalog role missing or duplicated: ' + role)
        component, row = found[0]
        candidate, report, identity = replacements[role]
        require(row['exports_sha256'] == identity['exports_sha256'], role + ' rebuilt export identity differs')
        require(sha(tree / relative) == row['sha256'], 'rebuilt role starting bytes differ: ' + role)
        require(common.file_identity(candidate) == identity, 'rebuilt input changed before copy: ' + role)
        rows[role] = (component, row)
    transport = {row['path']: row for row in info['x86_transport']}
    require(set(transport) == set(ROUTES.values()) - {CORE}
            and len(transport) == len(info['x86_transport']), 'x86 transport role inventory differs')
    refresh_proxy_pins(tree / 'installer/h024/layout.ps1',
                       {kind: rows[kind][1]['sha256'] for kind in PROXIES},
                       {kind: replacements[kind][2]['sha256'] for kind in PROXIES})
    for role, relative in ROUTES.items():
        candidate, report, identity = replacements[role]
        component, row = rows[role]
        shutil.copyfile(candidate, tree / relative)
        require(common.file_identity(tree / relative) == identity, 'rebuilt input changed during copy: ' + role)
        row.update(identity)
        component['version'] = VERSION
        if role == 'core':
            info.update(host_sha256=identity['sha256'], optiscaler_build=report)
            continue
        record = dict(path=row['path'], source=relative, version=VERSION, source_revision=revision,
                      rebuilt=True, inherited_pinned_binary=False, build=report, **identity)
        if role == 'host':
            component['helper_host'] = copy.deepcopy(record)
            info['helper_host'] = copy.deepcopy(record)
        else:
            component[role + '_proxy'] = record
        target = transport[relative]
        target.update(identity, source_revision=revision, rebuilt=True, inherited_pinned_binary=False,
                      machine='AMD64' if role == 'host' else 'I386',
                      role='helper-process' if role == 'host' else 'game-proxy', build=report)
        target.pop('inherited_from_package_sha256', None)
    catalog['source_revision'] = revision


def seal(tree, manifest):
    runtime = manifest['runtime']
    destinations = [str(common.safe_relative(row['destination'])) for row in runtime]
    require(len({name.casefold() for name in destinations}) == len(destinations), 'runtime route collision')
    for row in runtime:
        path = tree / common.safe_relative(row['source'])
        require(path.is_file() and not path.is_symlink(), 'runtime source missing or linked')
        row['sha256'] = sha(path)
    runtime_file = tree / 'installer/runtime-files.txt'
    runtime_file.parent.mkdir(parents=True, exist_ok=True)
    runtime_file.write_text('# Lemmylevni ' + VERSION + '\n' + ''.join(
        '\t'.join((row['destination'], row['sha256'], row['source'])) + '\n' for row in runtime), encoding='utf-8')
    excluded = {'installer/release-manifest.json', 'installer/critical-files.txt'}
    paths = list(tree.rglob('*'))
    require(all(not path.is_symlink() for path in paths), 'linked release input')
    manifest['files'] = [dict(path=path.relative_to(tree).as_posix(), **common.file_identity(path))
                         for path in sorted(paths) if path.is_file() and path.relative_to(tree).as_posix() not in excluded]
    write(tree / 'installer/release-manifest.json', manifest)
    (tree / 'installer/critical-files.txt').write_text(''.join(
        sha(path) + '\t' + path.relative_to(tree).as_posix() + '\n' for path in sorted(tree.rglob('*'))
        if path.is_file() and path != tree / 'installer/critical-files.txt'), encoding='utf-8')


def verify_seal(tree):
    manifest = read(tree / 'installer/release-manifest.json')
    expected = {row['path']: row for row in manifest['files']}
    require(len(expected) == len(manifest['files']) and
            len({name.casefold() for name in expected}) == len(expected), 'sealed path collision')
    paths = list(tree.rglob('*'))
    require(all(not p.is_symlink() for p in paths), 'linked sealed input')
    actual = {p.relative_to(tree).as_posix() for p in paths if p.is_file()}
    require(actual == set(expected) | {'installer/release-manifest.json', 'installer/critical-files.txt'},
            'sealed file inventory differs')
    for name, identity in expected.items():
        path = tree / common.safe_relative(name)
        require(common.file_identity(path) == {key: identity[key] for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')},
                'sealed file identity differs: ' + name)
    critical = {}
    for line in (tree / 'installer/critical-files.txt').read_text(encoding='utf-8-sig').splitlines():
        fields = line.split('\t')
        require(len(fields) == 2 and re.fullmatch('[0-9a-f]{64}', fields[0]), 'critical inventory syntax differs')
        digest, relative = fields
        common.safe_relative(relative)
        require(relative not in critical and sha(tree / relative) == digest, 'critical file hash differs: ' + relative)
        critical[relative] = digest
    require(set(critical) == actual - {'installer/critical-files.txt'}, 'critical inventory is incomplete')
    runtime = []
    for line in (tree / 'installer/runtime-files.txt').read_text(encoding='utf-8-sig').splitlines():
        if line and not line.startswith('#'):
            fields = line.split('\t')
            require(len(fields) == 3, 'runtime route syntax differs')
            dest, digest, source = fields
            common.safe_relative(dest); common.safe_relative(source)
            require(sha(tree / source) == digest, 'runtime hash differs: ' + source)
            runtime.append(dict(destination=dest, sha256=digest, source=source))
    require(runtime == manifest['runtime'], 'runtime manifest/list differ')
    return manifest


def collect_builds(args, catalog):
    directories = {'core': args.core.resolve(), 'host': args.host_build.resolve(),
                   **{kind: getattr(args, kind + '_proxy_build').resolve() for kind in PROXIES}}
    reports = {role: read(directory / 'build-result.json') for role, directory in directories.items()}
    revision = reports['core'].get('source_revision', '')
    support.require_source(revision)
    source_recipe = load('release163_source_snapshot', ROOT / 'packaging/h025/rebuild/source_identity.py')
    snapshot = source_recipe.source_snapshot(ROOT)
    require(read(directories['core'] / 'source-manifest.json') == snapshot,
            'core source sidecar differs from the complete committed tree')
    host_recipe = load('release163_host_recipe', ROOT / 'tools/build-dx9-host-cross.py')
    proxy_recipe = load('release163_proxy_recipe', ROOT / 'tools/build-dxgi-proxy-cross.py')
    expected = {'core': snapshot, 'host': host_recipe.local_sources(ROOT),
                **{kind: proxy_recipe.source_hashes(ROOT, kind) for kind in PROXIES}}
    scripts = {'core': 'packaging/h025/rebuild/build-optiscaler-cross.py',
               'host': 'tools/build-dx9-host-cross.py',
               **{kind: 'tools/build-dxgi-proxy-cross.py' for kind in PROXIES}}
    replacements = {}
    for role, directory in directories.items():
        report = reports[role]
        require(report.get('build_script_sha256') == sha(ROOT / scripts[role]), role + ' build recipe identity differs')
        require(report.get('source_commit', revision) == revision, role + ' source commit differs')
        baseline = [row for component in catalog['components'] for row in component['files']
                    if row['source'] == ROUTES[role]]
        require(len(baseline) == 1, 'baseline rebuilt binary route missing or duplicated: ' + role)
        binary = directory / Path(ROUTES[role]).name
        identity = validate_binary(binary, report, revision, role, expected[role],
                                   baseline_exports=baseline[0]['exports_sha256'])
        replacements[role] = (binary, report, identity)
    return revision, replacements, snapshot


def update_vendor_metadata(info, manifest, lock):
    inventory = info['vendor_lock']
    for container, field in ((inventory, 'artifacts'), (manifest, 'vendor_artifacts')):
        require(sum(row['id'] == 'anr' for row in container[field]) == 1, 'ANR vendor artifact missing or duplicated')
        container[field] = [copy.deepcopy(lock['artifact']) if row['id'] == 'anr' else row
                            for row in container[field]]
    for key in ('files', 'licenses'):
        inventory[key] = [row for row in inventory[key] if row['artifact'] != 'anr'] + copy.deepcopy(lock[key])


def preserve_history(tree):
    history = tree / 'Tarihsel' / BASE_VERSION
    require(not history.exists(), 'baseline history destination already exists')
    names = ('BUILD-INFO.json', 'TEST-SONUCLARI.json', 'SOURCE_REVISION.txt',
             'installer/release-manifest.json', 'installer/components.json',
             'installer/critical-files.txt', 'installer/runtime-files.txt', 'installer/h024/payload.json',
             'installer/h024/layout.ps1', BASE_VERSION + '-OKU.md', 'OKU-BENI.md',
             'KULLANIM.md', 'OLCUM.md', 'BLACK-FLAG-OLCUM.md', *LABELS)
    for name in names:
        target = history / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tree / name, target)
    (tree / (BASE_VERSION + '-OKU.md')).unlink()


def verify_package(tree, revision, lock):
    manifest = verify_seal(tree)
    info = read(tree / 'BUILD-INFO.json')
    payload = read(tree / 'installer/h024/payload.json')
    catalog = read(tree / 'installer/components.json')
    require(manifest.get('version') == info.get('product_version') == VERSION
            and manifest.get('release_build') == info.get('release_build') == RELEASE_BUILD
            and manifest.get('package_kind') == 'full' and info == payload,
            'release metadata identity differs')
    require(manifest['source_revision'] == info['source_revision'] == info['binary_source_revision'] ==
            catalog['source_revision'] == revision == (tree / 'SOURCE_REVISION.txt').read_text().strip(),
            'release source revisions differ')
    files = {row['path']: row for row in manifest['files']}
    for component in catalog['components']:
        for row in component['files']:
            require(row['source'] in files, 'catalog source absent from sealed files')
            require(all(row[key] == files[row['source']][key]
                        for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                    'catalog binary identity differs: ' + row['source'])
    bridges, = [c for c in catalog['components'] if c['id'] == 'bridges']
    require(bridges['helper_host'] == info['helper_host'], 'helper provenance differs')
    transport = {row['path']: row for row in info['x86_transport']}
    for role, source in ROUTES.items():
        record = info['optiscaler_build'] if role == 'core' else transport[source]
        require(record['source_revision'] == revision and record['sha256'] == files[source]['sha256'],
                'rebuilt binary provenance differs: ' + role)
        if role != 'core':
            require(record['rebuilt'] is True and record['inherited_pinned_binary'] is False
                    and record['build']['source_revision'] == revision, 'inherited provenance on rebuilt binary')
    for row in lock['files'] + lock['licenses']:
        require(files['bundled/' + row['destination']]['sha256'] == row['sha256'], 'mixed B18 sealed assets')
    artifact, = [row for row in manifest['vendor_artifacts'] if row['id'] == 'anr']
    require(artifact == lock['artifact'] and
            [row for row in info['vendor_lock']['artifacts'] if row['id'] == 'anr'] == [artifact],
            'ANR vendor lock differs')
    validate_core_version((tree / CORE).read_bytes())
    for name in ('BUILD-INFO.json', 'installer/h024/payload.json', 'installer/components.json'):
        require((tree / name).stat().st_size <= 4194304, 'installer metadata size limit exceeded: ' + name)
    require(sha(tree / 'TEST-SONUCLARI.json') == info['test_report_sha256'], 'test report identity differs')
    validate_regression(read(tree / 'TEST-SONUCLARI.json'), revision, tree / info['regression_evidence_directory'])
    return manifest


def assemble(args):
    base, output = args.base.resolve(), args.out.resolve()
    common.assert_new_output(output)
    require(not output.is_relative_to(base), 'output must be outside the baseline')
    baseline = verify_base(base)
    release_version()
    catalog = read(base / 'installer/components.json')
    revision, replacements, snapshot = collect_builds(args, catalog)
    tests = read(args.tests)
    validate_regression(tests, revision, args.tests.parent)
    lock = read(HERE / 'anr-b18.json')
    assets = read_addon(args.addon, lock)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='release163-', dir=output.parent) as temporary:
        tree = Path(temporary) / 'release'
        shutil.copytree(base, tree)
        verify_base(tree)
        verify_base(base)
        preserve_history(tree)
        info = read(tree / 'BUILD-INFO.json')
        manifest = copy.deepcopy(baseline)
        replace_binaries(tree, catalog, info, replacements, revision)
        stage_anr_assets(tree, catalog, lock, assets)
        update_vendor_metadata(info, manifest, lock)
        write(tree / 'installer/components.json', catalog)
        for name in LABELS:
            path = tree / name
            data = path.read_bytes()
            require(BASE_VERSION.encode() in data, 'baseline version label missing: ' + name)
            path.write_bytes(data.replace(BASE_VERSION.encode(), VERSION.encode()))
        for name in (VERSION + '-OKU.md', 'OKU-BENI.md', 'KULLANIM.md'):
            shutil.copyfile(HERE / 'OKU.md', tree / name)
        for name in ('OLCUM.md', 'BLACK-FLAG-OLCUM.md'):
            shutil.copyfile(HERE / 'OLCUM.md', tree / name)
        (tree / 'SOURCE_REVISION.txt').write_text(revision + '\n', encoding='ascii')
        shutil.copyfile(args.tests, tree / 'TEST-SONUCLARI.json')
        evidence = tree / 'evidence/1.6.3'
        evidence.mkdir(parents=True, exist_ok=False)
        for role, (_, report, _) in replacements.items():
            write(evidence / (role + '-build.json'), report)
        write(evidence / 'core-source-manifest.json', snapshot)
        write(evidence / 'anr-b18-lock.json', lock)
        regression_dir = evidence / 'regression'
        regression_dir.mkdir()
        shutil.copyfile(args.tests, regression_dir / 'results.json')
        for case in tests['cases']:
            shutil.copyfile(args.tests.parent / case['log'], regression_dir / case['log'])
        info.update(product='Lemmylevni ' + VERSION, product_version=VERSION, release_build=RELEASE_BUILD, source_revision=revision,
                    binary_source_revision=revision, rebuilt_components=['core', 'x64-helper-host',
                        'x86-dxgi-proxy', 'x86-d3d9-proxy', 'x86-opengl32-proxy'],
                    base_installer_source_revision=BASE_REVISION, historical_provenance='Tarihsel/' + BASE_VERSION,
                    base_release_package_sha256=BASE_PACKAGE_SHA256,
                    base_release_manifest_sha256=BASE_MANIFEST_SHA256,
                    base_critical_sha256=BASE_CRITICAL_SHA256,
                    baseline_restoration=dict(historical_source_revision=BASE_REVISION,
                        restored_source_revision=BASE_RESTORED_REVISION, verified_equal_source_tree=BASE_TREE),
                    test_report_sha256=sha(tree / 'TEST-SONUCLARI.json'),
                    regression_evidence_directory='evidence/1.6.3/regression',
                    installer_validation='packaging/v163/test_install.py',
                    release_validation=dict(passed=True, scope='same-source regression and sealed package inventory',
                        regression_cases=len(tests['cases']), installer_tested=False,
                        installer_evidence='Separate full-package test_install.py/results.json required before delivery',
                        game_tested=False, physical_gpu_tested=False),
                    windows_gpu_verified=False, fps_gain_verified=False, ghosting_elimination_verified=False)
        # Historical base_package_sha256 and NR/runtime source/build identities remain
        # unchanged: rebuilding transport does not rebuild inherited runtime bytes.
        for name in ('BUILD-INFO.json', 'installer/h024/payload.json'):
            write(tree / name, info)
        manifest.update(version=VERSION, release_build=RELEASE_BUILD, source_revision=revision, package_kind='full',
                        base_release_manifest_sha256=BASE_MANIFEST_SHA256,
                        base_release_package_sha256=BASE_PACKAGE_SHA256)
        seal(tree, manifest)
        verify_package(tree, revision, lock)
        support.require_source(revision)
        source_recipe = load('release163_source_final', ROOT / 'packaging/h025/rebuild/source_identity.py')
        require(source_recipe.source_snapshot(ROOT) == snapshot, 'source changed during package assembly')
        common.assert_new_output(output)
        tree.rename(output)
    print('Full ' + VERSION + ' package: ' + str(output))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'source':
        parser = argparse.ArgumentParser(description='Exact committed 1.6.3 portable source ZIP')
        parser.add_argument('source')
        parser.add_argument('--repo', type=Path, required=True)
        parser.add_argument('--revision', required=True)
        parser.add_argument('--out', type=Path, required=True)
        args = parser.parse_args()
        print(json.dumps(dict(sha256=common.source_archive(args.repo, args.revision, args.out, version=VERSION),
                              source_zip=str(args.out))))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'core', 'host-build', 'dxgi-proxy-build', 'd3d9-proxy-build',
                 'opengl32-proxy-build', 'addon', 'tests', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    assemble(parser.parse_args())


if __name__ == '__main__':
    main()
