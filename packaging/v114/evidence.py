"""Fail-closed 1.1.4 evidence, source, build, PE-version and ABI validation."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE_REVISION = '89d2bd934c325ad486161dc25aedabfd2e3c32d0'
BASE_TREE = 'ff0b7b071f729e697ae184292abfe79d776cefbc'
TERMINAL_DECISIONS = {
    'C1': ('applied', 1, 'c67826189226e1ae2fea0f1ff6ad90181f73319d'),
    'C2': ('applied', 2, 'b4c340913f96f1ff8377589b62de40b0307b41d4'),
    'C3': ('applied', 1, '0f5b81f4a64b3aa105d7ba49ac1c22fd4f0c2319'),
    'C4': ('applied', 2, '3a55a8ea63ba916fbafd7efb1ce11a595315b6e3'),
}
HISTORY_ROOTS = {name: 'docs/superpowers/evidence/2026-11-30-' + suffix + '/'
                 for name, suffix in [('C1', 'c1-corrected'), ('C2', 'c2-corrected'),
                                      ('C3', 'c3'), ('C4', 'c4')]}
REQUIRED_HISTORY = {
    'C1': ('README.md', 'red.json', 'green.json'),
    'C2': ('README.md', 'red/measure-results.json', 'red/hooks-results.json',
           'attempt-1/measure-results.json', 'attempt-1/hooks-results.json',
           'attempt-2/measure-results.json', 'attempt-2/hooks-results.json'),
    'C3': ('README.md', 'red/result.json', 'green/result.json',
           'overlay-red/results.json', 'overlay-green/results.json', 'overlay-green/compatibility.json'),
    'C4': ('README.md', 'attempt-1/results.json', 'attempt-2/colour-results.json',
           'attempt-2/config-results.json', 'red/baseline-red.json'),
}
CHROMA_ZERO_SHA256 = '76c57dcd17cd341af4d84a5c5e47962e82c77f3d9bb4836df524938e143b799c'
CHROMA_ZERO_BYTES = 524288
VERSION = '1.1.4'
BUILD = 'release-1.1.4'
BRANCH = 'work/lemmylevni-1.1.4'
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


def absolute_identity(value, label):
    """Validate a recorded POSIX path lexically; never consult its old filesystem."""
    require(isinstance(value, str) and value and '\\' not in value and '\x00' not in value,
            'Invalid recorded absolute path: ' + label)
    path = PurePosixPath(value)
    require(path.is_absolute() and path.parts[0] == '/' and len(path.parts) > 1
            and '..' not in path.parts and '.' not in path.parts and path.as_posix() == value,
            'Unsafe recorded absolute path: ' + label)
    return Path(value)


def execution_roots(report):
    original = absolute_identity(report.get('execution_root'), 'execution_root')
    source = absolute_identity(report.get('source_root'), 'source_root')
    require(not original.is_relative_to(source) and not source.is_relative_to(original),
            'Recorded evidence and source roots must be distinct')
    return original, source


def relocated_file(copy_root, original_root, value, digest=None):
    """Read only the copied artifact, using the original path as immutable identity."""
    original_root = absolute_identity(str(original_root), 'original evidence root')
    require(isinstance(value, str) and value, 'Missing actual test artifact path')
    if PurePosixPath(value).is_absolute():
        original = absolute_identity(value, 'original artifact')
        require(original.is_relative_to(original_root), 'Artifact escapes recorded execution root')
        relative = safe_relative(original.relative_to(original_root).as_posix())
    else:
        relative = safe_relative(value)
    copy_root = Path(copy_root)
    require(copy_root.is_dir() and not copy_root.is_symlink(), 'Copied evidence root missing or linked')
    root = copy_root.resolve()
    path = root / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root)
            and all(not parent.is_symlink() for parent in path.parents if parent != root and root in parent.parents),
            'Copied artifact missing, linked or outside evidence: ' + str(relative))
    if digest is not None:
        require(re.fullmatch('[0-9a-f]{64}', str(digest)) is not None and sha(path) == digest,
                'Copied artifact hash differs: ' + str(relative))
    return path


def frozen_source(repo, revision):
    repo = Path(repo).resolve()
    require(re.fullmatch('[0-9a-f]{40}', revision) is not None, 'Full committed revision required')
    git = lambda *args: subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()
    require(git('rev-parse', 'HEAD') == revision and git('branch', '--show-current') == BRANCH,
            'Expected the final isolated 1.1.4 branch and exact HEAD')
    require(not git('status', '--porcelain=v1', '--untracked-files=all'), 'Release source is not clean')
    require(revision != BASE_REVISION and subprocess.run(
        ['git', '-C', str(repo), 'merge-base', '--is-ancestor', BASE_REVISION, revision],
        capture_output=True).returncode == 0, 'Release must descend from exact 1.1.3 source')
    require(git('rev-parse', BASE_REVISION + '^{tree}') == BASE_TREE, 'Exact 1.1.3 base tree differs')
    identity = load('v114_source_identity', repo / 'packaging/h025/rebuild/source_identity.py')
    snapshot = identity.source_snapshot(repo)
    require(snapshot['revision'] == revision, 'Source snapshot revision differs')
    return snapshot, git('rev-parse', 'HEAD^{tree}')


def validate_cpu(path, snapshot, tree):
    path = Path(path).resolve()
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
    original_root, source_root = execution_roots(report)
    import yaml
    workflow = bound_file(path.parent, {'path': report.get('workflow_path', ''), 'sha256': report.get('workflow_sha256')})
    workflow_steps = [row for row in yaml.safe_load(workflow.read_bytes())['jobs']['test']['steps'] if 'run' in row]
    require([dict(index=index, name=row['name']) for index, row in enumerate(workflow_steps, 1)] == expected,
            'Recorded workflow group identities differ')
    files = {path.name: path, report['workflow_path']: workflow}
    for name in ('source-manifest.json', 'source-manifest-after.json'):
        source = path.parent / name
        require(source.is_file() and not source.is_symlink() and read(source) == snapshot, 'CPU recorded source snapshot differs')
        files[name] = source
    for row, workflow_step in zip(steps, workflow_steps):
        require(type(row.get('exit')) is int and row['exit'] == 0
                and isinstance(row.get('command'), list) and row['command']
                and row.get('started_utc') and row.get('finished_utc'), 'CPU group did not execute successfully')
        for kind in ('log', 'script'):
            evidence = bound_file(path.parent, {'path': row.get(kind, ''), 'sha256': row.get(kind + '_sha256')})
            files[row[kind]] = evidence
        require(row['script'] == f"{row['index']:02d}.sh" and row['log'] == f"{row['index']:02d}.log"
                and files[row['script']].read_bytes() == workflow_step['run'].encode('utf-8')
                and row['command'] == ['bash', str(original_root / row['script'])]
                and row.get('cwd') == str(source_root),
                'CPU group did not execute the exact recorded workflow command')
        receipt = path.parent / (f"{row['index']:02d}.receipt.json")
        require(receipt.is_file() and not receipt.is_symlink() and read(receipt) == row,
                'CPU execution receipt differs: ' + str(row['index']))
        files[receipt.name] = receipt
    return report, files


def validate_decision(item):
    name = item.get('id')
    require(name in TERMINAL_DECISIONS, 'Unknown terminal item')
    status, attempts, commit = TERMINAL_DECISIONS[name]
    require(item.get('status') == status, 'Current accepted terminal decision differs: ' + name)
    require(type(item.get('acceptance_attempts')) is int and item['acceptance_attempts'] == attempts,
            'Corrected-cycle acceptance attempts differ: ' + name)
    require(item.get('decision_commit') == commit, 'Exact decision commit differs: ' + name)
    require(item.get('acceptance_scope') == 'full' and item.get('limitations') == [],
            'All current C items require their recorded full source acceptance: ' + name)
    require(all(isinstance(item.get(key), str) and item[key].strip() for key in ('summary_tr', 'why')),
            'Terminal summary/why required: ' + name)
    require(not any(key in item for key in ('rollback', 'rollback_source', 'rollback_origin')),
            'Historical rollback must not be attached to the current accepted item: ' + name)
    return name


def committed_hash(repo, revision, relative):
    safe_relative(relative)
    require(re.fullmatch('[0-9a-f]{40}', revision) is not None, 'Full historical commit required')
    result = subprocess.run(['git', '-C', str(repo), 'show', revision + ':' + relative], capture_output=True)
    require(result.returncode == 0, 'Historical evidence absent from decision commit: ' + relative)
    return hashlib.sha256(result.stdout).hexdigest()


def require_history_inventory(item, paths):
    expected = {HISTORY_ROOTS[item['id']] + name for name in REQUIRED_HISTORY[item['id']]}
    require(expected <= set(paths), 'Actual terminal result inventory missing: ' + item['id'])


def validate_items(path, snapshot, tree, repo=None):
    """Require actual current C1-C4 decisions and separate fresh final regressions."""
    from types import SimpleNamespace
    path = Path(path).resolve()
    report = read(path)
    items = report.get('items', [])
    require([row.get('id') for row in items] == list(TERMINAL_DECISIONS),
            'Terminal items C1 through C4 are required exactly once in order')
    require(report.get('schema') == 1 and report.get('fixture') is False
            and report.get('passed') is True and report.get('source_unchanged') is True
            and report.get('source_clean_before') is True and report.get('source_clean_after') is True
            and report.get('source_revision') == snapshot['revision'] and report.get('source_tree') == tree,
            'Final C-item clean source binding differs')
    require(report.get('source_manifest_sha256') == report.get('source_manifest_sha256_after') == snapshot_digest(snapshot),
            'Final item source manifest differs')
    original_root, source_root = execution_roots(report)
    python_executable = absolute_identity(report.get('python_executable'), 'python_executable')
    files = {path.name: path}
    runner = load('v114_verify_final_items', HERE / 'run_items.py')
    acceptance = {}
    for item in items:
        name = validate_decision(item)
        acceptance[name] = {key: item[key] for key in ('status', 'acceptance_scope', 'limitations', 'why')}
        if repo is not None:
            require(subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor',
                                    item['decision_commit'], snapshot['revision']], capture_output=True).returncode == 0,
                    'Decision commit is not in final source: ' + name)
        refs = item.get('evidence', [])
        require(isinstance(refs, list) and refs, 'Actual terminal evidence required: ' + name)
        source_paths = []
        for ref in refs:
            source = bound_file(path.parent, ref); files[ref['path']] = source
            relative = ref.get('source_path', '')
            safe_relative(relative)
            require(relative.startswith(HISTORY_ROOTS[name]) and ref.get('source_revision') == item['decision_commit']
                    and snapshot['files'].get(relative) == ref['sha256'], 'Historical source binding differs: ' + name)
            if repo is not None:
                require(committed_hash(repo, item['decision_commit'], relative) == ref['sha256'],
                        'Historical evidence differs from decision commit: ' + relative)
            source_paths.append(relative)
        require(len(source_paths) == len(set(source_paths)), 'Duplicate historical evidence: ' + name)
        require_history_inventory(item, source_paths)
    specs = runner.test_specs(items)
    commands = report.get('final_commands', [])
    require(isinstance(commands, list) and [(row.get('item'), row.get('name')) for row in commands]
            == [(spec['item'], spec['name']) for spec in specs], 'Exact C1-C4 and version final-source regressions required')
    require(report.get('command_count') == report.get('passed_commands') == 7
            and report.get('failed_commands') == 0 and report.get('validated_passed_cases') == 158
            and report.get('validated_parity_comparisons') == 126,
            'Complete final command/case/parity totals required')
    baseline = report.get('chroma_zero_baseline', {})
    baseline_path = bound_file(path.parent, baseline); files[baseline['path']] = baseline_path
    require(baseline['sha256'] == CHROMA_ZERO_SHA256 and baseline_path.stat().st_size == CHROMA_ZERO_BYTES,
            'Pinned actual baseline zero-setting bytes differ')
    tool_inputs = report.get('tool_inputs', {})
    require(set(tool_inputs) == {'dxc', 'icd'}, 'Actual shader tool input inventory required')
    for key, record in tool_inputs.items():
        absolute_identity(record.get('path'), 'shader tool ' + key)
        require(re.fullmatch('[0-9a-f]{64}', str(record.get('sha256', ''))) is not None
                and type(record.get('bytes')) is int and record['bytes'] > 0,
                'Recorded shader tool identity invalid: ' + key)
    tool_ref = report.get('input_evidence', {}).get('tool-identities.json', {})
    tool_receipt = bound_file(path.parent, tool_ref);files[tool_ref['path']] = tool_receipt
    require(read(tool_receipt) == {'before': tool_inputs, 'after': tool_inputs, 'unchanged': True},
            'Actual before/after shader tool identities differ')
    options = SimpleNamespace(dxc=Path(tool_inputs['dxc']['path']), icd=Path(tool_inputs['icd']['path']))
    for row, spec in zip(commands, specs):
        require(row.get('source_revision') == snapshot['revision'] and row.get('source_tree') == tree
                and row.get('passed') is True and type(row.get('exit_code')) is int and row['exit_code'] == 0
                and row.get('script_sha256') == snapshot['files'].get(spec['script'])
                and row.get('expected_cases') == spec['expected_cases']
                and isinstance(row.get('command'), list) and row['command']
                and row.get('started_utc') and row.get('finished_utc'),
                'Final regression command did not successfully execute on frozen source')
        require(row.get('cwd') == str(source_root), 'Final regression recorded working directory differs')
        expected = runner.command_for(spec, source_root, original_root, options, python_executable=str(python_executable))
        require(row['command'] == expected, 'Final regression exact entrypoint/arguments differ')
        log = bound_file(path.parent, {'path': row.get('log', ''), 'sha256': row.get('log_sha256')})
        files[row['log']] = log
        receipt = path.parent / (row['item'] + '-' + row['name'] + '.receipt.json')
        require(receipt.is_file() and not receipt.is_symlink() and read(receipt) == row, 'Final regression receipt differs')
        files[receipt.name] = receipt
        artifacts = row.get('artifacts', [])
        require(isinstance(artifacts, list) and artifacts, 'Final test artifacts missing')
        names = []
        for ref in artifacts:
            files[ref['path']] = bound_file(path.parent, ref); names.append(ref['path'])
        require(len(names) == len(set(names)), 'Duplicate final test artifacts')
        run_dir = path.parent / 'runs' / (row['item'] + '-' + row['name'])
        required_result = run_dir / spec['result_filename']
        require(required_result.relative_to(path.parent).as_posix() in names, 'Final test result hash missing')
        for child in runner.artifact_paths(run_dir):
            require(child.relative_to(path.parent).as_posix() in names, 'Unbound final test artifact: ' + str(child))
        observed = runner.validate_test_result(spec, run_dir, log, snapshot,
                                               original_run_dir=original_root / 'runs' / (row['item'] + '-' + row['name']))
        require(all(row.get(key) == value for key, value in observed.items()), 'Final test result metrics differ')
    for name in ('source-manifest.json', 'source-manifest-after.json', 'terminal-input.json'):
        record = report.get('input_evidence', {}).get(name, {})
        files[name] = bound_file(path.parent, record)
    require(read(files['source-manifest.json']) == read(files['source-manifest-after.json']) == snapshot,
            'Recorded final source snapshots differ')
    return report, files, {'status': 'APPLIED', 'applied_items': list(TERMINAL_DECISIONS),
                          'rolled_back_items': [], 'blocked_items': [], 'partial_items': [],
                          'item_acceptance': acceptance}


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
    require(expected == {'text': VERSION, 'fixed': [1, 1, 4, 0]},
            'Release requires fork version 1.1.4 and fixed PE version 1.1.4.0')
    header = (Path(repo) / versions.HEADER).read_text(encoding='utf-8')
    markers = re.findall(r'^[ \t]*#[ \t]*define[ \t]+VER_FORK_RELEASE_BUILD\b([^\r\n]*)$', header, re.M)
    require(len(markers) == 1 and markers[0].strip() == '"' + BUILD + '"',
            'Release build marker differs: expected exactly release-1.1.4')
    return expected


def validate_builds(repo, builds, snapshot, baseline_files, common):
    builds, repo = Path(builds).resolve(), Path(repo).resolve()
    require(not builds.is_relative_to(repo), 'Build outputs must be outside the source')
    versions = load('v114_pe_version', repo / 'tools/pe_version.py')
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
            recipe = load('v114_recipe_' + role.replace('-', '_'), repo / script)
            expected_sources = recipe.source_hashes(repo, role) if role in ('dxgi', 'd3d9', 'opengl32') else recipe.local_sources(repo)
            require(report.get('source_sha256') == report.get('source_sha256_after') == expected_sources
                    and all(snapshot['files'].get(name) == value for name, value in expected_sources.items()),
                    'Transitive build-source manifest differs: ' + role)
        if role in ('core', 'nr', 'native'):
            require(report.get('compiled_translation_units') == {'core': 285, 'nr': 7, 'native': 42}[role],
                    'Clean compile unit inventory differs: ' + role)
        if role == 'core':
            require(all(report.get(key, {}).get('passed') is True
                        for key in ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders')),
                    'Embedded core shader rebuild evidence missing')
        if role == 'native':
            require(report.get('release_evidence') is True and report.get('source_built_native_routes') is True,
                    'Native release routes were not fully built')
            recipe = load('v114_native_recipe', repo / 'packaging/v110/build.py')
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
