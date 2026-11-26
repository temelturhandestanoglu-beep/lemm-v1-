#!/usr/bin/env python3
"""Assemble 2.3.6 from the sealed 2.3.1 package and actual clean-source builds."""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


if __name__ == '__main__':
    sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


baseline = load('release236_baseline', HERE / 'baseline.py')
release = globals().get('release') or load('release236_identity', HERE / 'release_identity.py')
carrier = load('release236_carrier', HERE / 'carrier.py')
VERSION, RELEASE_BUILD = release.VERSION, release.RELEASE_BUILD
previous = baseline.contracts
legacy, common, identity = previous.legacy, previous.common, previous.identity
sha, read, write, require = common.sha, common.read, common.write, common.require
ROUTES, LABELS = legacy.ROUTES, legacy.LABELS
EVIDENCE = Path('evidence') / VERSION
HISTORY = Path('Tarihsel') / baseline.VERSION
DEPENDENCY_LOCK = ROOT / 'packaging/v231/upstream-lock.json'
ANR_LOCK = ROOT / 'packaging/v20/anr-b20.json'
VERIFY = getattr(release, 'INSTALLER_VALIDATION', 'packaging/v236/test_install.py')

# Only private module globals are changed. No old assembler or migration is run.
previous.VERSION = previous.release20.VERSION = legacy.VERSION = VERSION
previous.RELEASE_BUILD = legacy.RELEASE_BUILD = RELEASE_BUILD
validate_core_version = previous.validate_core_version
validate_binary = legacy.validate_binary
validate_cpu_report = previous.validate_cpu_report
validate_match_shader = previous.validate_match_shader
verify_base = baseline.verify_tree

DOCUMENTS = {
    f'{VERSION}-OKU.md': 'OKU.md', 'OKU-BENI.md': 'OKU.md', 'KULLANIM.md': 'OKU.md',
    'OLCUM.md': 'OLCUM.md', 'BLACK-FLAG-OLCUM.md': 'OLCUM.md',
    'SOURCE-RECOVERY.md': 'SOURCE-RECOVERY.md', 'KNOWN-LIMITATIONS.md': 'KNOWN-LIMITATIONS.md',
    f'{VERSION}-YENILIKLER.md': f'{VERSION}-YENILIKLER.md', 'FG-UYUMLULUK.md': 'FG-UYUMLULUK.md',
    'DANIEL-KURULUM.md': 'DANIEL-KURULUM.md',
}
HISTORY_FILES = (
    'BUILD-INFO.json', 'TEST-SONUCLARI.json', 'SOURCE_REVISION.txt',
    baseline.MANIFEST, baseline.CRITICAL, 'installer/components.json',
    'installer/runtime-files.txt', 'installer/h024/payload.json', 'installer/h024/layout.ps1',
    '2.3.1-OKU.md', '2.3.1-YENILIKLER.md', 'OKU-BENI.md', 'KULLANIM.md',
    'OLCUM.md', 'BLACK-FLAG-OLCUM.md', 'SOURCE-RECOVERY.md', 'KNOWN-LIMITATIONS.md',
    'FG-UYUMLULUK.md', 'DANIEL-KURULUM.md', *LABELS,
)
MUTABLE = set(ROUTES.values()) | set(LABELS) | set(DOCUMENTS) | {
    'BUILD-INFO.json', 'TEST-SONUCLARI.json', 'SOURCE_REVISION.txt',
    'installer/components.json', 'installer/h024/payload.json', 'installer/h024/layout.ps1',
    baseline.MANIFEST, baseline.CRITICAL, 'installer/runtime-files.txt',
}


def same_json(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def frozen_source_snapshot(repo):
    repo = Path(repo).resolve()
    require((repo / '.git').exists(), 'Installer verification requires the frozen Git worktree')
    require(not subprocess.check_output(['git', '-C', str(repo), 'status', '--porcelain=v1', '--untracked-files=all']),
            'Installer verification source worktree must be clean')
    snapshot = identity.source_snapshot(repo)
    release.require_release_header(repo / release.RESOURCE, snapshot)
    return snapshot


def relabel_installer(base, target):
    edits, records = {}, {}
    for name in LABELS:
        before = (base / name).read_bytes()
        require(baseline.VERSION.encode() in before and (target / name).read_bytes() == before,
                '2.3.1 baseline label missing or changed: ' + name)
        after = before.replace(baseline.VERSION.encode(), VERSION.encode())
        edits[name] = after
        records[name] = dict(base_sha256=common.sha_bytes(before), packaged_sha256=common.sha_bytes(after),
                             occurrences=before.count(baseline.VERSION.encode()))
    for name, data in edits.items():
        (target / name).write_bytes(data)
    return records


def verify_label_derivation(base, target, records):
    expected = {}
    for name in LABELS:
        before = (base / name).read_bytes()
        after = before.replace(baseline.VERSION.encode(), VERSION.encode())
        require(baseline.VERSION.encode() in before and (target / name).read_bytes() == after,
                'Installer label derivation differs: ' + name)
        expected[name] = dict(base_sha256=common.sha_bytes(before), packaged_sha256=common.sha_bytes(after),
                              occurrences=before.count(baseline.VERSION.encode()))
    require(same_json(records, expected), 'Installer label derivation receipt differs')


def preserve_history(base, tree):
    require(not (tree / HISTORY).exists(), '2.3.1 history destination already exists')
    for name in HISTORY_FILES:
        source, target = base / name, tree / HISTORY / name
        require(source.is_file() and not source.is_symlink(), 'Baseline history file is missing: ' + name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    # Existing versioned notes remain unchanged; current notes have distinct names.


def verify_history(tree):
    history = tree / HISTORY
    manifest = baseline.verify_pins(history)
    rows = baseline.inventory(history, manifest)
    for name in HISTORY_FILES:
        path, expected = history / name, rows[name]
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == expected['bytes']
                and sha(path) == expected['sha256'], '2.3.1 historical file differs: ' + name)
    return history, manifest, rows


def verify_preserved_files(tree, base_files, mutable, added):
    paths = list(tree.rglob('*'))
    require(not tree.is_symlink() and all(not path.is_symlink() for path in paths), 'linked preserved tree')
    actual = {path.relative_to(tree).as_posix() for path in paths if path.is_file()}
    require(actual == set(base_files) | set(added), 'Preserved/new file inventory differs')
    for name, expected in base_files.items():
        common.safe_relative(name)
        if name in mutable:
            continue
        path = tree / name
        require(path.stat().st_size == expected['bytes'] and sha(path) == expected['sha256'],
                '2.3.1 preserved file changed: ' + name)


def verify_layout_derivation(history, tree, base_files, files):
    relative = 'installer/h024/layout.ps1'
    data = (history / relative).read_bytes()
    for kind in legacy.PROXIES:
        route = ROUTES[kind]
        before = (f"'{kind}.dll'='" + base_files[route]['sha256'] + "'").encode('ascii')
        after = (f"'{kind}.dll'='" + files[route]['sha256'] + "'").encode('ascii')
        require(data.count(before) == 1, 'Baseline proxy pin missing or ambiguous')
        data = data.replace(before, after)
    require((tree / relative).read_bytes() == data, 'Installer layout derivation differs')


def provenance(base_info):
    return dict(base_package_sha256=baseline.ARCHIVE_SHA256,
                base_release_package_sha256=baseline.ARCHIVE_SHA256,
                base_release_manifest_sha256=baseline.MANIFEST_SHA256,
                base_critical_sha256=baseline.CRITICAL_SHA256,
                base_provenance=baseline.record(), historical_provenance=HISTORY.as_posix(),
                base_source_revision=baseline.REVISION,
                installer_base_package_sha256=base_info['installer_base_package_sha256'],
                base_installer_source_revision=base_info['base_installer_source_revision'],
                installer_origin=copy.deepcopy(base_info['base_provenance']))


def release_files():
    return {**{target: f'docs/releases/{VERSION}/{name}' for target, name in DOCUMENTS.items()},
            **{target: record['source'] for target, record in getattr(release, 'EXTRA_PAYLOAD', {}).items()}}


def release_payload(snapshot):
    extra = getattr(release, 'EXTRA_PAYLOAD', {})
    if not extra:
        return {}
    inputs = release.STATIC_LIBRARY_SHA256
    for source, expected in inputs.items():
        require(snapshot['files'].get(source) == expected, 'Pinned static library differs: ' + source)
    for record in extra.values():
        require(snapshot['files'].get(record['source']) == record['sha256'],
                'Pinned release payload differs: ' + record['source'])
    return dict(release_payload=dict(files=extra, static_libraries=inputs))


def stage_release_docs(tree, snapshot, *, repo=ROOT):
    sources = {}
    for target, relative in release_files().items():
        path = repo / relative
        require(path.is_file() and not path.is_symlink() and snapshot['files'].get(relative) == sha(path),
                'Committed release document or payload missing or changed: ' + relative)
        sources[target] = path
    for target, source in sources.items():
        path = tree / target
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)


def installer_metadata(base_info, tree, labels):
    preserved = copy.deepcopy(base_info['installer_user_preservation'])
    preserved['packaged_sha256'] = sha(tree / 'installer/h024/transaction.ps1')
    selection = copy.deepcopy(base_info['installer_model_selection'])
    for name, target in selection['targets'].items():
        target['packaged_sha256'] = sha(tree / name)
    return dict(installer_user_preservation=preserved,
                installer_model_aliases=copy.deepcopy(base_info['installer_model_aliases']),
                installer_model_selection=selection,
                installer_migrations=dict(inherited_from=baseline.record(), reapplied=False,
                    recipe_evidence_directory='evidence/2.3.1', label_derivation=labels))


def evidence_paths(tests):
    names = {role + '-build.json' for role in (*ROUTES, carrier.ROLE)} | {
        'source-manifest.json', 'upstream-lock.json', 'anr-b20-lock.json', 'cpu/results.json',
    }
    for step in tests['steps']:
        for field in ('script', 'log'):
            names.add('cpu/' + step[field])
    return {(EVIDENCE / name).as_posix() for name in names}


def expected_added(base_files, tests):
    return ({(HISTORY / name).as_posix() for name in HISTORY_FILES}
            | evidence_paths(tests) | (set(release_files()) - set(base_files))
            | {'opennr/' + path for path in carrier.PATHS})


def package_identity(tree, snapshot):
    """Bind an already-verified package to its actual byte inventory."""
    rows = []
    for path in sorted(tree.rglob('*')):
        require(not path.is_symlink(), 'Linked package identity input')
        if path.is_file():
            relative = path.relative_to(tree).as_posix()
            common.safe_relative(relative)
            rows.append(dict(path=relative, bytes=path.stat().st_size, sha256=sha(path)))
    encoded = json.dumps(rows, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    return dict(source_revision=snapshot['revision'], source_manifest_sha256=identity.snapshot_digest(snapshot),
                manifest_sha256=sha(tree / baseline.MANIFEST), critical_sha256=sha(tree / baseline.CRITICAL),
                file_inventory_sha256=common.sha_bytes(encoded), files=len(rows), bytes=sum(row['bytes'] for row in rows))


def verify_catalog(tree, catalog, base_catalog, manifest, info, revision):
    files = {row['path']: row for row in manifest['files']}
    current = catalog['components']; original = base_catalog['components']
    require([c['id'] for c in current] == [c['id'] for c in original], 'Installer component set/order changed')
    require(catalog.get('source_revision') == revision, 'Catalog source revision differs')
    for key, value in base_catalog.items():
        if key not in ('components', 'source_revision'):
            require(same_json(catalog.get(key), value), 'Catalog contract changed: ' + key)
    for component, base_component in zip(current, original):
        base_rows = base_component['files']; rows = component['files']
        carrier_rows = carrier_catalog_rows(tree) if component['id'] == 'core' else []
        require([row['source'] for row in rows] == [row['source'] for row in base_rows + carrier_rows],
                'Component file routes changed: ' + component['id'])
        require(rows[len(base_rows):] == carrier_rows, 'Daniel carrier catalog identity differs')
        roles = {role for role, path in ROUTES.items() if any(row['source'] == path for row in rows)}
        changing = {'files'}
        if roles:
            changing.add('version')
            require(component['version'] == VERSION, 'Rebuilt component version differs')
        if 'nr-runtime' in roles:
            changing.add('runtime_build')
            nr = component['runtime_build']
            require(nr.get('rebuilt') is True and nr.get('inherited_pinned_binary') is False
                    and nr.get('source_revision') == revision and same_json(nr.get('build'), info['builds']['nr-runtime']),
                    'NR component build receipt differs')
        if 'host' in roles:
            changing.add('helper_host')
            require(same_json(component['helper_host'], info['helper_host']), 'Helper host receipt differs')
        changing |= {role + '_proxy' for role in roles & set(legacy.PROXIES)}
        require(set(component) == set(base_component), 'Component metadata keys changed')
        for key, value in base_component.items():
            if key not in changing:
                require(same_json(component[key], value), 'Inherited component metadata changed: ' + component['id'])
        for row, old in zip(rows, base_rows):
            require(row['source'] in files, 'Catalog asset is absent')
            expected = files[row['source']]
            require(all(row.get(key) == expected[key] for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                    'Catalog binary identity differs: ' + row['source'])
            if row['source'] not in ROUTES.values():
                require(same_json(row, old), 'Unrebuilt catalog asset changed')
            else:
                for key, value in old.items():
                    if key not in ('sha256', 'bytes', 'architecture', 'exports_sha256'):
                        require(same_json(row.get(key), value), 'Rebuilt catalog route changed')


def carrier_catalog_rows(tree):
    return [dict(scope='runtime', path=path, source='opennr/' + path, selector='',
                 **common.file_identity(tree / 'opennr' / path)) for path in carrier.PATHS]


def stage_carrier(tree, catalog, manifest, binary, report, snapshot):
    record = carrier.validate_build(binary, report, snapshot)
    runtime_routes = carrier.runtime_routes(manifest['runtime'])
    core, = [component for component in catalog['components'] if component['id'] == 'core']
    sources = {row['source'].casefold() for component in catalog['components'] for row in component['files']}
    require(not any(('opennr/' + path).casefold() in sources or (tree / 'opennr' / path).exists()
                    for path in carrier.PATHS), 'Daniel carrier collides with an existing package file')
    target = tree / 'opennr' / carrier.RUNTIME_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(binary, target)
    require(carrier.file_identity(target) == record, 'Daniel carrier bytes changed during staging')
    (tree / 'opennr' / carrier.PATHS[1]).write_bytes((record['sha256'] + '\n').encode('ascii'))
    core['files'].extend(carrier_catalog_rows(tree))
    manifest['runtime'] = runtime_routes


def verify_build_metadata(info, catalog, files, revision):
    builds = info['builds']
    require(info.get('host_sha256') == files[ROUTES['core']]['sha256']
            and same_json(info.get('optiscaler_build'), builds['core']), 'Core metadata differs')
    nr_file = files[ROUTES['nr-runtime']]
    require(info.get('mochi_runtime_source_revision') == revision and info.get('mochi_runtime_sha256') == nr_file['sha256']
            and info.get('mochi_runtime_rebuilt') is True and info.get('mochi_runtime_inherited_pinned_binary') is False
            and same_json(info.get('mochi_build'), builds['nr-runtime']), 'NR metadata differs')
    transport = info.get('x86_transport', [])
    expected_paths = {ROUTES[role] for role in ('host', *legacy.PROXIES)}
    require(len(transport) == 4 and {row['path'] for row in transport} == expected_paths,
            'All four transport receipts are required')
    for role, source in ROUTES.items():
        matched = [c for c in catalog['components'] if any(row['source'] == source for row in c['files'])]
        require(len(matched) == 1, 'Build metadata component differs')
        component = matched[0]
        if role == 'core':
            continue
        key = 'runtime_build' if role == 'nr-runtime' else 'helper_host' if role == 'host' else role + '_proxy'
        record = component[key]
        require(record.get('source_revision') == revision and record.get('rebuilt') is True
                and record.get('inherited_pinned_binary') is False and same_json(record.get('build'), builds[role])
                and all(record.get(k) == files[source][k] for k in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                'Component build metadata differs: ' + role)
        if role == 'nr-runtime':
            continue
        require(record.get('source') == source and record.get('version') == VERSION, 'Bridge build route differs')
        row, = [row for row in transport if row['path'] == source]
        require(row.get('source_revision') == revision and row.get('rebuilt') is True
                and row.get('inherited_pinned_binary') is False and 'inherited_from_package_sha256' not in row
                and row.get('machine') == ('AMD64' if role == 'host' else 'I386')
                and row.get('role') == ('helper-process' if role == 'host' else 'game-proxy')
                and same_json(row.get('build'), builds[role])
                and all(row.get(k) == files[source][k] for k in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                'Transport build metadata differs: ' + role)


def verify_package(tree, expected_snapshot, anr_lock=None):
    """Validate sealed output against frozen source and pinned historical bytes."""
    revision = expected_snapshot['revision']
    require(same_json(identity.source_snapshot(ROOT), expected_snapshot),
            'Verifier source differs from the frozen package source')
    release.require_release_header(ROOT / release.RESOURCE, expected_snapshot)
    manifest = legacy.verify_seal(tree)
    history, base_manifest, base_files = verify_history(tree)
    base_info, base_catalog = read(history / 'BUILD-INFO.json'), read(history / 'installer/components.json')
    info, catalog = read(tree / 'BUILD-INFO.json'), read(tree / 'installer/components.json')
    files = {row['path']: row for row in manifest['files']}
    require(same_json(info, read(tree / 'installer/h024/payload.json')), 'Installer payload provenance differs')
    require(manifest.get('version') == info.get('product_version') == VERSION
            and manifest.get('release_build') == info.get('release_build') == RELEASE_BUILD
            and manifest.get('package_kind') == 'full', VERSION + ' release identity differs')
    require(manifest.get('source_revision') == info.get('source_revision') == info.get('binary_source_revision')
            == revision and (tree / 'SOURCE_REVISION.txt').read_bytes() == (revision + '\n').encode('ascii'),
            VERSION + ' source identities differ')
    require(same_json(read(tree / EVIDENCE / 'source-manifest.json'), expected_snapshot),
            VERSION + ' source snapshot differs')
    require(all(same_json(info.get(key), value) for key, value in provenance(base_info).items()),
            'Immediate baseline and historical installer origin differ')
    require(manifest.get('base_package_sha256') == manifest.get('base_release_package_sha256')
            == baseline.ARCHIVE_SHA256 and manifest.get('base_release_manifest_sha256') == baseline.MANIFEST_SHA256,
            'Manifest baseline identity differs')
    labels = info.get('installer_migrations', {}).get('label_derivation')
    verify_label_derivation(history, tree, labels)
    verify_layout_derivation(history, tree, base_files, files)
    require(all(same_json(info.get(key), value) for key, value in installer_metadata(base_info, tree, labels).items()),
            'Inherited installer migration receipt differs')
    tests = read(tree / 'TEST-SONUCLARI.json')
    validate_cpu_report(tests, revision, tree / EVIDENCE / 'cpu',
                        expected_source_digest=identity.snapshot_digest(expected_snapshot))
    previous.verify_report_copy(tree / EVIDENCE / 'cpu/results.json', tests)
    require(info.get('test_report_sha256') == sha(tree / 'TEST-SONUCLARI.json')
            and info.get('regression_evidence_directory') == (EVIDENCE / 'cpu').as_posix()
            and info.get('installer_validation') == VERIFY, 'New CPU evidence route differs')
    verify_preserved_files(tree, base_files, MUTABLE, expected_added(base_files, tests))
    for target, relative in release_files().items():
        require(expected_snapshot['files'].get(relative) == sha(tree / target), 'Release file source differs')
    require(all(same_json(info.get(key), value) for key, value in release_payload(expected_snapshot).items()),
            'Extra release payload provenance differs')
    routes = [(row['source'], row['destination']) for row in carrier.runtime_routes(base_manifest['runtime'])]
    require([(row['source'], row['destination']) for row in manifest['runtime']] == routes
            and info.get('runtime_rows') == len(routes), 'Runtime routes differ from the carrier and baseline routes')
    require(set(info.get('builds', {})) == {*ROUTES, carrier.ROLE}, 'All seven same-source builds are required')
    host_recipe = load('release236_host_inputs', ROOT / 'tools/build-dx9-host-cross.py')
    proxy_recipe = load('release236_proxy_inputs', ROOT / 'tools/build-dxgi-proxy-cross.py')
    sources = {'core': expected_snapshot, 'nr-runtime': expected_snapshot, 'host': host_recipe.local_sources(ROOT),
               **{kind: proxy_recipe.source_hashes(ROOT, kind) for kind in legacy.PROXIES}}
    for role, path in ROUTES.items():
        report = info['builds'][role]
        legacy.validate_build_recipe(report, revision, role)
        validate_binary(tree / path, report, revision, role, sources[role],
                        baseline_exports=base_files[path]['exports_sha256'])
        previous.verify_report_copy(tree / EVIDENCE / (role + '-build.json'), report)
    carrier_binary = tree / 'opennr' / carrier.RUNTIME_PATH
    carrier_report = info['builds'][carrier.ROLE]
    carrier.validate_build(carrier_binary, carrier_report, expected_snapshot)
    carrier.verify_sidecar(carrier_binary, tree / 'opennr' / carrier.PATHS[1])
    previous.verify_report_copy(tree / EVIDENCE / (carrier.ROLE + '-build.json'), carrier_report)
    require(sha(tree / ROUTES['core']) != base_files[ROUTES['core']]['sha256'],
            VERSION + ' requires the newly built core, not a relabelled old binary')
    verify_catalog(tree, catalog, base_catalog, manifest, info, revision)
    verify_build_metadata(info, catalog, files, revision)
    dependencies = read(DEPENDENCY_LOCK)
    require(same_json(info.get('upstream'), dependencies) and same_json(base_info.get('upstream'), dependencies),
            'Preserved upstream dependency lock differs')
    previous.verify_report_copy(tree / EVIDENCE / 'upstream-lock.json', dependencies)
    anr_lock = anr_lock or read(ANR_LOCK)
    require(same_json(anr_lock, read(tree / 'evidence/2.3.1/anr-b20-lock.json')),
            'Preserved ANR B20 source lock differs')
    previous.verify_report_copy(tree / EVIDENCE / 'anr-b20-lock.json', anr_lock)
    previous.mfg172.verify(tree, catalog, manifest, info.get('mfg_upgrade'), dependencies, common)
    require(same_json(info.get('daniel_integration'), base_info.get('daniel_integration')),
            'Daniel runtime ownership contract needs a separately reviewed stage')
    for key in ('vendor_lock', 'nr_replay_build', 'model_weights_included', 'rebuilt_components',
                'anr_installed_by_default', 'x86_anr_host_architecture', 'mfg_upgrade',
                'original_21_tree_verified', 'adapted_upstream'):
        require(same_json(info.get(key), base_info.get(key)), 'Inherited package contract differs: ' + key)
    previous.daniel_setup.verify(tree, info['daniel_integration'].get('setup_companion'))
    for name in ('BUILD-INFO.json', 'installer/h024/payload.json', 'installer/components.json'):
        require((tree / name).stat().st_size <= 4194304, 'Installer metadata exceeds supported size')
    require(info.get('windows_gpu_verified') is False and info.get('stable_release_accepted') is False
            and info.get('fps_gain_verified') is False and info.get('fixture_build') is False,
            'Unexecuted acceptance or fixture claim differs')
    validation = info.get('release_validation', {})
    require(validation.get('installer_tested') is False and validation.get('physical_gpu_tested') is False,
            'Separate installer/GPU evidence cannot be invented inside assembly')
    return manifest


def assemble(args):
    output = args.out.resolve()
    common.assert_new_output(output)
    require(not output.is_relative_to(ROOT), 'Package output must be outside the source worktree')
    snapshot = frozen_source_snapshot(ROOT)
    payload = release_payload(snapshot)
    carrier_binary = args.carrier_build / carrier.NAME
    carrier_report = read(args.carrier_build / 'build-result.json')
    carrier.validate_build(carrier_binary, carrier_report, snapshot)
    # Release documents are checked before copying the large baseline.
    with tempfile.TemporaryDirectory(prefix='release236-doc-preflight-') as document_check:
        stage_release_docs(Path(document_check), snapshot)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='release236-', dir=output.parent) as temporary:
        work = Path(temporary)
        base = baseline.extract_archive(args.base_zip, work / 'base')
        base_manifest = verify_base(base)
        base_files = baseline.inventory(base, base_manifest)
        catalog = read(base / 'installer/components.json')
        revision, replacements, built_snapshot = legacy.collect_builds(args, catalog)
        require(same_json(snapshot, built_snapshot), 'Build source differs from the frozen assembly source')
        tests = read(args.tests)
        validate_cpu_report(tests, revision, args.tests.parent,
                            expected_source_digest=identity.snapshot_digest(snapshot))
        base_info = read(base / 'BUILD-INFO.json')
        dependencies, anr_lock = read(DEPENDENCY_LOCK), read(ANR_LOCK)
        require(same_json(base_info['upstream'], dependencies), 'Preserved dependency lock changed')
        tree = work / 'release'
        shutil.copytree(base, tree)
        preserve_history(base, tree)
        info, manifest = copy.deepcopy(base_info), copy.deepcopy(base_manifest)
        legacy.replace_binaries(tree, catalog, info, replacements, revision)
        stage_carrier(tree, catalog, manifest, carrier_binary, carrier_report, snapshot)
        labels = relabel_installer(base, tree)
        stage_release_docs(tree, snapshot)
        write(tree / 'installer/components.json', catalog)
        (tree / 'SOURCE_REVISION.txt').write_text(revision + '\n', encoding='ascii')
        shutil.copyfile(args.tests, tree / 'TEST-SONUCLARI.json')
        evidence = tree / EVIDENCE
        evidence.mkdir(parents=True, exist_ok=False)
        for role, (_, report, _) in replacements.items():
            write(evidence / (role + '-build.json'), report)
        write(evidence / (carrier.ROLE + '-build.json'), carrier_report)
        write(evidence / 'source-manifest.json', snapshot)
        write(evidence / 'upstream-lock.json', dependencies)
        write(evidence / 'anr-b20-lock.json', anr_lock)
        regression = evidence / 'cpu'; regression.mkdir()
        for step in tests['steps']:
            for field in ('script', 'log'):
                shutil.copyfile(args.tests.parent / step[field], regression / step[field])
        write(regression / 'results.json', tests)
        info.update(provenance(base_info))
        info.update(payload)
        info.update(installer_metadata(base_info, tree, labels))
        info.update(product='Lemmylevni ' + VERSION, product_version=VERSION, release_build=RELEASE_BUILD,
                    source_revision=revision, binary_source_revision=revision,
                    builds={**{role: report for role, (_, report, _) in replacements.items()}, carrier.ROLE: carrier_report},
                    source_ancestor=baseline.REVISION,
                    source_lineage=VERSION + ' from the byte-verified 2.3.1 full package; historical recovery limits retained',
                    base_release_validation=copy.deepcopy(base_info['release_validation']),
                    base_test_report_sha256=sha(base / 'TEST-SONUCLARI.json'),
                    test_report_sha256=sha(tree / 'TEST-SONUCLARI.json'),
                    runtime_rows=len(manifest['runtime']), regression_evidence_directory=(EVIDENCE / 'cpu').as_posix(),
                    installer_validation=VERIFY, fixture_build=False,
                    release_validation=dict(passed=True, scope='same-source CPU workflow and sealed package identity',
                        cpu_steps=len(tests['steps']), installer_tested=False,
                        installer_evidence='Separate final-package PowerShell matrix required',
                        game_tested=False, physical_gpu_tested=False),
                    windows_gpu_verified=False, fps_gain_verified=False, ghosting_elimination_verified=False,
                    release_channel=getattr(release,'RELEASE_CHANNEL','final'), stable_release_accepted=False)
        for name in ('BUILD-INFO.json', 'installer/h024/payload.json'):
            write(tree / name, info)
        manifest.update(version=VERSION, release_build=RELEASE_BUILD, source_revision=revision,
                        package_kind='full', base_release_manifest_sha256=baseline.MANIFEST_SHA256,
                        base_release_package_sha256=baseline.ARCHIVE_SHA256,
                        base_package_sha256=baseline.ARCHIVE_SHA256)
        legacy.seal(tree, manifest)
        verify_package(tree, snapshot, anr_lock)
        require(same_json(identity.source_snapshot(ROOT), snapshot), 'Source changed during assembly')
        legacy.support.require_source(revision)
        common.assert_new_output(output)
        tree.rename(output)
    print(json.dumps(dict(package=str(output), version=VERSION, source_revision=revision,
                          manifest_sha256=sha(output / baseline.MANIFEST), passed=True,
                          installer_tested=False, physical_gpu_tested=False)))


def main():
    parser = argparse.ArgumentParser(description=__doc__.replace('2.3.6', VERSION))
    for name in ('base-zip', 'core', 'host-build', 'dxgi-proxy-build', 'd3d9-proxy-build',
                 'opengl32-proxy-build', 'nr-runtime-build', 'carrier-build', 'tests', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    assemble(parser.parse_args())


if __name__ == '__main__':
    main()
