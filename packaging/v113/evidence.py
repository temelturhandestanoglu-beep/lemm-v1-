"""Fail-closed 1.1.3 evidence, source, build, PE-version and ABI validation."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE_REVISION = '13618158c033429e921c77a0c854d4480dc97499'
VERSION = '1.1.3'
BUILD = 'release-1.1.3'
BRANCH = 'work/lemmylevni-1.1.3'
ROLE_PATHS = {
    'core': ('opennr/OptiScaler.dll',),
    'nr': ('opennr/MochizukiNrRuntime.dll',),
    'native': ('opennr/MochizukiNative.dll',),
    'host': ('opennr/x86/OptiScalerDx9Host.exe',),
    'dxgi': ('opennr/x86/dxgi.dll',),
    'd3d9': ('opennr/x86/d3d9.dll',),
    'opengl32': ('opennr/x86/opengl32.dll',),
    'daniel-carrier': ('opennr/OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll',),
    'present_probe': ('opennr/nr_present_probe.exe',),
    'nr-replay': ('Olcum-Araclari/NR-TEKRAR.exe', 'Teshis/NR-Tekrar/NR-TEKRAR.exe'),
}
BUILD_FILES = {
    'core': 'core/OptiScaler.dll', 'nr': 'nr/MochizukiNrRuntime.dll',
    'native': 'native/MochizukiNative.dll', 'host': 'host/OptiScalerDx9Host.exe',
    'dxgi': 'dxgi/dxgi.dll', 'd3d9': 'd3d9/d3d9.dll', 'opengl32': 'opengl32/opengl32.dll',
    'daniel-carrier': 'daniel-carrier/amd_fidelityfx_dx12.dll',
    'present_probe': 'native/nr_present_probe.exe', 'nr-replay': 'nr-replay/NR-TEKRAR.exe',
}
SCRIPTS = {
    'core': 'packaging/h025/rebuild/build-optiscaler-cross.py',
    'nr': 'packaging/h025/rebuild/build-mochizuki-cross.py',
    'native': 'tools/build-mochizuki-native-cross.py',
    'host': 'tools/build-dx9-host-cross.py', 'dxgi': 'tools/build-dxgi-proxy-cross.py',
    'd3d9': 'tools/build-dxgi-proxy-cross.py', 'opengl32': 'tools/build-dxgi-proxy-cross.py',
    'daniel-carrier': 'packaging/v236/carrier.py',
    'nr-replay': 'tools/build-nr-replay-cross.py',
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def snapshot_digest(snapshot):
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def safe_relative(name):
    require(isinstance(name, str) and name and '\\' not in name and '\x00' not in name,
            'Unsafe evidence path')
    path = PurePosixPath(name)
    require(not path.is_absolute() and all(part not in ('', '.', '..') for part in path.parts)
            and path.as_posix() == name and ':' not in name, 'Unsafe evidence path')
    return path


def bound_file(root, record):
    relative = safe_relative(record.get('path', ''))
    root = Path(root).resolve()
    path = root / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root)
            and all(not parent.is_symlink() for parent in path.parents if parent != root and root in parent.parents),
            'Missing or linked evidence file: ' + str(relative))
    require(re.fullmatch('[0-9a-f]{64}', str(record.get('sha256', ''))) is not None
            and sha(path) == record['sha256'], 'Evidence hash differs: ' + str(relative))
    return path


def frozen_source(repo, revision):
    repo = Path(repo).resolve()
    require(re.fullmatch('[0-9a-f]{40}', revision) is not None, 'Full committed revision required')
    git = lambda *args: subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()
    require(git('rev-parse', 'HEAD') == revision and git('branch', '--show-current') == BRANCH,
            'Expected the final isolated 1.1.3 branch and exact HEAD')
    require(not git('status', '--porcelain=v1', '--untracked-files=all'), 'Release source is not clean')
    require(revision != BASE_REVISION and subprocess.run(
        ['git', '-C', str(repo), 'merge-base', '--is-ancestor', BASE_REVISION, revision],
        capture_output=True).returncode == 0, 'Release must descend from exact 1.1.2 source')
    identity = load('v113_source_identity', repo / 'packaging/h025/rebuild/source_identity.py')
    snapshot = identity.source_snapshot(repo)
    require(snapshot['revision'] == revision, 'Source snapshot revision differs')
    return snapshot, git('rev-parse', 'HEAD^{tree}')


def validate_cpu(path, snapshot, tree):
    path = Path(path)
    report = read(path)
    expected = read(HERE / 'cpu_group_ids.json')
    steps = report.get('steps', [])
    require(len(steps) == len(expected) == 53
            and [{key: row.get(key) for key in ('index', 'name')} for row in steps] == expected,
            'Exactly all 53 CPU workflow groups are required')
    require(report.get('passed') is True and report.get('fixture') is False
            and report.get('passed_groups') == 53 and report.get('failed_groups') == 0
            and report.get('skipped_groups') == 0
            and report.get('source_revision') == snapshot['revision'] and report.get('source_tree') == tree
            and all(report.get(key) is True for key in ('source_unchanged', 'source_clean_before', 'source_clean_after')),
            'Final same-source all-green CPU evidence required')
    require(report.get('source_manifest_sha256') == report.get('source_manifest_sha256_after') == snapshot_digest(snapshot)
            and report.get('workflow_sha256') == snapshot['files'].get('.github/workflows/birim-testleri.yml'),
            'CPU source snapshot or workflow identity differs')
    files = {path.name: path}
    for row in steps:
        require(type(row.get('exit')) is int and row['exit'] == 0
                and isinstance(row.get('command'), list) and row['command']
                and row.get('started_utc') and row.get('finished_utc'), 'CPU group did not execute successfully')
        for kind in ('log', 'script'):
            evidence = bound_file(path.parent, {'path': row.get(kind, ''), 'sha256': row.get(kind + '_sha256')})
            files[row[kind]] = evidence
        receipt = path.parent / (f"{row['index']:02d}.receipt.json")
        require(receipt.is_file() and not receipt.is_symlink() and read(receipt) == row,
                'CPU execution receipt differs: ' + str(row['index']))
        files[receipt.name] = receipt
    return report, files


def validate_items(path, snapshot, tree, repo=None):
    """Validate terminal B1..B7 decisions and final executed tests, not success assertions alone."""
    path = Path(path)
    report = read(path)
    items = report.get('items', [])
    require([row.get('id') for row in items] == ['B' + str(i) for i in range(1, 8)],
            'Terminal items B1 through B7 are required exactly once in order')
    require(report.get('passed') is True and report.get('source_unchanged') is True
            and report.get('source_revision') == snapshot['revision'] and report.get('source_tree') == tree,
            'Final B-item source binding differs')
    files = {path.name: path}
    applied, reverted, partial = [], [], []
    acceptance = {}
    for item in items:
        name = item['id']
        require(item.get('status') in ('applied', 'rolled_back') and isinstance(item.get('summary_tr'), str)
                and item['summary_tr'].strip(), 'Missing terminal decision: ' + name)
        scope, limitations = item.get('acceptance_scope'), item.get('limitations')
        require(scope in ('full', 'partial'), 'Missing or invalid acceptance scope: ' + name)
        require(isinstance(limitations, list)
                and all(isinstance(value, str) and value.strip() for value in limitations),
                'Explicit limitation list with nonempty strings required: ' + name)
        require(isinstance(item.get('why'), str) and item['why'].strip(),
                'Acceptance why explanation required: ' + name)
        require(bool(limitations) == (scope == 'partial'),
                'Acceptance scope and limitation list disagree: ' + name)
        require(item['status'] != 'rolled_back' or scope == 'partial',
                'Rolled-back item cannot claim full acceptance scope: ' + name)
        if scope == 'partial':
            partial.append(name)
        acceptance[name] = {key: item[key] for key in ('status', 'acceptance_scope', 'limitations', 'why')}
        require(type(item.get('acceptance_attempts')) is int and 1 <= item['acceptance_attempts'] <= 2,
                'At most two actual acceptance attempts are permitted: ' + name)
        commit = item.get('decision_commit', '')
        require(re.fullmatch('[0-9a-f]{40}', commit) is not None, 'Decision commit missing: ' + name)
        if repo is not None:
            require(subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor', commit, snapshot['revision']],
                                   capture_output=True).returncode == 0, 'Decision commit is not in final source: ' + name)
        refs = item.get('evidence', [])
        require(refs, 'Actual acceptance evidence required: ' + name)
        for ref in refs:
            source = bound_file(path.parent, ref); files[ref['path']] = source
        if item['status'] == 'applied':
            applied.append(name)
        else:
            reverted.append(name)
            rollback = item.get('rollback', {})
            source = bound_file(path.parent, rollback); files[rollback['path']] = source
            proof = read(source)
            require(proof.get('passed') is True and proof.get('revert_verified') is True,
                    'Rolled-back item lacks verified revert evidence: ' + name)
    commands = report.get('final_commands', [])
    require(isinstance(commands, list) and set(applied) <= {row.get('item') for row in commands},
            'Every applied item requires an actual final-source acceptance command')
    for row in commands:
        require(row.get('item') in applied and row.get('source_revision') == snapshot['revision']
                and row.get('source_tree') == tree and type(row.get('exit_code')) is int and row['exit_code'] == 0
                and isinstance(row.get('command'), list) and row['command']
                and row.get('started_utc') and row.get('finished_utc'),
                'Final item command did not successfully execute on the frozen source')
        source = bound_file(path.parent, {'path': row.get('log', ''), 'sha256': row.get('log_sha256')})
        files[row['log']] = source
    return report, files, {'status': 'PARTIAL' if partial or reverted else 'APPLIED',
                          'applied_items': applied, 'rolled_back_items': reverted,
                          'partial_items': partial, 'item_acceptance': acceptance}


def command_records(directory, report):
    if isinstance(report.get('command_results'), dict):
        rows = list(report['command_results'].values())
    elif isinstance(report.get('commands'), list):
        rows = report['commands']
    else:
        path = directory / 'commands.json'
        require(path.is_file() and not path.is_symlink(), 'Complete build command journal required')
        rows = read(path)
    require(isinstance(rows, list) and rows and all(isinstance(row, dict)
            and type(row.get('exit_code')) is int and row['exit_code'] == 0 for row in rows),
            'Every clean build command must have its actual zero exit code')
    return rows


def release_version(repo, versions):
    expected = versions.read_version(repo)
    require(expected == {'text': VERSION, 'fixed': [1, 1, 3, 0]},
            'Release requires fork version 1.1.3 and fixed PE version 1.1.3.0')
    header = (Path(repo) / versions.HEADER).read_text(encoding='utf-8')
    markers = re.findall(r'^[ \t]*#[ \t]*define[ \t]+VER_FORK_RELEASE_BUILD\b([^\r\n]*)$', header, re.M)
    require(len(markers) == 1 and markers[0].strip() == '"' + BUILD + '"',
            'Release build marker differs: expected exactly release-1.1.3')
    return expected


def validate_builds(repo, builds, snapshot, baseline_files, common):
    builds, repo = Path(builds).resolve(), Path(repo).resolve()
    require(not builds.is_relative_to(repo), 'Build outputs must be outside the source')
    versions = load('v113_pe_version', repo / 'tools/pe_version.py')
    expected_version = release_version(repo, versions)
    digest = snapshot_digest(snapshot)
    identities, reports, binaries, evidence_files = {}, {}, {}, {}
    for role, script in SCRIPTS.items():
        resource = {'core': 'OptiScaler/OptiScaler.rc',
                    'daniel-carrier': 'OptiScaler/dlssnr/transport/DanielNrFfxIdentity.rc.in'}.get(role, versions.TEMPLATE)
        version_sources = versions.source_hashes(repo, resource)
        binary = builds / BUILD_FILES[role]
        directory = binary.parent
        report_file = directory / 'build-result.json'
        require(report_file.is_file() and not report_file.is_symlink(), 'Missing clean build report: ' + role)
        report = read(report_file)
        require(all(report.get(key) is True for key in ('passed', 'full_clean_build', 'source_matches_revision', 'source_unchanged'))
                and all(report.get(key) is not True for key in ('fixture', 'fixture_build', 'fixture_payload', 'development'))
                and report.get('controlled_incremental_rebuild') in (None, False)
                and report.get('source_revision') == snapshot['revision']
                and report.get('build_script_sha256') == snapshot['files'].get(script),
                'Same-source full clean build required: ' + role)
        command_records(directory, report)
        require(binary.is_file() and not binary.is_symlink(), 'Missing regular built binary: ' + role)
        actual = common.file_identity(binary)
        require(all(report.get(key) == actual[key] for key in ('bytes', 'sha256')),
                'Build output hash differs: ' + role)
        if role in ('core', 'nr', 'native', 'daniel-carrier'):
            require(report.get('source_manifest_sha256') == report.get('source_manifest_sha256_after') == digest,
                    'Complete build snapshot differs: ' + role)
        else:
            recipe = load('v113_recipe_' + role.replace('-', '_'), repo / script)
            expected_sources = recipe.source_hashes(repo, role) if role in ('dxgi', 'd3d9', 'opengl32') else recipe.local_sources(repo)
            require(report.get('source_sha256') == report.get('source_sha256_after') == expected_sources
                    and all(snapshot['files'].get(name) == value for name, value in expected_sources.items()),
                    'Transitive build-source manifest differs: ' + role)
        if role in ('core', 'nr', 'native'):
            require(report.get('compiled_translation_units') == {'core': 284, 'nr': 7, 'native': 42}[role],
                    'Clean compile unit inventory differs: ' + role)
        if role == 'core':
            require(all(report.get(key, {}).get('passed') is True
                        for key in ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders')),
                    'Embedded core shader rebuild evidence missing')
        if role == 'native':
            require(report.get('release_evidence') is True and report.get('source_built_native_routes') is True,
                    'Native release routes were not fully built')
            recipe = load('v113_native_recipe', repo / 'packaging/v110/build.py')
            recipe.validate_recipe(report, 'native')
        require(report.get('version_source_sha256') == version_sources
                and all(snapshot['files'].get(name) == value for name, value in version_sources.items()),
                'Version source provenance differs: ' + role)
        actual_version = versions.verify_pe(binary, expected_version)
        require(report.get('pe_version') == actual_version, 'PE version report differs: ' + role)
        for relative in ROLE_PATHS[role]:
            baseline = baseline_files[relative]
            require(actual['architecture'] == baseline['architecture']
                    and actual['exports_sha256'] == baseline['exports_sha256'], 'ABI or architecture changed: ' + relative)
            identities[relative] = actual
        reports[role], binaries[role] = report, binary
        for evidence in directory.iterdir():
            if evidence.is_file() and not evidence.is_symlink() and evidence.suffix in ('.json', '.log'):
                evidence_files[role + '/' + evidence.name] = evidence
    probe = builds / BUILD_FILES['present_probe']
    actual = common.file_identity(probe)
    record = reports['native'].get('present_probe', {})
    actual_version = versions.verify_pe(probe, expected_version)
    require(all(record.get(key) == actual[key] for key in ('bytes', 'sha256'))
            and reports['native'].get('present_probe_sha256') == actual['sha256']
            and record.get('pe_version') == actual_version, 'Owned native probe provenance differs')
    for relative in ROLE_PATHS['present_probe']:
        require(actual['architecture'] == baseline_files[relative]['architecture']
                and actual['exports_sha256'] == baseline_files[relative]['exports_sha256'], 'Probe ABI differs')
        identities[relative] = actual
    binaries['present_probe'] = probe
    reports['present_probe'] = dict(record, passed=True, full_clean_build=True,
                                   source_revision=snapshot['revision'], parent_build='native',
                                   source_matches_revision=True, source_unchanged=True,
                                   parent_build_sha256=sha(builds / 'native/build-result.json'))
    return identities, reports, binaries, evidence_files
