#!/usr/bin/env python3
"""Seal the scope and source identity of the completed profile-preference gates."""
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
OUT = ROOT / 'profile-optimized-validation'
REPO = ROOT / 'lemmylevni-profile-optimized'
PACKAGE = OUT / 'internal-package'
NATIVE_REV = '59b2160d596caa6050e85a92b13043108a278688'
PREVIOUS_REV = '7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c'
PREVIOUS_TREE = '4b461b7fdaf33e1ca570855036d7604fad0df491'
REVIEWS = REPO / '.superpowers/sdd/profile-optimized-20261120'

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
identity = load('profile_optimized_identity', REPO / 'packaging/h025/rebuild/source_identity.py')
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
builder = load('profile_optimized_package', REPO / 'packaging/v20/build.py')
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
assert len(cpu['steps']) == 11
selection_path = OUT / 'cpu/runner-temp/model-selection/results.json'
selection = read(selection_path)
selection_script = REPO / 'packaging/v20/test_model_selection.py'
sys.path.insert(0, str(selection_script.parent))
try:
    expected_selection_cases = load('profile_optimized_selection_cases', selection_script).cases()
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
assert host_passed > 66 and host_failed == 0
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
# The original RED is historical evidence from 7cabb2f. Its source hashes
# are compared with that Git revision, never with the changed current headers.
profile_dir = ROOT / 'continuation20/profile-optimized-followup'
profile_manifest = read(profile_dir / 'MANIFEST.json')
profile_result = read(profile_dir / 'RESULT.json')
assert profile_manifest['source_revision'] == profile_result['source_revision'] == PREVIOUS_REV
assert profile_manifest['source_tree'] == profile_result['source_tree'] == PREVIOUS_TREE
assert git('rev-parse', PREVIOUS_REV + '^{tree}') == PREVIOUS_TREE
assert profile_manifest['source_clean_after_audit'] is True and profile_result['source_unchanged'] is True
assert profile_manifest['implementations_changed'] is False
assert profile_manifest['result'] == 'reproduced_current_regression_no_fix'
assert set(profile_manifest['artifacts']) == {'AUDIT.md', 'RESULT.json', 'reproduce.py',
    'profile-roundtrip-probe.cpp', 'compile.log', 'run.log'}
for name, expected in profile_manifest['artifacts'].items():
    assert sha(profile_dir / name) == expected
historical_sources = {**profile_result['production_sources_sha256'],
                      **profile_manifest['additional_audited_sources']}
for name, expected in historical_sources.items():
    raw = subprocess.check_output(['git', '-C', str(REPO), 'show', PREVIOUS_REV + ':' + name])
    assert hashlib.sha256(raw).hexdigest() == expected
assert len(profile_result['production_sources_sha256']) == 30
assert len(profile_manifest['additional_audited_sources']) == 2
assert profile_result['reproduced'] is True and profile_result['compile_exit'] == 0
assert profile_result['run_exit'] == profile_result['expected_regression_exit'] == 17
assert profile_result['expected_fixed_contract_exit'] == 0
assert all(profile_result['observed'][key] is True for key in ('saved', 'parsed', 'applied', 'restored'))
assert profile_result['observed']['before_optimized'] is True
assert profile_result['observed']['after_optimized'] is False
assert profile_result['observed']['after_undo_optimized'] is False
assert profile_result['generated_source_sha256'] == sha(profile_dir / 'profile-roundtrip-probe.cpp')
assert profile_result['compile_log_sha256'] == sha(profile_dir / 'compile.log')
assert profile_result['run_log_sha256'] == sha(profile_dir / 'run.log')
assert read(profile_dir / 'run.log') == profile_result['observed']

probe_dir = REVIEWS / 'probe-green'
probe = read(probe_dir / 'result.json')
assert probe['source_base_revision'] == PREVIOUS_REV
assert probe['source_revision_at_test'] in (a.revision, 'uncommitted worktree on source_base_revision')
assert probe['prior_revision'] == PREVIOUS_REV and probe['red_exit'] == 17
assert probe['compile_exit'] == probe['run_exit'] == 0
assert probe['unchanged_probe_sha256'] == profile_result['generated_source_sha256']
assert probe['compile_log_sha256'] == sha(probe_dir / 'compile.log')
assert probe['run_log_sha256'] == sha(probe_dir / 'run.log')
assert read(probe_dir / 'run.log') == probe['observed']
assert str(profile_dir / 'profile-roundtrip-probe.cpp') in probe['compile_command']
assert '-I' + str(REPO) in probe['compile_command']
assert profile_headers.issubset(probe['sources'])
required_production_sources = {name for name in historical_sources
    if name.startswith(('OptiScaler/', 'third_party/'))}
assert required_production_sources.issubset(probe['sources'])
for name, expected in probe['sources'].items():
    assert sha(REPO / name) == snapshot['files'][name] == expected
assert profile_headers.issubset(probe['probe_compile_dependencies'])
for name, expected in probe['probe_compile_dependencies'].items():
    assert expected == probe['sources'][name]
observed = probe['observed']
assert all(observed[key] is True for key in ('saved', 'parsed', 'applied', 'restored',
    'capture_has_optimized_key', 'profile_has_optimized_key', 'before_optimized',
    'after_optimized', 'after_undo_optimized'))
assert observed['before_caller_network'] == observed['after_caller_network'] == observed['after_undo_caller_network'] == 3

review_identity_path = REVIEWS / 'independent-review-identity.json'
review_report_path = REVIEWS / 'independent-review.md'
review = read(review_identity_path)
assert review['source_base_revision'] == PREVIOUS_REV and review['approved'] is True
assert review['findings'] == [] and isinstance(review['reviewer'], str) and review['reviewer'].strip()
assert review['reviewer'] != '/root/model_selection_cpp'
assert review_report_path.is_file() and review_report_path.stat().st_size > 0
changed_paths = set(git('diff', '--name-only', PREVIOUS_REV, a.revision).splitlines())
changed_code_paths = {name for name in changed_paths if not name.startswith('docs/')}
assert profile_headers.issubset(changed_code_paths)
assert changed_code_paths.issubset(review['sources'])
for name, expected in review['sources'].items():
    assert sha(REPO / name) == snapshot['files'][name] == expected
verified_regression_closures = [dict(id='named-profile-optimized-preference-loss',
    source_revision=a.revision, source_tree=tree, fixed_for_tested_scope=True,
    historical_red=dict(source_revision=PREVIOUS_REV, source_tree=PREVIOUS_TREE,
        compile_exit=0, run_exit=17, report=ref(profile_dir / 'RESULT.json'),
        manifest=ref(profile_dir / 'MANIFEST.json'), audit=ref(profile_dir / 'AUDIT.md'),
        probe_source=ref(profile_dir / 'profile-roundtrip-probe.cpp')),
    current_probe=dict(source_base_revision=PREVIOUS_REV, source_bytes_match_frozen_revision=True,
        source_revision_at_test=probe['source_revision_at_test'],
        compile_exit=0, run_exit=0, report=ref(probe_dir / 'result.json'),
        compile_log=ref(probe_dir / 'compile.log'), run_log=ref(probe_dir / 'run.log'),
        unchanged_probe_sha256=probe['unchanged_probe_sha256']),
    independent_review=dict(report=ref(review_report_path), identity=ref(review_identity_path),
        approved=True, source_bytes_match_frozen_revision=True),
    full_cpu_regression_suite=dict(report=ref(cpp_path), host_log=ref(host_log_path),
        host_passed=host_passed, host_failed=host_failed),
    scope='The historical normal-profile Save/Serialize/Parse/Apply/undo preference-loss probe now passes with the same probe source and current production headers; the frozen current CPU regression suite and independent review also passed. This closes only the tested profile-preference regression, not full product, GPU, vendor-model, frame-generation, or game acceptance.')]
assert not git('status', '--porcelain') and git('rev-parse', 'HEAD') == a.revision
result = dict(schema=1, verified_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    source_revision=a.revision, source_tree=tree, source_files=len(snapshot['files']),
    source_manifest_sha256=digest, source_clean=True, available_source_gates_passed=True,
    verified_regression_closures=verified_regression_closures,
    cpu=dict(passed=True, workflow_steps=len(cpu['steps']), seconds=cpu['seconds'], report=ref(OUT / 'cpu/results.json')),
    model_selection=dict(passed=True, installer_function_cases=len(expected_case_names),
        harness=ref(selection_script),
        report=ref(selection_path), cpp_report=ref(cpp_path), controlled_model_hash_boundary=True,
        controlled_extractor_converter_processes=True, actual_vendor_model_tools_executed=False),
    builds=builds,
    installer=dict(passed=True, records=len(cases), applicable_passes=sum(c.get('applicable', True) for c in cases),
        not_applicable=[c['name'] for c in cases if c.get('applicable') is False],
        actual_powershell_commands=len(installer['commands']),
        rejected_before_target_write=sum(bool(c.get('rejected_before_write')) for c in cases),
        report=ref(installer_path), windows_executed=False, real_model_execution_not_verified=True),
    retained_native_evidence=dict(production_source_revision=NATIVE_REV, run_id=44783169065,
        run_url='https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44783169065',
        passed=13, rerun_for_this_revision=False, unchanged_production_files=native_files,
        source_subset_only=True, report=ref(native_results)),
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
print(json.dumps({k: result[k] for k in ('source_revision', 'source_tree', 'available_source_gates_passed', 'cpu', 'model_selection', 'installer', 'verified_regression_closures', 'limits')}, ensure_ascii=False))
