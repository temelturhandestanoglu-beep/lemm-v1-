#!/usr/bin/env python3
"""Seal fresh gates after the reviewed Windows-header fix, retaining prior failures."""
import argparse
import datetime
import hashlib
import importlib.util
import json
import re
from pathlib import Path
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Validation requires active Python assertions.')

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'storage-winheaders-validation'
REPO = ROOT / 'lemmylevni-storage-winheaders'
PACKAGE = OUT / 'internal-package'
PRIOR_OUT = ROOT / 'storage-vulkan-validation'
PRIOR_REPO = ROOT / 'lemmylevni-storage-roots'
HEADER_BASE_REV = '6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739'
HEADER_BASE_TREE = '4cdb2c5c05b26ac3b9e900de02893b858e6f82f9'
NATIVE_REV = '59b2160d596caa6050e85a92b13043108a278688'
PREVIOUS_REV = 'a7629f2a347b798b859a03c217f78bda9efd4131'
PREVIOUS_TREE = '8021f906974c045d8b7d34d722fb89efdadc2c16'

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def ref(path):
    return dict(path=str(path.relative_to(ROOT)), bytes=path.stat().st_size, sha256=sha(path))

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--revision', required=True)
a = p.parse_args()
assert not (OUT / 'VALIDATION.json').exists() and not (OUT / 'VALIDATION.json').is_symlink()
def git(*args):
    return subprocess.check_output(['git', '-C', str(REPO), *args], text=True).strip()
assert git('rev-parse', 'HEAD') == a.revision and not git('status', '--porcelain')
assert git('rev-list', '--parents', '-n', '1', 'HEAD').split() == [a.revision, HEADER_BASE_REV]
subprocess.run(['git', '-C', str(REPO), 'merge-base', '--is-ancestor', PREVIOUS_REV, a.revision], check=True)
tree = git('rev-parse', 'HEAD^{tree}')
identity = load('storage_winheaders_identity', REPO / 'packaging/h025/rebuild/source_identity.py')
snapshot = identity.source_snapshot(REPO)
digest = identity.snapshot_digest(snapshot)
frozen_path = OUT / 'SOURCE-IDENTITY.json'
assert frozen_path.is_file() and not frozen_path.is_symlink()
frozen = read(frozen_path)
assert frozen['source_revision'] == snapshot['revision'] == a.revision
assert frozen['source_tree'] == tree and frozen['source_clean'] is True
assert frozen['source_manifest_sha256'] == digest
assert type(frozen['source_files']) is int and frozen['source_files'] == len(snapshot['files'])
gates = read(OUT / 'GATE-RUN.json')
assert gates['source_revision'] == gates['final_source_revision'] == a.revision
assert gates['source_tree'] == tree and gates['passed'] and gates['final_source_clean']
assert len(gates['records']) == 9 and all(r['status'] == 'passed' and r['exit_code'] == 0 for r in gates['records'])
assert {r['role'] for r in gates['records']} == {'cpu', 'core', 'nr-runtime', 'host', 'dxgi', 'd3d9', 'opengl32', 'internal-package', 'installer-matrix'}
assert gates['runner_sha256'] == sha(OUT / 'delivery-tools/run-new-source-gates.py')
assert gates['source_identity_sha256'] == sha(frozen_path) and gates['source_manifest_sha256'] == digest
controller_sha = sha(ROOT / 'release20-evidence/delivery-tools/run-build-controller.py')
for item in gates['records']:
    controller_path = OUT / 'controllers' / (item['role'] + '.json')
    assert item['controller'] == str(controller_path.relative_to(ROOT))
    controller = read(controller_path)
    assert controller['target'] == item['role'] and controller['controller_sha256'] == controller_sha
    assert controller['source_revision'] == a.revision and controller['source_tree'] == tree
    assert controller['status'] == 'passed' and controller['exit_code'] == 0
    assert controller['cwd'] == str(REPO) and controller['cancellation_requested'] is False
builder = load('storage_winheaders_package', REPO / 'packaging/v20/build.py')
builder.verify_base(ROOT / 'v2-package-inputs/base164/Lemmylevni-1.6.4')
manifest = builder.verify_package(PACKAGE, a.revision, builder.read(REPO / 'packaging/v20/anr-b20.json'))
info = read(PACKAGE / 'BUILD-INFO.json')
assert info['source_revision'] == info['binary_source_revision'] == a.revision
assert not info['stable_release_accepted']
assert info['daniel_integration']['runtime_bundled'] is False
assert info['daniel_integration']['user_runtime_updated'] is False
cpu = read(OUT / 'cpu/results.json')
assert sha(PACKAGE / 'TEST-SONUCLARI.json') == sha(OUT / 'cpu/results.json')
builder.validate_cpu_report(cpu, a.revision, OUT / 'cpu', expected_source_digest=digest)
assert len(cpu['steps']) == 13
selection_path = OUT / 'cpu/runner-temp/model-selection/results.json'
selection = read(selection_path)
selection_script = REPO / 'packaging/v20/test_model_selection.py'
sys.path.insert(0, str(selection_script.parent))
try:
    expected_selection_cases = load('storage_winheaders_selection_cases', selection_script).cases()
finally:
    sys.path.pop(0)
expected_case_names = [case['name'] for case in expected_selection_cases]
assert len(expected_case_names) == len(set(expected_case_names)) == 79
assert [case['name'] for case in selection['cases']] == expected_case_names
assert [case['expected'] for case in selection['cases']] == json.loads(json.dumps(expected_selection_cases))
assert selection['passed'] is True and all(c['passed'] is True and c['exit'] == 0 for c in selection['cases'])
assert selection['controlled_model_and_executable_hashes'] is True
assert selection['native_tools'] == 'owned POSIX process stand-ins'
assert set(selection['tested_scripts']) == {'assets.ps1', 'components.ps1', 'model-aliases.ps1', 'model-selection.ps1'}
assert set(selection['shipped_ini_sha256']) == {'OptiScaler.ini', 'dlssnr-amd.ini'}
for name, expected in selection['shipped_ini_sha256'].items():
    assert sha(PACKAGE / 'opennr' / name) == expected
assert not selection['vendor_weights'] and not selection['windows'] and not selection['gpu'] and not selection['full_installer']
for name, observed in selection['tested_scripts'].items():
    assert sha(PACKAGE / 'installer/h024' / name) == observed
cpp_path = OUT / 'cpu/runner-temp/release20/mochi-models/results.json'
cpp = read(cpp_path)
assert cpp['passed'] and all(r['compile_exit'] == r['run_exit'] == 0 for r in cpp['results'])
assert len(cpp['results']) == 2 and {r['name'] for r in cpp['results']} == {'host', 'assets'}
assert cpp['windows_executed'] is False and cpp['gpu_executed'] is False
for path, expected in cpp['sources'].items():
    assert sha(REPO / path) == snapshot['files'][path] == expected
profile_headers = {'OptiScaler/dlssnr/backend/LemmylevniControls.h',
    'OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h',
    'OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h'}
assert profile_headers.issubset(cpp['sources'])
assert cpp['imgui_compile_exit'] == 0
host_log_path = cpp_path.parent / 'host-run.log'
host_result = re.findall(r'^RESULT ([0-9]+) passed, ([0-9]+) failed$', host_log_path.read_text(), re.MULTILINE)
assert len(host_result) == 1
host_passed, host_failed = map(int, host_result[0])
assert host_passed >= 111 and host_failed == 0
builds = []
for role, route in builder.ROUTES.items():
    report_path = OUT / role / 'build-result.json'
    report, controller = read(report_path), read(OUT / 'controllers' / (role + '.json'))
    binary = OUT / role / Path(route).name
    assert report['passed'] and report['source_revision'] == a.revision and report['source_unchanged']
    assert report['source_matches_revision'] and controller['source_tree'] == tree
    assert controller['source_revision'] == a.revision and controller['status'] == 'passed' and controller['exit_code'] == 0
    assert sha(binary) == report['sha256'] == sha(PACKAGE / route)
    assert binary.stat().st_size == report['bytes']
    raw = binary.read_bytes(); pe = struct.unpack_from('<I', raw, 0x3c)[0]
    assert raw[:2] == b'MZ' and raw[pe:pe+4] == b'PE\0\0'
    machine = struct.unpack_from('<H', raw, pe+4)[0]
    assert machine == (0x14c if role in builder.PROXIES else 0x8664)
    if role in ('core', 'nr-runtime'):
        assert report['full_clean_build'] and report['source_manifest_sha256'] == report['source_manifest_sha256_after'] == digest
    builds.append(dict(role=role, report=ref(report_path), bytes=report['bytes'], sha256=report['sha256'],
                       architecture='x86' if machine == 0x14c else 'x64', seconds=controller['elapsed_seconds']))
assert len(builds) == 6
installer_path = OUT / 'installer/results.json'
installer = read(installer_path)
assert installer['passed'] and installer['source_revision'] == a.revision and installer['powershell_executed']
assert not installer['windows_executed'] and installer['package_seal_unchanged']
assert installer['each_group_validates_full_input_inventory'] is True
assert installer['test_sha256'] == sha(REPO / 'packaging/v20/test_install.py')
assert installer['runner_sha256'] == sha(OUT / 'delivery-tools/run-installer-matrix.py')
cases = installer['cases']
assert len(cases) == len({c['name'] for c in cases}) == 34
assert {c['name'] for c in cases} == set(installer['expected_cases'])
assert all(c['passed'] for c in cases)
assert sum(c.get('applicable', True) for c in cases) == 30
assert sum(c.get('applicable') is False for c in cases) == 4
assert len(installer['commands']) == 82
assert sum(bool(c.get('rejected_before_write')) for c in cases) == 22
group_cases, group_commands = [], []
assert len(installer['groups']) == 4 and len({g['name'] for g in installer['groups']}) == 4
for group in installer['groups']:
    record = read(OUT / 'installer' / group['name'] / 'results.json')
    assert group['exit_code'] == 0 and record['passed'] and record['input_immutable']
    assert record['source_revision'] == a.revision and record['fixture_payload'] is False and record['powershell_executed'] is True
    group_cases.extend(record['cases'])
    group_commands.extend(dict(group=group['name'], **cmd) for cmd in record['commands'])
assert sorted(group_cases, key=lambda c: c['name']) == sorted(cases, key=lambda c: c['name'])
assert sorted(json.dumps(c, sort_keys=True) for c in group_commands) == sorted(json.dumps(c, sort_keys=True) for c in installer['commands'])
for name, expected in installer['input_identity'].items():
    assert sha(PACKAGE / name) == expected
for cmd in installer['commands']:
    negative = cmd['name'].startswith(('missing-', 'tampered-', 'mixed-'))
    assert (cmd['exit_code'] != 0) == negative
    assert (OUT / 'installer' / cmd['group'] / cmd['log']).is_file()
native_review_path = ROOT / 'native-clear-validation/FINAL-NATIVE-REVIEW.json'
assert sha(native_review_path) == '903360a94c4ac4cd947c0102a82504e5883cbe1e7a45d35df9e35cec02c8183e'
native_review = read(native_review_path)
native_manifest_path = ROOT / 'post20-review/native20-pending/ci/post20-native/source-manifest.json'
assert sha(native_manifest_path) == native_review['evidence']['source_manifest_sha256']
native_manifest = read(native_manifest_path)
assert native_manifest['source_commit'] == NATIVE_REV
assert native_review['production_commit'] == NATIVE_REV and native_review['run_id'] == 44783169065
assert native_review['production_tree'] == native_manifest['source_tree'] == '3e1563d9f9b9635b20c61072ceb594357b8f7ce8'
assert native_review['run_url'] == 'https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44783169065'
assert len(native_manifest['source_files']) == len({r['source_path'] for r in native_manifest['source_files']}) == 5
native_files = []
for row in native_manifest['source_files']:
    assert sha(REPO / row['source_path']) == row['source_sha256']
    native_files.append(dict(path=row['source_path'], sha256=row['source_sha256'], selection=row['selection']))
native_results = ROOT / 'post20-validation/windows/run5/results.json'
native = read(native_results)
assert sha(native_results) == native_review['evidence']['results_json_sha256']
assert native['source_commit'] == NATIVE_REV and native['pass'] and len(native['cases']) == 13
assert native['source_tree'] == native_review['production_tree']
assert {c['case'] for c in native['cases']} == set(native['expected_cases']) and len(native['expected_cases']) == 13
assert all(c['pass'] and c['exit_code'] == 0 and c['timed_out'] is False for c in native['cases'])
archive_refs = []
for name, expected in [('Lemmylevni-2.0.0-Tam-Kaynak.zip', '31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab'),
                       ('Lemmylevni-2.0.0-Tam-Paket.zip', '51b2f9289337f8620ae1dd7cc157af0d8e18f97ea1856f2b10b2a145256abbc3')]:
    path = ROOT / 'release20-delivery' / name
    assert sha(path) == expected
    archive_refs.append(ref(path))

# Preserve the prior completed profile regression record as historical evidence.
prior_validation_path = ROOT / 'profile-optimized-validation/VALIDATION.json'
assert sha(prior_validation_path) == 'c24a307932906bbc488fb1ebb3b903c024e6b0630ec8c463f6eac088cbf6c8c3'
prior_validation = read(prior_validation_path)
assert prior_validation['source_revision'] == PREVIOUS_REV
assert prior_validation['source_tree'] == PREVIOUS_TREE
assert prior_validation['available_source_gates_passed'] is True
# These historical source maps are checked against their own Git revisions,
# never against subsequently changed implementation bytes.
storage_red_dir = ROOT / 'continuation20/storage-root-followup'
storage_red = read(storage_red_dir / 'RESULT.json')
storage_red_manifest = read(storage_red_dir / 'MANIFEST.json')
assert storage_red['source_revision'] == storage_red_manifest['source_revision'] == '7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c'
assert storage_red['source_tree'] == storage_red_manifest['source_tree'] == git('rev-parse', storage_red['source_revision'] + '^{tree}')
assert storage_red['compile_exit'] == 0 and storage_red['run_exit'] == storage_red['expected_divergence_exit'] == 23
assert storage_red['divergence_reproduced'] is True and storage_red['product_failure_proven'] is False
assert set(storage_red_manifest['artifacts_sha256']) == {'AUDIT.md', 'RESULT.json', 'reproduce.py',
    'storage-root-probe.cpp', 'commands.json', 'compile.log', 'run.log'}
for name, expected in storage_red_manifest['artifacts_sha256'].items():
    assert sha(storage_red_dir / name) == expected
for name, expected in {**storage_red['source_sha256'], **storage_red_manifest['additional_audited_source_sha256']}.items():
    raw = subprocess.check_output(['git', '-C', str(REPO), 'show', storage_red['source_revision'] + ':' + name])
    assert hashlib.sha256(raw).hexdigest() == expected
vulkan_red_dir = ROOT / 'continuation20/vulkan-query-red'
vulkan_red = read(vulkan_red_dir / 'results.json')
assert vulkan_red['source_ref'] == PREVIOUS_REV and vulkan_red['compile_exit'] == 0
assert vulkan_red['passed'] == 7 and vulkan_red['total'] == len(vulkan_red['cases']) == 34
assert len({case['case'] for case in vulkan_red['cases']}) == 34
assert sum(c['exit_code'] == 0 for c in vulkan_red['cases']) == vulkan_red['passed']
assert sha(vulkan_red_dir / 'ffx-vulkan-query.cpp') == vulkan_red['generated_sha256']
for name, expected in vulkan_red['production_sha256'].items():
    raw = subprocess.check_output(['git', '-C', str(REPO), 'show', PREVIOUS_REV + ':' + name])
    assert hashlib.sha256(raw).hexdigest() == expected
for case in vulkan_red['cases']:
    assert (vulkan_red_dir / (case['case'] + '.log')).read_text() == case['output']

# Validate complete named-case membership as well as success; an empty or partial
# result collection cannot satisfy these two new CPU workflow gates.
def expected_cases(script):
    import ast
    module = ast.parse(script.read_text())
    main = next(node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == 'main')
    value = next(node.value for node in main.body if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == 'cases' for target in node.targets))
    cases = ast.literal_eval(value)
    assert cases and len(cases) == len(set(cases)) and all(isinstance(case, str) for case in cases)
    return cases

storage_path = OUT / 'cpu/runner-temp/release20/mochi-storage-roots/results.json'
storage = read(storage_path)
storage_cases = expected_cases(REPO / 'tests/test_mochizuki_storage_roots20.py')
assert len(storage_cases) >= 23 and storage['passed'] is True and storage['compile_exit'] == 0
assert [case['case'] for case in storage['cases']] == storage_cases
assert all(case['exit'] == 0 for case in storage['cases'])
assert storage['windows_executed'] is False and storage['gpu_executed'] is False
assert storage['generated_source_sha256'] == sha(storage_path.parent / 'storage-roots.cpp')
storage_required = {'OptiScaler/dlssnr/backend/LemmylevniControls.cpp',
    'OptiScaler/dlssnr/backend/LemmylevniControls.h', 'OptiScaler/dlssnr/DlssNr_Menu.cpp',
    'OptiScaler/dlssnr/backend/LmxxfBackend.cpp', 'OptiScaler/dlssnr/backend/NrEngineAssets.h',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h',
    'OptiScaler/dlssnr/backend/lmxxf_runtime/LmxxfNrApi.h',
    'tests/test_mochizuki_storage_roots20.py', 'tests/mochizuki_storage_roots20.cpp.in'}
assert storage_required.issubset(storage['sources'])
for name, expected in storage['sources'].items():
    assert sha(REPO / name) == snapshot['files'][name] == expected
storage_assertions = 0
storage_case_logs = []
for case in storage['cases']:
    log_path = storage_path.parent / (case['case'] + '.log')
    text = log_path.read_text()
    summaries = re.findall(r'^RESULT ([0-9]+) passed, ([0-9]+) failed$', text, re.MULTILINE)
    assert len(summaries) == 1
    passed_assertions, failed_assertions = map(int, summaries[0])
    assert passed_assertions > 0 and failed_assertions == 0
    assert len(re.findall(r'^PASS ', text, re.MULTILINE)) == passed_assertions
    assert case['command'] == [str(storage_path.parent / 'storage-roots'),
        str(storage_path.parent / 'files' / case['case']), case['case']]
    storage_assertions += passed_assertions
    storage_case_logs.append(ref(log_path))
assert storage_assertions >= 119

loader_path = OUT / 'cpu/runner-temp/release20/mochi-storage-loader/results.json'
loader = read(loader_path)
loader_script = REPO / 'tests/test_mochizuki_storage_loader20.py'
import ast
loader_module = ast.parse(loader_script.read_text())
loader_lists = [ast.literal_eval(node.iter) for node in ast.walk(loader_module)
    if isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id == 'mode']
assert len(loader_lists) == 1
loader_cases = loader_lists[0]
assert loader_cases == ['mismatch', 'relative', 'valid', 'unexpected-return']
assert loader['passed'] is True and loader['compile_exit'] == 0
assert [case['case'] for case in loader['cases']] == loader_cases
assert all(loader[key] is False for key in ('windows_executed', 'real_dll_executed', 'gpu_executed'))
assert loader['probe_sha256'] == sha(loader_script)
assert loader['generated_sha256'] == sha(loader_path.parent / 'storage-loader.cpp')
loader_required = {'OptiScaler/dlssnr/backend/LmxxfBackend.cpp', 'OptiScaler/Util.cpp',
    'OptiScaler/dlssnr/backend/LemmylevniControls.cpp',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h',
    'tests/test_mochizuki_storage_loader20.py', 'tests/test_mochizuki_storage_roots20.py'}
assert loader_required.issubset(loader['sources'])
for name, expected in loader['sources'].items():
    assert sha(REPO / name) == snapshot['files'][name] == expected
loader_keys = ('loads', 'lookups', 'GetApi', 'GetFeatures', 'GetControlDefaults', 'unloads')
loader_expected = {
    'mismatch': dict.fromkeys(loader_keys, 0),
    'relative': dict.fromkeys(loader_keys, 0),
    'valid': dict(zip(loader_keys, (1, 6, 1, 1, 1, 0))),
    'unexpected-return': dict(zip(loader_keys, (1, 0, 0, 0, 0, 1)))}
loader_case_logs = []
for case in loader['cases']:
    name = case['case']
    path = loader_path.parent / (name + '.log')
    assert case['exit'] == 0 and case['retry_policy'] is True and case['counts'] == loader_expected[name]
    assert case['command'] == [str(loader_path.parent / 'storage-loader'),
        str(loader_path.parent / 'cases' / name), name]
    assert path.read_text().strip() == case['output']
    words = case['output'].split()
    assert words[0] == name
    fields = dict(word.split('=', 1) for word in words[1:])
    assert len(words) == 10 and set(fields) == {*loader_keys, 'return', 'retry_policy', 'result'}
    assert {key: int(fields[key]) for key in loader_keys} == loader_expected[name]
    assert fields['result'] == 'PASS' and fields['retry_policy'] == '1'
    assert fields['return'] == ('1' if name == 'valid' else '0')
    loader_case_logs.append(ref(path))

loader_review_dir = PRIOR_REPO / '.superpowers/sdd/storage-roots-20261120'
loader_bindings_path = loader_review_dir / 'LOADER-HISTORICAL-BINDINGS.json'
loader_bindings = read(loader_bindings_path)
assert len(loader_bindings) == 4
for item in loader_bindings:
    path = loader_review_dir / (item['historical'] if 'historical' in item else item['red_report'])
    assert sha(path) == item['sha256']
loader_before = read(loader_review_dir / 'SOURCE-FREEZE-before-loader-fix.json')
assert loader_before['source_base_revision'] == PREVIOUS_REV
assert read(loader_review_dir / 'FINAL-REVIEW-IDENTITY-before-loader-fix.json')['approved'] is False
loader_probe = loader_review_dir / 'loader-closure-probe/probe.py'
loader_red_dir = loader_review_dir / 'loader-closure-red'
loader_green_dir = loader_review_dir / 'loader-closure-green'
loader_red, loader_green = read(loader_red_dir / 'results.json'), read(loader_green_dir / 'results.json')
assert loader_red['probe_sha256'] == loader_green['probe_sha256'] == sha(loader_probe) == \
    'efe7f13ec4bb935283a6c99115d47d09c07c090d6c09217d60195843a5f674e0'
for directory, report in ((loader_red_dir, loader_red), (loader_green_dir, loader_green)):
    assert report['compile_exit'] == 0
    assert report['windows_executed'] is False and report['real_dll_executed'] is False
    assert report['generated_sha256'] == sha(directory / 'loader-review.cpp')
    assert [case['case'] for case in report['cases']] == loader_cases
    for case in report['cases']:
        assert (directory / (case['case'] + '.log')).read_text().strip() == case['output']
        expected_exit = int(directory == loader_red_dir and case['case'] in ('mismatch', 'relative'))
        assert case['exit'] == expected_exit
        assert case['output'].endswith('result=' + ('FAIL' if expected_exit else 'PASS'))
for name, expected in loader_green['sources'].items():
    raw = subprocess.check_output(['git', '-C', str(REPO), 'show', HEADER_BASE_REV + ':' + name])
    assert hashlib.sha256(raw).hexdigest() == expected
for name, expected in loader_red['sources'].items():
    if name in loader_before['files']:
        assert expected == loader_before['files'][name]
    else:
        raw = subprocess.check_output(['git', '-C', str(REPO), 'show', PREVIOUS_REV + ':' + name])
        assert hashlib.sha256(raw).hexdigest() == expected

vulkan_path = OUT / 'cpu/runner-temp/release20/ffx-vulkan-query/results.json'
vulkan = read(vulkan_path)
vulkan_cases = expected_cases(REPO / 'tests/test_ffx_vulkan_query20.py')
assert len(vulkan_cases) > 34 and vulkan['compile_exit'] == 0
assert vulkan['passed'] == vulkan['total'] == len(vulkan_cases)
assert [case['case'] for case in vulkan['cases']] == vulkan_cases
assert all(case['exit_code'] == 0 for case in vulkan['cases'])
assert vulkan['source_ref'] is None and vulkan['asan_ubsan'] is True
assert all(vulkan[key] is False for key in ('leak_sanitizer', 'windows_executed',
    'gpu_executed', 'vendor_runtime_executed', 'production_bodies_changed_by_harness'))
assert vulkan['generated_sha256'] == sha(vulkan_path.parent / 'ffx-vulkan-query.cpp')
assert vulkan['fixture_sha256'] == sha(REPO / 'tests/ffx_vulkan_query20.cpp.in')
assert vulkan['runner_sha256'] == sha(REPO / 'tests/test_ffx_vulkan_query20.py')
assert {case['case'] for case in vulkan_red['cases']}.issubset(vulkan_cases)
vulkan_required = {'OptiScaler/upscalers/ffx/FFXFeature.cpp',
    'OptiScaler/upscalers/ffx/FFXFeature.h', 'OptiScaler/upscalers/ffx/FFXFeature_Vk.cpp',
    'OptiScaler/framegen/ffx/FSRFG_Vk.cpp', 'OptiScaler/Config.h'}
assert vulkan_required.issubset(vulkan['production_sha256'])
for name, expected in vulkan['production_sha256'].items():
    assert sha(REPO / name) == snapshot['files'][name] == expected
for case in vulkan['cases']:
    assert (vulkan_path.parent / (case['case'] + '.log')).read_text() == case['output']
    assert case['output'].strip() == 'PASS ' + case['case']

def verify_reference(row):
    path = ROOT / row['path']
    assert path.resolve() == path and path.is_file() and path.is_relative_to(ROOT)
    assert ref(path) == row
    return path

# Root records this after reading the final independent reviews and comparing
# every reviewed byte with the integrated commit; it cannot replace those reviews.
integration_path = OUT / 'INTEGRATION-REVIEW.json'
integration = read(integration_path)
assert integration['passed'] is True and integration['reviewer'] == '/root'
assert integration['source_revision'] == a.revision and integration['source_tree'] == tree
assert integration['source_base_revision'] == HEADER_BASE_REV
changed_paths = set(git('diff', '--name-only', HEADER_BASE_REV, a.revision).splitlines())
assert set(integration['files']) == changed_paths
for name, expected in integration['files'].items():
    assert sha(REPO / name) == snapshot['files'][name] == expected
diff_bytes = subprocess.check_output(['git', '-C', str(REPO), 'diff', '--binary', HEADER_BASE_REV, a.revision])
assert integration['diff_sha256'] == hashlib.sha256(diff_bytes).hexdigest()
prior_integration_path = verify_reference(integration['prior_integration'])
assert prior_integration_path == PRIOR_OUT / 'INTEGRATION-REVIEW.json'
assert sha(prior_integration_path) == '89a5e660f432f7caed2a5dd18ce8d310370b46573627cdba86b9b3e2af76b1ff'
prior_integration = read(prior_integration_path)
assert prior_integration['passed'] is True and prior_integration['reviewer'] == '/root'
assert prior_integration['source_revision'] == HEADER_BASE_REV and prior_integration['source_tree'] == HEADER_BASE_TREE
assert prior_integration['source_base_revision'] == PREVIOUS_REV
prior_changed = set(git('diff', '--name-only', PREVIOUS_REV, HEADER_BASE_REV).splitlines())
assert set(prior_integration['files']) == prior_changed
assert prior_integration['diff_sha256'] == hashlib.sha256(subprocess.check_output(
    ['git', '-C', str(REPO), 'diff', '--binary', PREVIOUS_REV, HEADER_BASE_REV])).hexdigest()
for name, expected in prior_integration['files'].items():
    raw = subprocess.check_output(['git', '-C', str(REPO), 'show', HEADER_BASE_REV + ':' + name])
    assert hashlib.sha256(raw).hexdigest() == expected
reviews = integration['independent_reviews']
assert len(reviews) == len({row['identity']['path'] for row in reviews}) == len({row['report']['path'] for row in reviews}) == 3
assert reviews[:2] == prior_integration['independent_reviews']
assert [row['role'] for row in reviews] == ['storage', 'vulkan', 'winheaders']
covered = set()
for reviewed in reviews:
    assert reviewed['approved'] is True and reviewed['reviewer'] != reviewed['implementer']
    historical = reviewed['role'] != 'winheaders'
    assert reviewed['source_base_revision'] == (PREVIOUS_REV if historical else HEADER_BASE_REV)
    verify_reference(reviewed['report'])
    identity_path = verify_reference(reviewed['identity'])
    original_identity = read(identity_path)
    assert original_identity['approved'] is True
    assert original_identity['source_base_revision'] == reviewed['source_base_revision']
    assert original_identity['reviewer'] == reviewed['reviewer']
    assert original_identity['files'] == reviewed['files']
    for name, expected in reviewed['files'].items():
        if historical:
            if name == '.github/workflows/birim-testleri.yml':
                continue  # Original component workflows precede the reviewed 6a92 merge.
            raw = subprocess.check_output(['git', '-C', str(REPO), 'show', HEADER_BASE_REV + ':' + name])
            assert hashlib.sha256(raw).hexdigest() == expected
            covered.add(name)
        else:
            assert sha(REPO / name) == snapshot['files'][name] == expected
assert prior_changed - {'.github/workflows/birim-testleri.yml'} <= covered
assert set(reviews[2]['files']) == changed_paths and reviews[2]['files'] == integration['files']
header_fix_dir = ROOT / 'continuation20/storage-winheaders'
assert verify_reference(reviews[2]['report']) == header_fix_dir / 'FINAL-REVIEW.md'
assert verify_reference(reviews[2]['identity']) == header_fix_dir / 'FINAL-REVIEW-IDENTITY.json'
header_review = read(header_fix_dir / 'FINAL-REVIEW-IDENTITY.json')
assert header_review['findings'] == [] and header_review['implementer'] == reviews[2]['implementer']
assert header_review['review_sha256'] == sha(header_fix_dir / 'FINAL-REVIEW.md')
assert all(value is False for value in header_review['limits'].values())
import yaml
workflow = '.github/workflows/birim-testleri.yml'
integrated_workflow = subprocess.check_output(['git', '-C', str(REPO), 'show', HEADER_BASE_REV + ':' + workflow])
assert (REPO / workflow).read_bytes() == integrated_workflow
assert sha(REPO / workflow) == prior_integration['workflow_merge']['final_sha256']
prior_workflow = subprocess.check_output(['git', '-C', str(REPO), 'show', PREVIOUS_REV + ':' + workflow])
prior_steps = [step for step in yaml.safe_load(prior_workflow)['jobs']['test']['steps'] if 'run' in step]
current_steps = [step for step in yaml.safe_load((REPO / workflow).read_bytes())['jobs']['test']['steps'] if 'run' in step]
assert len(prior_steps) == 11 and len(current_steps) == 13 and current_steps[:11] == prior_steps
assert len({step['name'] for step in current_steps}) == 13
assert 'tests/test_mochizuki_storage_roots20.py' in current_steps[11]['run']
assert 'tests/test_mochizuki_storage_loader20.py' in current_steps[11]['run']
assert 'tests/test_ffx_vulkan_query20.py' in current_steps[12]['run']
assert integration['workflow_merge']['final_sha256'] == sha(REPO / workflow)
assert integration['workflow_merge']['previous_run_steps_preserved'] is True
assert integration['workflow_merge']['run_steps'] == 13

# The preceding attempt is retained as a failed whole-source gate run. Its
# successful CPU report and five other builds do not make its failed core pass.
prior_frozen_path = PRIOR_OUT / 'SOURCE-IDENTITY.json'
assert sha(prior_frozen_path) == 'db2017f78bd7d0c82fdfc05198320932f148da73fdd9c336c0233cb7821b16b3'
prior_frozen = read(prior_frozen_path)
assert prior_frozen['source_revision'] == HEADER_BASE_REV and prior_frozen['source_tree'] == HEADER_BASE_TREE
prior_gate_path = PRIOR_OUT / 'GATE-RUN.json'
assert sha(prior_gate_path) == '871fe86721c6cfa1cadd33c981de4bec5f186a9e761e4a98aa11ee7592722ce7'
prior_gates = read(prior_gate_path)
assert prior_gates['source_revision'] == prior_gates['final_source_revision'] == HEADER_BASE_REV
assert prior_gates['source_tree'] == HEADER_BASE_TREE and prior_gates['final_source_clean'] is True
assert prior_gates['passed'] is False and prior_gates['source_identity_sha256'] == sha(prior_frozen_path)
assert prior_gates['source_manifest_sha256'] == prior_frozen['source_manifest_sha256']
assert prior_gates['runner_sha256'] == sha(PRIOR_OUT / 'delivery-tools/run-new-source-gates.py')
prior_roles = {'cpu', 'core', 'nr-runtime', 'host', 'dxgi', 'd3d9', 'opengl32'}
assert len(prior_gates['records']) == 7 and {row['role'] for row in prior_gates['records']} == prior_roles
prior_artifact_paths = [prior_frozen_path, prior_gate_path, loader_review_dir / 'SOURCE-FREEZE.json']
prior_artifact_paths += [PRIOR_OUT / 'delivery-tools' / name for name in
    ('run-new-source-gates.py', 'run-installer-matrix.py', 'record-validation.py')]
for item in prior_gates['records']:
    path = PRIOR_OUT / 'controllers' / (item['role'] + '.json')
    report = read(path)
    assert item['controller'] == str(path.relative_to(ROOT)) and report['target'] == item['role']
    assert report['source_revision'] == HEADER_BASE_REV and report['source_tree'] == HEADER_BASE_TREE
    assert report['controller_sha256'] == controller_sha and report['cwd'] == str(PRIOR_REPO)
    assert report['cancellation_requested'] is False
    assert item['status'] == report['status'] == ('failed' if item['role'] == 'core' else 'passed')
    assert item['exit_code'] == report['exit_code'] == (1 if item['role'] == 'core' else 0)
    prior_artifact_paths.append(path)
assert not (PRIOR_OUT / 'internal-package').exists() and not (PRIOR_OUT / 'installer').exists()
assert not (PRIOR_OUT / 'core/build-result.json').exists()
prior_cpu_path = PRIOR_OUT / 'cpu/results.json'
assert sha(prior_cpu_path) == '3a1db227d406dcacf0b54a7355d476e03b9f5429a24151cce738c43ecba75af4'
prior_cpu = read(prior_cpu_path)
assert prior_cpu['source_commit'] == HEADER_BASE_REV and prior_cpu['passed'] is True
assert prior_cpu['source_unchanged'] is True
assert prior_cpu['source_manifest_sha256'] == prior_cpu['source_manifest_sha256_after'] == prior_frozen['source_manifest_sha256']
assert prior_cpu['workflow_sha256'] == hashlib.sha256(integrated_workflow).hexdigest()
assert len(prior_cpu['steps']) == 13
assert all(prior_cpu[key] is False for key in ('fixture', 'windows_executed', 'physical_gpu_executed', 'game_executed'))
prior_artifact_paths.append(prior_cpu_path)
for index, step in enumerate(prior_cpu['steps'], 1):
    assert step['exit'] == 0 and step['script'] == f'{index:02d}.sh' and step['log'] == f'{index:02d}.log'
    for kind in ('script', 'log'):
        path = PRIOR_OUT / 'cpu' / step[kind]
        assert sha(path) == step[kind + '_sha256']
        prior_artifact_paths.append(path)
prior_journal_path = PRIOR_OUT / 'core/commands.json'
prior_overlay_path = PRIOR_OUT / 'core/windows-header-case.json'
prior_compile_log = PRIOR_OUT / 'core/OptiScaler_dlssnr_backend_LemmylevniControls_cpp.log'
prior_artifact_paths += [prior_journal_path, prior_overlay_path, prior_compile_log,
    PRIOR_OUT / 'controllers/core.log', PRIOR_OUT / 'controllers/cpu.log']
assert 'minwindef.h' in prior_compile_log.read_text() and "macro 'min'" in prior_compile_log.read_text()
prior_attempt = dict(source_revision=HEADER_BASE_REV, source_tree=HEADER_BASE_TREE,
    available_source_gates_passed=False, failed_role='core', cpu_steps_passed=13,
    package_started=False, installer_started=False, frozen_source=ref(prior_frozen_path),
    gates=ref(prior_gate_path), cpu=ref(prior_cpu_path), command_journal=ref(prior_journal_path),
    compile_log=ref(prior_compile_log), evidence=[ref(path) for path in prior_artifact_paths])

# Five real-SDK compilations reproduce the actual failed TU and caller macro
# states. The GREEN source map is the current commit; the RED map stays at 6a92.
header_file = 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h'
assert changed_paths == {header_file}
old_header = subprocess.check_output(['git', '-C', str(REPO), 'show', HEADER_BASE_REV + ':' + header_file])
new_header = (REPO / header_file).read_bytes()
assert old_header.split(b'namespace mochi::storage {', 1)[1] == new_header.split(b'namespace mochi::storage {', 1)[1]
header_freeze = read(header_fix_dir / 'SOURCE-FREEZE.json')
assert header_freeze['source_frozen'] is True and header_freeze['source_base_revision'] == HEADER_BASE_REV
assert header_freeze['files'] == integration['files'] and header_freeze['before_header_sha256'] == hashlib.sha256(old_header).hexdigest()
assert header_freeze['diff_sha256'] == header_review['diff_sha256'] == sha(header_fix_dir / 'fix.patch')
header_driver = header_fix_dir / 'replay_windows_headers.py'
assert header_freeze['driver_sha256'] == sha(header_driver) == 'd791e6889aa0854ca8dc1bad96be7616514ea012a37185a229efd4f2cb33bee4'
header_evidence_paths = [header_fix_dir / name for name in ('SOURCE-FREEZE.json', 'RESULT.md', 'fix.patch', 'replay_windows_headers.py')]
for name, expected in header_review['evidence'].items():
    path = header_fix_dir / name
    assert path.resolve() == path and path.is_relative_to(header_fix_dir) and sha(path) == expected
    header_evidence_paths.append(path)
header_names = ['actual-controls-tu', 'clean-first', 'caller-nominmax-zero', 'windows-first', 'caller-custom-macros']
journal_entries = [row for row in read(prior_journal_path) if row['name'] == 'OptiScaler_dlssnr_backend_LemmylevniControls_cpp']
assert len(journal_entries) == 1
original_entry = journal_entries[0]
original_command = original_entry['command']
overlay_index = original_command.index('/clang:-ivfsoverlay') + 1
object_index, = [i for i, arg in enumerate(original_command) if arg.startswith('/Fo')]
source_index = original_command.index('--') + 1
assert original_command[overlay_index] == '/clang:' + str(prior_overlay_path)
compiler_path = Path(original_command[0])
sdk_root = compiler_path.parents[4] / 'msvc/sdk/include'
header_reports = {}
for state in ('red', 'green'):
    directory = header_fix_dir / state
    report_path = directory / 'results.json'
    report = read(report_path)
    header_reports[state] = report
    assert sha(report_path) == header_freeze[state + '_report_sha256']
    assert report['source_base_revision'] == HEADER_BASE_REV and report['passed'] is (state == 'green')
    assert report['driver_sha256'] == sha(header_driver)
    assert report['actual_windows_sdk'] is True and report['windows_target'] == 'x86_64-pc-windows-msvc'
    assert report['windows_executed'] is False and report['gpu_executed'] is False
    assert report['original_command'] == original_command and report['original_cwd'] == original_entry['cwd']
    assert report['original_journal_sha256'] == sha(prior_journal_path)
    assert report['original_overlay_sha256'] == sha(prior_overlay_path)
    assert report['command_adaptations'] == ['checkout path', 'case-overlay checkout paths', 'output object path']
    assert report['compiler_sha256'] == sha(compiler_path)
    assert report['windows_header_sha256'] == sha(sdk_root / 'um/windows.h')
    assert report['minwindef_sha256'] == sha(sdk_root / 'shared/minwindef.h')
    assert header_file in report['source_hashes'] and len(report['source_hashes']) == 5
    for name, expected in report['source_hashes'].items():
        if state == 'red':
            raw = subprocess.check_output(['git', '-C', str(REPO), 'show', HEADER_BASE_REV + ':' + name])
            assert hashlib.sha256(raw).hexdigest() == expected
        else:
            assert sha(REPO / name) == snapshot['files'][name] == expected
    overlay = directory / 'windows-header-case.json'
    assert sha(overlay) == report['overlay_sha256']
    assert overlay.read_text() == prior_overlay_path.read_text().replace(str(PRIOR_REPO), str(REPO))
    header_evidence_paths += [report_path, overlay]
    assert [case['case'] for case in report['cases']] == header_names
    for case in report['cases']:
        name = case['case']
        expected_exit = int(state == 'red' and name in ('actual-controls-tu', 'clean-first'))
        assert case['compile_exit'] == expected_exit and case['object_exists'] is (expected_exit == 0)
        source = REPO / 'OptiScaler/dlssnr/backend/LemmylevniControls.cpp' if name == 'actual-controls-tu' else directory / (name + '.cpp')
        obj = directory / ('LemmylevniControls.obj' if name == 'actual-controls-tu' else name + '.obj')
        expected_command = [arg.replace(str(PRIOR_REPO), str(REPO)) for arg in original_command]
        expected_command[overlay_index] = '/clang:' + str(overlay)
        expected_command[object_index] = '/Fo' + str(obj)
        expected_command[source_index] = str(source)
        assert case['command'] == expected_command and case['cwd'] == str(REPO / 'OptiScaler')
        assert case['source_sha256'] == sha(source)
        log = directory / (name + '.log')
        assert case['log'] == str(log) and case['log_sha256'] == sha(log)
        if expected_exit:
            assert not obj.exists() and 'error:' in log.read_text()
        else:
            assert obj.is_file() and case['object_sha256'] == sha(obj)
        header_evidence_paths.append(log)
        if name != 'actual-controls-tu':
            header_evidence_paths.append(source)
for name in header_names[1:]:
    assert (header_fix_dir / 'red' / (name + '.cpp')).read_bytes() == (header_fix_dir / 'green' / (name + '.cpp')).read_bytes()
independent_compile_path = header_fix_dir / 'independent-review/COMPILE-RESULT.json'
independent_compile = read(independent_compile_path)
assert independent_compile['source_base_revision'] == HEADER_BASE_REV
assert independent_compile['reviewer'] == header_review['reviewer'] and independent_compile['source_unchanged'] is True
assert independent_compile['source_header_sha256'] == snapshot['files'][header_file]
assert independent_compile['compile_exit'] == 0 and independent_compile['actual_windows_sdk'] is True
assert independent_compile['windows_executed'] is False and independent_compile['gpu_executed'] is False
assert independent_compile['original_green_result_sha256'] == sha(header_fix_dir / 'green/results.json')
independent_command = header_reports['green']['cases'][0]['command'].copy()
independent_command[object_index] = '/Fo' + str(header_fix_dir / 'independent-review/LemmylevniControls.obj')
assert independent_compile['command'] == independent_command and independent_compile['cwd'] == str(REPO / 'OptiScaler')
independent_log = header_fix_dir / 'independent-review/actual-controls-tu.log'
assert independent_compile['log_sha256'] == sha(independent_log) and independent_compile['log_bytes'] == independent_log.stat().st_size
header_evidence_paths = sorted(set(header_evidence_paths))

# Native Windows path semantics are new evidence and must not inherit the older
# COM/WARP result. A later reviewer binds real CI text evidence to the exact header.
storage_native_review_path = ROOT / 'continuation20/storage-native-prepared/FINAL-NATIVE-REVIEW.json'
storage_native = read(storage_native_review_path)
assert storage_native['passed'] is True and storage_native['windows_executed'] is True
assert storage_native['source_revision'] == a.revision
assert storage_native['source_tree'] == tree
assert storage_native['source_subset_only'] is True
assert storage_native['production_files'] == {
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h':
        snapshot['files']['OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h']}
native_dir = storage_native_review_path.parent
native_refs = storage_native['evidence']
assert native_refs and len(native_refs) == len({row['path'] for row in native_refs})
native_by_path = {row['path']: row for row in native_refs}
for row in native_refs:
    assert verify_reference(row).is_relative_to(native_dir)
for key in ('results', 'source_manifest', 'run_receipt', 'pre_run_review'):
    assert storage_native[key] == native_by_path[storage_native[key]['path']]
pre_run_path = verify_reference(storage_native['pre_run_review'])
pre_run = read(pre_run_path)
assert pre_run['approved_for_frozen_source_payload_preparation'] is True
assert pre_run['reviewer'] == '/root' and pre_run['reviewer'] != pre_run['implementer']
assert pre_run['source_revision'] == a.revision and pre_run['source_tree'] == tree
assert pre_run['production_header_sha256'] == snapshot['files'][header_file]
assert pre_run['expected_remote_files'] == 8 and pre_run['expected_native_cases'] == 20
assert pre_run['native_windows_executed'] is False and pre_run['remote_write_performed_by_review'] is False
review_input_path = verify_reference(pre_run['review_input'])
assert review_input_path == native_dir / 'REVIEW-INPUT.json'
review_input = read(review_input_path)
assert review_input['source_commit'] == a.revision and review_input['source_tree'] == tree and review_input['source_clean'] is True
assert review_input['production_header_sha256'] == snapshot['files'][header_file]
assert review_input['expected_remote_text_files'] == 8 and review_input['expected_native_cases'] == 20
assert len(review_input['files']) == len({row['path'] for row in review_input['files']})
review_input_refs = {}
for row in review_input['files']:
    path = native_dir / row['path']
    assert path.is_relative_to(native_dir) and path.resolve() == path and path.is_file()
    assert row == dict(path=path.relative_to(native_dir).as_posix(), bytes=path.stat().st_size, sha256=sha(path))
    review_input_refs[str(path.relative_to(ROOT))] = ref(path)
assert pre_run['reviewed_files'] and len(pre_run['reviewed_files']) == len({row['path'] for row in pre_run['reviewed_files']})
for row in pre_run['reviewed_files']:
    verify_reference(row)
    assert review_input_refs[row['path']] == row
native_result_path = verify_reference(storage_native['results'])
native_manifest_path = verify_reference(storage_native['source_manifest'])
native_receipt_path = verify_reference(storage_native['run_receipt'])
assert native_result_path.name == 'results.json'
native_evidence_dir = native_result_path.parent
native_result = read(native_result_path)
native_manifest = read(native_manifest_path)
native_receipt = read(native_receipt_path)
assert native_result['source_commit'] == native_manifest['source_commit'] == a.revision
assert native_result['source_tree'] == native_manifest['source_tree'] == tree
assert all(native_result[key] is True for key in ('pass', 'source_subset_only',
    'source_hashes_verified', 'compile_pass', 'native_windows_filesystem_executed'))
assert all(native_result[key] is False for key in ('private_host_loaded', 'model_loaded',
    'gpu_executed', 'game_executed', 'full_product_executed', 'full_product_long_paths_verified'))
assert native_manifest['source_subset_only'] is True
native_frozen = native_dir / 'frozen-upload/files/ci/storage-roots-native'
assert sha(native_manifest_path) == sha(native_frozen / 'source-manifest.json')
assert len(native_manifest['source_files']) == 1
native_header = native_manifest['source_files'][0]
assert native_header['source_path'] == 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h'
assert native_header['sha256'] == snapshot['files'][native_header['source_path']]
assert native_header['bytes'] == (REPO / native_header['source_path']).stat().st_size
assert {row['package_path'] for row in native_manifest['harness_files']} == {
    'README.md', 'driver.manifest', 'fixture.cpp', 'native_driver.cpp', 'run-native.ps1'}
assert len(native_manifest['harness_files']) == 5
for row in native_manifest['source_files'] + native_manifest['harness_files']:
    path = native_frozen / row['package_path']
    assert path.resolve() == path and path.is_relative_to(native_frozen)
    assert sha(path) == row['sha256'] and path.stat().st_size == row['bytes']
    if 'source_path' not in row:
        assert path.read_bytes() == (native_dir / 'template/ci/storage-roots-native' / row['package_path']).read_bytes()
native_workflow = '.github/workflows/lemmylevni-20-storage-roots.yml'
assert (native_dir / 'frozen-upload/files' / native_workflow).read_bytes() == (native_dir / 'template' / native_workflow).read_bytes()
native_script = (native_frozen / 'run-native.ps1').read_text()
native_case_block = re.search(r'\$cases\s*=\s*@\((.*?)\)\s*\$summary', native_script, re.DOTALL)
assert native_case_block is not None
native_expected = re.findall(r"'([^']+)'", native_case_block.group(1))
assert len(native_expected) == len(set(native_expected)) == 20
assert native_result['expected_cases'] == native_expected
assert [case['case'] for case in native_result['cases']] == native_expected
required_native_names = {'results.json', 'source-manifest.json', 'verified-source-files.json',
    'ci-provenance.json', 'toolchain-provenance.json', 'compile-fixture-command.json',
    'compile-fixture.log', 'compile-native-driver-command.json', 'compile-native-driver.log'}
for case in native_result['cases']:
    name = case['case']
    assert case['exit_code'] == 0 and case['timed_out'] is False and case['pass'] is True
    event_path = native_evidence_dir / (name + '.jsonl')
    error_path = native_evidence_dir / (name + '.stderr.log')
    required_native_names.update((event_path.name, error_path.name))
    events = [json.loads(line) for line in event_path.read_text().splitlines() if line.startswith('{')]
    final = [event for event in events if event.get('event') == 'final']
    assert len(final) == 1 and case['final'] == final
    event = final[0]
    assert event['case'] == name and event['pass'] is True
    assert event['native_windows_filesystem_executed'] is True and event['source_subset_only'] is True
    assert all(event[key] is False for key in ('private_host_loaded', 'model_loaded',
        'gpu_executed', 'game_executed', 'full_product_executed'))
    if name in ('long-exe-path', 'long-dll-path'):
        queries = [row for row in events if row.get('event') == 'module_query']
        assert len(queries) == 1 and queries[0]['actual_utf16_units'] > 260
        assert queries[0]['callback_calls'] >= 2 and queries[0]['long_path_required'] is True
    if name == 'long-exe-path':
        launches = [row for row in events if row.get('event') == 'native_long_exe_launch']
        child_exits = [row for row in events if row.get('event') == 'native_long_exe_exit']
        assert len(launches) == len(child_exits) == 1
        assert launches[0]['explicit_application_name'] is True and launches[0]['application_utf16_units'] > 260
        assert child_exits[0]['wait_succeeded'] is True and child_exits[0]['child_exit_code'] == 0
for name in required_native_names:
    path = native_evidence_dir / name
    assert ref(path) == native_by_path[str(path.relative_to(ROOT))]
verified_native = read(native_evidence_dir / 'verified-source-files.json')
assert verified_native == [dict(path=row['package_path'], bytes=row['bytes'], sha256=row['sha256'])
    for row in native_manifest['source_files'] + native_manifest['harness_files']]
native_provenance = read(native_evidence_dir / 'ci-provenance.json')
assert native_provenance['production_commit'] == a.revision and native_provenance['production_tree'] == tree
assert native_provenance['source_subset_only'] is True
assert native_provenance['workflow_commit'] == storage_native['workflow_commit']
api_run, api_job = native_receipt['run'], native_receipt['job']
assert api_run['status'] == api_job['status'] == 'completed'
assert api_run['conclusion'] == api_job['conclusion'] == 'success'
assert api_run['id'] == api_job['run_id'] == storage_native['run_id']
assert api_job['id'] == storage_native['job_id']
assert api_run['head_sha'] == storage_native['workflow_commit']
assert api_run['html_url'] == storage_native['run_url']
assert api_run['html_url'] == ('https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/'
    + str(storage_native['run_id']))
assert read(native_evidence_dir / 'toolchain-provenance.json')['runner_os'] == 'Windows'
assert storage_native['full_product_executed'] is False
assert storage_native['private_host_or_models_executed'] is False
assert storage_native['physical_gpu_executed'] is False

upstream_dir = ROOT / 'continuation20/upstream-audit'
upstream_manifest = read(upstream_dir / 'MANIFEST.json')
assert upstream_manifest['source_head'] == PREVIOUS_REV and upstream_manifest['source_tree'] == PREVIOUS_TREE
for row in upstream_manifest['outputs']:
    assert sha(upstream_dir / row['path']) == row['sha256']
    assert (upstream_dir / row['path']).stat().st_size == row['bytes']
assert {row['path'] for row in upstream_manifest['outputs']} == {'AUDIT.md', 'RESULT.json',
    'SDK_CONTRACT.json', 'UPSTREAM_9287be.json'}
assert len(upstream_manifest['outputs']) == 4
for row in upstream_manifest['local_inputs']:
    raw = subprocess.check_output(['git', '-C', str(REPO), 'show', PREVIOUS_REV + ':' + row['path']])
    assert hashlib.sha256(raw).hexdigest() == row['sha256']
    if row['path'].startswith('packaging/v20/'):
        assert sha(REPO / row['path']) == row['sha256']

verified_regression_closures = [
    dict(id='mochi-module-data-root-divergence', fixed_for_tested_scope=True,
        historical_red=ref(storage_red_dir / 'RESULT.json'),
        current_cpu=dict(report=ref(storage_path), cases=len(storage_cases), assertions=storage_assertions,
            case_logs=storage_case_logs),
        current_loader=dict(report=ref(loader_path), cases=len(loader_cases), case_logs=loader_case_logs,
            harness=ref(loader_script), generated_source=ref(loader_path.parent / 'storage-loader.cpp'),
            compile_log=ref(loader_path.parent / 'compile.log')),
        reviewer_loader_regression=dict(red=ref(loader_red_dir / 'results.json'),
            green=ref(loader_green_dir / 'results.json'), bindings=ref(loader_bindings_path),
            immutable_probe=ref(loader_probe),
            green_source_revision=HEADER_BASE_REV, rerun_for_current_revision=False,
            historical_source_state='Reviewed uncommitted storage implementation before the loader guard; not a claimed committed baseline.'),
        native_windows_subset=ref(storage_native_review_path),
        scope='Host/runtime root agreement, settings/menu selection, Create root binding, invalid root recovery and retry contracts; four actual EnsureRuntime loader/export-counter cases plus the real EnsureSession rejection retry consumer. Exact shared path helper also executed under native Windows. No real model, vendor host, physical GPU or game acceptance.'),
    dict(id='vulkan-ffx-device-context-query', fixed_for_tested_scope=True,
        historical_red=ref(vulkan_red_dir / 'results.json'),
        current_cpu=dict(report=ref(vulkan_path), cases=len(vulkan_cases)),
        scope='Live device-context forwarding, menu-to-feature catalog refresh, explicit selection remap, Save Settings round trip for a stable numeric catalog, failure retry and driver fallback in real extracted production bodies with controlled SDK callbacks. No real Vulkan driver or physical GPU execution; numeric INI cannot guarantee identity across future changed catalog orders.')]
verified_regression_closures.append(dict(id='windows-header-minmax-macro-leak', fixed_for_tested_scope=True,
    historical_source_revision=HEADER_BASE_REV, historical_red=ref(header_fix_dir / 'red/results.json'),
    reviewed_green=ref(header_fix_dir / 'green/results.json'), driver=ref(header_driver), cases=header_names,
    independent_review=ref(header_fix_dir / 'FINAL-REVIEW-IDENTITY.json'),
    independent_compile=ref(independent_compile_path), current_core=ref(OUT / 'core/build-result.json'),
    evidence=[ref(path) for path in header_evidence_paths],
    scope='Actual failed production TU and four real Windows SDK macro configurations compiled successfully with the current header; independent actual-TU replay and fresh full core PE gate passed. Compile-only evidence, with no new runtime, model, GPU or game acceptance.'))
assert not git('status', '--porcelain') and git('rev-parse', 'HEAD') == a.revision
result = dict(schema=1, verified_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    source_revision=a.revision, source_tree=tree, source_files=len(snapshot['files']),
    source_manifest_sha256=digest, source_clean=True, available_source_gates_passed=True,
    verified_regression_closures=verified_regression_closures,
    independent_integration_review=ref(integration_path),
    prior_source_gate_attempt=prior_attempt,
    prior_profile_validation=ref(prior_validation_path),
    retained_profile_contract=dict(report=ref(cpp_path), host_log=ref(host_log_path),
        current_host_passed=host_passed, current_host_failed=host_failed),
    cpu=dict(passed=True, workflow_steps=len(cpu['steps']), seconds=cpu['seconds'], report=ref(OUT / 'cpu/results.json')),
    model_selection=dict(passed=True, installer_function_cases=len(expected_case_names),
        harness=ref(selection_script), report=ref(selection_path), cpp_report=ref(cpp_path),
        controlled_model_hash_boundary=True, controlled_extractor_converter_processes=True,
        actual_vendor_model_tools_executed=False),
    builds=builds,
    installer=dict(passed=True, records=len(cases), applicable_passes=sum(c.get('applicable', True) for c in cases),
        not_applicable=[c['name'] for c in cases if c.get('applicable') is False],
        actual_powershell_commands=len(installer['commands']),
        rejected_before_target_write=sum(bool(c.get('rejected_before_write')) for c in cases),
        report=ref(installer_path), windows_executed=False, real_model_execution_not_verified=True),
    new_native_windows_storage=dict(report=ref(storage_native_review_path), source_subset_only=True,
        cases=len(native_expected), run_id=storage_native['run_id'], job_id=storage_native['job_id'],
        run_url=storage_native['run_url'], results=storage_native['results'],
        source_manifest=storage_native['source_manifest'], run_receipt=storage_native['run_receipt'],
        pre_run_review=storage_native['pre_run_review']),
    retained_native_evidence=dict(production_source_revision=NATIVE_REV, run_id=44783169065,
        run_url='https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44783169065',
        passed=13, rerun_for_this_revision=False, unchanged_production_files=native_files,
        source_subset_only=True, report=ref(native_results)),
    upstream_metadata_audit=dict(manifest=ref(upstream_dir / 'MANIFEST.json'),
        report=ref(upstream_dir / 'AUDIT.md'), snapshot_utc=upstream_manifest['audit_snapshot_at'],
        source_before_local_vulkan_port=PREVIOUS_REV),
    internal_package=dict(assembled=True, shared=False, files=sum(p.is_file() for p in PACKAGE.rglob('*')),
        manifest=ref(PACKAGE / 'installer/release-manifest.json'), critical=ref(PACKAGE / 'installer/critical-files.txt')),
    preserved_baseline_archives=archive_refs, frozen_source=ref(frozen_path),
    gates=ref(OUT / 'GATE-RUN.json'), recorder=ref(Path(__file__)),
    limits=dict(full_product_windows_executed=False, real_vendor_neuralhub_host_executed=False,
        real_model_conversion_executed=False, physical_gpu_executed=False, game_executed=False,
        frame_generation_executed=False, displayed_frame_observed=False, fps_or_quality_verified=False,
        private_daniel_host_or_models_updated=False, new_product_zip_created=False, github_release_created=False,
        default_branch_modified=False, stable_release_accepted=False))
(OUT / 'VALIDATION.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({key: result[key] for key in ('source_revision', 'source_tree', 'available_source_gates_passed',
    'cpu', 'model_selection', 'installer', 'verified_regression_closures', 'limits')}, ensure_ascii=False))
