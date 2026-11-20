#!/usr/bin/env python3
"""Seal the scope and source identity of the completed storage-root and Vulkan gates."""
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
OUT = ROOT / 'storage-vulkan-validation'
REPO = ROOT / 'lemmylevni-storage-roots'
PACKAGE = OUT / 'internal-package'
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
assert a.revision != PREVIOUS_REV
subprocess.run(['git', '-C', str(REPO), 'merge-base', '--is-ancestor', PREVIOUS_REV, a.revision], check=True)
tree = git('rev-parse', 'HEAD^{tree}')
identity = load('storage_vulkan_identity', REPO / 'packaging/h025/rebuild/source_identity.py')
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
builder = load('storage_vulkan_package', REPO / 'packaging/v20/build.py')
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
    expected_selection_cases = load('storage_vulkan_selection_cases', selection_script).cases()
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

loader_review_dir = REPO / '.superpowers/sdd/storage-roots-20261120'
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
    assert sha(REPO / name) == snapshot['files'][name] == expected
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
assert integration['source_base_revision'] == PREVIOUS_REV
changed_paths = set(git('diff', '--name-only', PREVIOUS_REV, a.revision).splitlines())
assert set(integration['files']) == changed_paths
for name, expected in integration['files'].items():
    assert sha(REPO / name) == snapshot['files'][name] == expected
diff_bytes = subprocess.check_output(['git', '-C', str(REPO), 'diff', '--binary', PREVIOUS_REV, a.revision])
assert integration['diff_sha256'] == hashlib.sha256(diff_bytes).hexdigest()
assert len(integration['independent_reviews']) == 2
assert len({row['identity']['path'] for row in integration['independent_reviews']}) == 2
assert len({row['report']['path'] for row in integration['independent_reviews']}) == 2
covered = set()
for reviewed in integration['independent_reviews']:
    assert reviewed['approved'] is True and reviewed['reviewer'] != reviewed['implementer']
    assert reviewed['source_base_revision'] == PREVIOUS_REV
    verify_reference(reviewed['report'])
    identity_path = verify_reference(reviewed['identity'])
    original_identity = read(identity_path)
    assert original_identity['approved'] is True
    assert original_identity['source_base_revision'] == PREVIOUS_REV
    assert original_identity['reviewer'] == reviewed['reviewer']
    assert original_identity['files'] == reviewed['files']
    for name, expected in reviewed['files'].items():
        if name == '.github/workflows/birim-testleri.yml':
            continue  # The two independently reviewed additions are merged below.
        assert sha(REPO / name) == snapshot['files'][name] == expected
        covered.add(name)
assert changed_paths - {'.github/workflows/birim-testleri.yml'} <= covered
import yaml
workflow = '.github/workflows/birim-testleri.yml'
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
for key in ('results', 'source_manifest', 'run_receipt'):
    assert storage_native[key] == native_by_path[storage_native[key]['path']]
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
            historical_source_state='Reviewed uncommitted storage implementation before the loader guard; not a claimed committed baseline.'),
        native_windows_subset=ref(storage_native_review_path),
        scope='Host/runtime root agreement, settings/menu selection, Create root binding, invalid root recovery and retry contracts; four actual EnsureRuntime loader/export-counter cases plus the real EnsureSession rejection retry consumer. Exact shared path helper also executed under native Windows. No real model, vendor host, physical GPU or game acceptance.'),
    dict(id='vulkan-ffx-device-context-query', fixed_for_tested_scope=True,
        historical_red=ref(vulkan_red_dir / 'results.json'),
        current_cpu=dict(report=ref(vulkan_path), cases=len(vulkan_cases)),
        scope='Live device-context forwarding, menu-to-feature catalog refresh, explicit selection remap, Save Settings round trip for a stable numeric catalog, failure retry and driver fallback in real extracted production bodies with controlled SDK callbacks. No real Vulkan driver or physical GPU execution; numeric INI cannot guarantee identity across future changed catalog orders.')]
assert not git('status', '--porcelain') and git('rev-parse', 'HEAD') == a.revision
result = dict(schema=1, verified_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    source_revision=a.revision, source_tree=tree, source_files=len(snapshot['files']),
    source_manifest_sha256=digest, source_clean=True, available_source_gates_passed=True,
    verified_regression_closures=verified_regression_closures,
    independent_integration_review=ref(integration_path),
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
        source_manifest=storage_native['source_manifest'], run_receipt=storage_native['run_receipt']),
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
