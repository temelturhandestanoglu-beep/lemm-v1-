#!/usr/bin/env python3
"""Seal the scope and source identity of the completed model-selection gates."""
import argparse
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'model-default-validation'
REPO = ROOT / 'lemmylevni-model-default'
PACKAGE = OUT / 'internal-package'
NATIVE_REV = '59b2160d596caa6050e85a92b13043108a278688'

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
tree = git('rev-parse', 'HEAD^{tree}')
identity = load('model_default_identity', REPO / 'packaging/h025/rebuild/source_identity.py')
snapshot = identity.source_snapshot(REPO)
digest = identity.snapshot_digest(snapshot)
gates = read(OUT / 'GATE-RUN.json')
assert gates['source_revision'] == gates['final_source_revision'] == a.revision
assert gates['source_tree'] == tree and gates['passed'] and gates['final_source_clean']
assert len(gates['records']) == 9 and all(r['status'] == 'passed' and r['exit_code'] == 0 for r in gates['records'])
assert {r['role'] for r in gates['records']} == {'cpu', 'core', 'nr-runtime', 'host', 'dxgi', 'd3d9', 'opengl32', 'internal-package', 'installer-matrix'}
assert gates['runner_sha256'] == sha(OUT / 'delivery-tools/run-new-source-gates.py')
builder = load('model_default_package', REPO / 'packaging/v20/build.py')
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
selection_path = OUT / 'cpu/runner-temp/model-selection/results.json'
selection = read(selection_path)
assert selection['passed'] and selection['cases'] and all(c['passed'] and c['exit'] == 0 for c in selection['cases'])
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
    assert sha(REPO / path) == expected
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
assert installer['test_sha256'] == sha(REPO / 'packaging/v20/test_install.py')
assert installer['runner_sha256'] == sha(OUT / 'delivery-tools/run-installer-matrix.py')
cases = installer['cases']
assert len(cases) == len({c['name'] for c in cases}) == 34
assert {c['name'] for c in cases} == set(installer['expected_cases'])
assert all(c['passed'] for c in cases)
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
assert not git('status', '--porcelain') and git('rev-parse', 'HEAD') == a.revision
result = dict(schema=1, verified_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    source_revision=a.revision, source_tree=tree, source_files=len(snapshot['files']),
    source_manifest_sha256=digest, source_clean=True, available_source_gates_passed=True,
    cpu=dict(passed=True, workflow_steps=len(cpu['steps']), seconds=cpu['seconds'], report=ref(OUT / 'cpu/results.json')),
    model_selection=dict(passed=True, installer_function_cases=len(selection['cases']),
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
    preserved_baseline_archives=archive_refs, gates=ref(OUT / 'GATE-RUN.json'), recorder=ref(Path(__file__)),
    limits=dict(full_product_windows_executed=False, real_vendor_neuralhub_host_executed=False,
        real_model_conversion_executed=False, physical_gpu_executed=False, game_executed=False,
        frame_generation_executed=False, displayed_frame_observed=False, fps_or_quality_verified=False,
        private_daniel_host_or_models_updated=False, new_product_zip_created=False, github_release_created=False,
        default_branch_modified=False, stable_release_accepted=False))
(OUT / 'VALIDATION.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: result[k] for k in ('source_revision', 'source_tree', 'available_source_gates_passed', 'cpu', 'model_selection', 'installer', 'limits')}, ensure_ascii=False))
