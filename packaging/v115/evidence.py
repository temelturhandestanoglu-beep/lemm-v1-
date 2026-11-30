"""Fail-closed 1.1.5 evidence, source, build, PE-version and ABI validation."""
from __future__ import annotations

import hashlib
import gzip
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE_REVISION = 'e5013a88ee12281b31d363ab5cf0125ae170d9ec'
BASE_TREE = '180d3ca838ea4b6e4832f648f0cf26d24f9da370'
VERSION = '1.1.5'
BUILD = 'release-1.1.5'
BRANCH = 'work/lemmylevni-1.1.5'

# User-confirmed inherited E2 completion: its attempt count was not recorded.
# This exception is pinned to one decision and the exact supplied continuation.
INHERITED_E2_COMMIT = '9ae86940869b3f30f6a79b954d5558e576a3ef60'
INHERITED_E2_PROVENANCE = {'kind': 'user_confirmed_continuation',
 'status': 'inherited_complete',
 'attempt_count': 'not_recorded',
 'source_path': 'docs/superpowers/evidence/2026-11-30-inherited-e2-115/ChatGPT-Devam-1.1.5-2.md',
 'source_sha256': '0eaa670a8dcb8ec7872c8601d0d6806747fce5ba68652b492e00d1704950f47a',
 'final_targeted_rerun_required': True,
 'final_cpu_required': True}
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


def integration_config():
    """Root completes and commits this config before any final-source acceptance."""
    return validate_integration(read(HERE / 'integration.json'))


def _acceptance_recorded_or_inherited(row):
    attempts = row.get('acceptance_attempts')
    if type(attempts) is int and 1 <= attempts <= 2:
        return True
    return (attempts is None and row.get('id') == 'E2'
            and row.get('decision_commit') == INHERITED_E2_COMMIT
            and row.get('acceptance_provenance') == INHERITED_E2_PROVENANCE)


def validate_inherited_sources(config, snapshot):
    """Bind the inherited exception to the real user document in frozen source."""
    for row in config['accepted_items']:
        if row.get('acceptance_attempts') is None:
            require(_acceptance_recorded_or_inherited(row), 'Unverified inherited acceptance')
            provenance = row['acceptance_provenance']
            require(snapshot.get('files', {}).get(provenance['source_path']) == provenance['source_sha256'],
                    'Committed inherited E2 continuation is absent or changed')


def validate_integration(config):
    require(config.get('schema') == 1 and config.get('ready') is True,
            'Final 1.1.5 integration is incomplete')
    require(type(config.get('e5_included')) is bool, 'Final integration needs an explicit E5 inclusion decision')
    items = config.get('accepted_items', [])
    expected = [row.get('id') for row in items]
    require(expected == [name for name in ['E1', 'E2', 'E3', 'E4', 'E5'] if name in expected]
            and expected[:2] == ['E1', 'E2'] and ('E5' in expected) == config['e5_included'],
            'Final integration accepted item order/E5 decision differs')
    omitted = config.get('omitted_items', [])
    require(sorted(expected + [row.get('id') for row in omitted]) == ['E1', 'E2', 'E3', 'E4', 'E5']
            and all(row.get('status') in ('rolled_back', 'blocked') and row.get('why') for row in omitted),
            'Final integration requires the real disposition of every omitted item')
    for row in items:
        require(re.fullmatch('[0-9a-f]{40}', str(row.get('decision_commit', ''))) is not None
                and _acceptance_recorded_or_inherited(row),
                'Final integration requires actual decision commits and acceptance attempts')
        require(isinstance(row.get('history_root'), str) and row['history_root'].startswith('docs/superpowers/evidence/')
                and isinstance(row.get('required_history'), list) and row['required_history'],
                'Final integration requires the committed RED/GREEN/equality evidence inventory')
    tests = config.get('final_tests', [])
    require([row.get('item') for row in tests] == expected + ['D'],
            'Final integration test list must cover every accepted item and version')
    for row in tests:
        safe_relative(row['script'])
        require(row['script'].startswith('tests/') and isinstance(row.get('arguments'), list)
                and all(isinstance(arg, str) for arg in row['arguments']),
                'Final integration requires exact test arguments')
        contract = row.get('contract')
        require(isinstance(contract, dict) and contract.get('equals')
                and (contract.get('collections') or (row['item'] == 'D' and contract.get('unittest_log'))),
                'Final integration requires explicit scalar and executed-case contracts')
        require(contract['equals'].get('passed') is True,
                'Final integration contract must require actual success')
    require(Path(config.get('base_directory', '')).is_absolute(), 'Final integration baseline path must be absolute')
    return config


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
    config = integration_config()
    repo = Path(repo).resolve()
    require(re.fullmatch('[0-9a-f]{40}', revision) is not None, 'Full committed revision required')
    git = lambda *args: subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()
    require(git('rev-parse', 'HEAD') == revision and git('branch', '--show-current') == BRANCH,
            'Expected the final isolated 1.1.5 branch and exact HEAD')
    require(not git('status', '--porcelain=v1', '--untracked-files=all'), 'Release source is not clean')
    require(revision != BASE_REVISION and subprocess.run(
        ['git', '-C', str(repo), 'merge-base', '--is-ancestor', BASE_REVISION, revision],
        capture_output=True).returncode == 0, 'Release must descend from exact 1.1.4 source')
    require(git('rev-parse', BASE_REVISION + '^{tree}') == BASE_TREE, 'Exact 1.1.4 base tree differs')
    identity = load('v115_source_identity', repo / 'packaging/h025/rebuild/source_identity.py')
    snapshot = identity.source_snapshot(repo)
    require(snapshot['revision'] == revision, 'Source snapshot revision differs')
    validate_inherited_sources(config, snapshot)
    return snapshot, git('rev-parse', 'HEAD^{tree}')


CPU_EVIDENCE_SUFFIXES = {'.json', '.jsonl', '.log', '.out', '.txt', '.trace', '.csv'}
CPU_MAX_INLINE_BYTES = 200_000


def cpu_blob(root, record, *, contents=False):
    """Verify stored bytes and their original uncompressed identity."""
    require(isinstance(record, dict) and record.get('encoding') in ('identity', 'gzip'),
            'CPU retained evidence encoding differs')
    require(all(type(record.get(key)) is int and record[key] >= 0
                for key in ('bytes', 'uncompressed_bytes'))
            and re.fullmatch('[0-9a-f]{64}', str(record.get('uncompressed_sha256', ''))) is not None,
            'CPU retained evidence identity missing')
    path = bound_file(root, record)
    require(path.stat().st_size == record['bytes'], 'CPU retained stored size differs')
    require(record['encoding'] == ('gzip' if record['uncompressed_bytes'] > CPU_MAX_INLINE_BYTES else 'identity'),
            'CPU retained evidence must compress large raw files')
    digest, length, data = hashlib.sha256(), 0, []
    opener = gzip.open if record['encoding'] == 'gzip' else open
    try:
        with opener(path, 'rb') as stream:
            while chunk := stream.read(1024 * 1024):
                length += len(chunk)
                require(length <= record['uncompressed_bytes'], 'CPU retained expansion exceeds recorded size')
                digest.update(chunk)
                if contents:
                    data.append(chunk)
    except (OSError, EOFError) as error:
        raise RuntimeError('CPU retained compressed evidence is invalid') from error
    require(length == record['uncompressed_bytes'] and digest.hexdigest() == record['uncompressed_sha256'],
            'CPU retained original byte identity differs')
    return path, b''.join(data) if contents else None


def validate_cpu_retained(root, row):
    """Return every verified retained artifact for the assembly copy inventory."""
    root = Path(root)
    retained = row.get('retained_evidence')
    require(isinstance(retained, dict) and retained.get('schema') == 1
            and retained.get('storage_scope') == 'release-only'
            and type(retained.get('file_count')) is int and retained['file_count'] >= 0
            and type(retained.get('source_bytes')) is int and retained['source_bytes'] >= 0,
            'CPU retained evidence manifest required')
    group = f"group-{row['index']:02d}"
    prefix = 'group-evidence/' + group + '/'
    manifest_ref = retained.get('manifest')
    require(isinstance(manifest_ref, dict), 'CPU retained manifest reference missing')
    expected_manifest = prefix + 'manifest.json' + ('.gz' if manifest_ref.get('encoding') == 'gzip' else '')
    require(manifest_ref.get('path') == expected_manifest, 'CPU retained manifest path differs')
    manifest_path, data = cpu_blob(root, manifest_ref, contents=True)
    manifest = json.loads(data)
    rows = manifest.get('files')
    require(manifest.get('schema') == 1 and manifest.get('group') == group
            and manifest.get('source_directory') == 'runner-temp/' + group
            and isinstance(rows, list) and len(rows) == retained['file_count'],
            'CPU retained manifest group or file count differs')
    files, sources, total = {manifest_ref['path']: manifest_path}, [], 0
    for record in rows:
        source = safe_relative(record.get('source', '')).as_posix()
        require(Path(source).suffix.lower() in CPU_EVIDENCE_SUFFIXES,
                'CPU retained artifact is not a result or log')
        encoding = record.get('encoding')
        expected = prefix + ('gzip/' if encoding == 'gzip' else 'plain/') + source
        if encoding == 'gzip':
            expected += '.gz'
        require(record.get('path') == expected and expected not in files,
                'CPU retained artifact path differs or is duplicated')
        path, _ = cpu_blob(root, record)
        files[expected] = path; sources.append(source); total += record['uncompressed_bytes']
    require(sources == sorted(set(sources)) and total == retained['source_bytes'],
            'CPU retained source inventory differs')
    directory = root / 'group-evidence' / group
    actual = []
    for path in directory.rglob('*'):
        require(not path.is_symlink(), 'Linked CPU retained artifact')
        if path.is_file():
            actual.append(path.relative_to(root).as_posix())
    require(set(actual) == set(files), 'CPU retained evidence has missing or extra files')
    return files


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
        files.update(validate_cpu_retained(path.parent, row))
    return report, files


def validate_decision(item):
    expected = {row['id']: row for row in integration_config()['accepted_items']}
    name = item.get('id')
    require(name in expected, 'Unknown or unaccepted terminal item')
    decision = expected[name]
    require(item.get('status') == 'applied' and item.get('acceptance_scope') == 'full'
            and item.get('limitations') == [], 'Only fully GREEN accepted items enter the package')
    require(item.get('decision_commit') == decision['decision_commit']
            and item.get('acceptance_attempts') == decision['acceptance_attempts'],
            'Exact decision commit/attempt count differs: ' + name)
    require(all(isinstance(item.get(key), str) and item[key].strip() for key in ('summary_tr', 'why')),
            'Actual terminal summary and reason required: ' + name)
    return name


def committed_hash(repo, revision, relative):
    safe_relative(relative)
    require(re.fullmatch('[0-9a-f]{40}', revision) is not None, 'Full historical commit required')
    result = subprocess.run(['git', '-C', str(repo), 'show', revision + ':' + relative], capture_output=True)
    require(result.returncode == 0, 'Historical evidence absent from decision commit: ' + relative)
    return hashlib.sha256(result.stdout).hexdigest()


def require_history_inventory(item, paths):
    decision = next(row for row in integration_config()['accepted_items'] if row['id'] == item['id'])
    expected = {decision['history_root'].rstrip('/') + '/' + name for name in decision['required_history']}
    require(expected == set(paths) and len(paths) == len(expected),
            'Exact committed terminal evidence inventory differs: ' + item['id'])


def validate_items(path, snapshot, tree, repo=None):
    """Recheck actual E executions and committed decision evidence on frozen source."""
    path = Path(path).resolve()
    config = integration_config()
    validate_inherited_sources(config, snapshot)
    report = read(path)
    require(report.get('schema') == 1 and report.get('fixture') is False
            and all(report.get(key) is True for key in
                    ('passed', 'source_unchanged', 'source_clean_before', 'source_clean_after'))
            and report.get('source_revision') == snapshot['revision'] and report.get('source_tree') == tree,
            'Final E-item clean source binding differs')
    require(report.get('source_manifest_sha256') == report.get('source_manifest_sha256_after') == snapshot_digest(snapshot),
            'Final item source snapshot differs')
    require(report.get('integration_sha256') == snapshot['files'].get('packaging/v115/integration.json')
            == sha(HERE / 'integration.json'), 'Committed integration config identity differs')
    original_root, source_root = execution_roots(report)
    python = absolute_identity(report.get('python_executable'), 'python_executable')
    runner = load('v115_verify_final_items', HERE / 'run_items.py')
    items = report.get('items', [])
    require([row.get('id') for row in items] == [row['id'] for row in config['accepted_items']],
            'Accepted final item inventory differs')
    files, acceptance = {path.name: path}, {}
    decisions = {row['id']: row for row in config['accepted_items']}
    for item in items:
        name = validate_decision(item)
        acceptance[name] = {key: item[key] for key in ('status', 'acceptance_scope', 'limitations', 'why')}
        if repo is not None:
            require(subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor',
                    item['decision_commit'], snapshot['revision']], capture_output=True).returncode == 0,
                    'Decision is not a final-source ancestor: ' + name)
        source_paths = []
        for ref in item.get('evidence', []):
            source = bound_file(path.parent, ref); files[ref['path']] = source
            relative = safe_relative(ref.get('source_path', '')).as_posix()
            require(relative.startswith(decisions[name]['history_root'].rstrip('/') + '/')
                    and ref.get('source_revision') == item['decision_commit']
                    and snapshot['files'].get(relative) == ref['sha256'], 'Historical evidence source binding differs')
            if repo is not None:
                require(committed_hash(repo, item['decision_commit'], relative) == ref['sha256'],
                        'Historical evidence differs from its decision commit')
            source_paths.append(relative)
        require_history_inventory(item, source_paths)
    specs = runner.test_specs(items)
    rows = report.get('commands', [])
    require(len(rows) == len(specs) and report.get('failed_commands') == 0,
            'Every accepted final test must run')
    for row, spec in zip(rows, specs):
        require(row.get('item') == spec['item'] and row.get('name') == spec['name']
                and row.get('passed') is True and type(row.get('exit_code')) is int and row['exit_code'] == 0
                and row.get('source_revision') == snapshot['revision'] and row.get('source_tree') == tree
                and row.get('script_sha256') == snapshot['files'].get(spec['script'])
                and row.get('cwd') == str(source_root), 'Final test execution identity differs')
        require(row.get('command') == runner.command_for(spec, source_root, original_root, python_executable=str(python)),
                'Final test command differs from committed integration contract')
        log = bound_file(path.parent, {'path': row['log'], 'sha256': row['log_sha256']}); files[row['log']] = log
        run_dir = path.parent / 'runs' / (spec['item'] + '-' + spec['name'])
        artifacts = row.get('artifacts', [])
        require(artifacts, 'Final test artifacts missing')
        for ref in artifacts:
            files[ref['path']] = bound_file(path.parent, ref)
        require({ref['path'] for ref in artifacts} ==
                {p.relative_to(path.parent).as_posix() for p in runner.artifact_paths(run_dir)},
                'Final test artifact inventory differs')
        observed = runner.validate_test_result(spec, run_dir, log, snapshot,
                   original_run_dir=original_root / 'runs' / (spec['item'] + '-' + spec['name']), tree=tree)
        require(row.get('result_validation') == observed, 'Final test validated result differs')
        receipt = bound_file(path.parent, {'path': spec['item'] + '-' + spec['name'] + '.receipt.json',
                                          'sha256': report['receipt_sha256'][spec['item'] + '-' + spec['name']]})
        require(read(receipt) == row, 'Final test execution receipt changed')
        files[receipt.name] = receipt
    for name in ('source-manifest.json', 'source-manifest-after.json', 'terminal-input.json'):
        ref = report['input_evidence'][name]; files[name] = bound_file(path.parent, ref)
    require(read(files['source-manifest.json']) == read(files['source-manifest-after.json']) == snapshot,
            'Final source snapshots differ')
    omitted = config['omitted_items']
    return report, files, {'status': 'APPLIED' if not omitted else 'PARTIAL',
            'applied_items': [row['id'] for row in items],
            'rolled_back_items': [row['id'] for row in omitted if row['status'] == 'rolled_back'],
            'blocked_items': [row['id'] for row in omitted if row['status'] == 'blocked'],
            'partial_items': [], 'item_acceptance': acceptance}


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
    require(expected == {'text': VERSION, 'fixed': [1, 1, 5, 0]},
            'Release requires fork version 1.1.5 and fixed PE version 1.1.5.0')
    header = (Path(repo) / versions.HEADER).read_text(encoding='utf-8')
    markers = re.findall(r'^[ \t]*#[ \t]*define[ \t]+VER_FORK_RELEASE_BUILD\b([^\r\n]*)$', header, re.M)
    require(len(markers) == 1 and markers[0].strip() == '"' + BUILD + '"',
            'Release build marker differs: expected exactly release-1.1.5')
    return expected


def validate_builds(repo, builds, snapshot, baseline_files, common):
    builds, repo = Path(builds).resolve(), Path(repo).resolve()
    require(not builds.is_relative_to(repo), 'Build outputs must be outside the source')
    versions = load('v115_pe_version', repo / 'tools/pe_version.py')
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
            recipe = load('v115_recipe_' + role.replace('-', '_'), repo / script)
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
            recipe = load('v115_native_recipe', repo / 'packaging/v110/build.py')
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
