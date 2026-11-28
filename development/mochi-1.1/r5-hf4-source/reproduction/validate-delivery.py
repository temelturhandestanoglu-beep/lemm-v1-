#!/usr/bin/env python3
"""Validate the frozen HF4 source, review, workflow, two clean binaries and exact ZIP."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

if not __debug__:
    raise RuntimeError('Optimized Python cannot be used for validation')

REPO = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix')
ROOT = Path('/workspace/library-files/lemmylevni-r5-hf4-20261129')
CROSS = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain/tools/windows-cross')
BASELINES = {
    'core': (Path('/workspace/library-files/lemmylevni-r5-hf2-20261128/build/core/OptiScaler.dll'),
             'd953bf36e7fd129c700df8184afff1918df1cd04d6456cb828729d8beb17c2d5'),
    'nr': (Path('/workspace/library-files/lemmylevni-r5-hf3-20261129/build/nr/MochizukiNrRuntime.dll'),
           '74688e815a07dc61d7701cfa3a7fd85c7e2e36c187f05a28ae6fb89afdf8f08a'),
}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text())


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


identity = load('hf4_source_identity', REPO / 'packaging/h025/rebuild/source_identity.py')
pe = load('hf4_pe_validation', REPO / 'packaging/h024/rebuild-tools/verify-h024-build.py')
expected = (ROOT / 'notes/expected-commit.txt').read_text().strip()
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip() == expected
assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=REPO).strip()
snapshot = identity.source_snapshot(REPO)
digest = identity.snapshot_digest(snapshot)
tree = subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=REPO, text=True).strip()
env = dict(os.environ)
env['LD_LIBRARY_PATH'] = str(CROSS / 'usr/lib/x86_64-linux-gnu') + ':' + env.get('LD_LIBRARY_PATH', '')


def inspect(path):
    return subprocess.check_output([str(CROSS / 'usr/lib/llvm-20/bin/llvm-readobj'),
        '--file-headers', '--coff-exports', '--coff-imports', str(path)], env=env, text=True)


payload = {}
abi = {}
for role, name, units in [('core', 'OptiScaler.dll', 283), ('nr', 'MochizukiNrRuntime.dll', 7)]:
    build = ROOT / 'build' / role
    report = read(build / 'build-result.json')
    assert all(report.get(key) is True for key in ('passed', 'full_clean_build', 'source_matches_revision', 'source_unchanged'))
    assert report['source_revision'] == expected
    assert report['source_manifest_sha256'] == digest == report['source_manifest_sha256_after']
    assert report['compiled_translation_units'] == units
    assert read(build / 'source-manifest.json') == snapshot
    execution = read(ROOT / 'build' / (role + '-execution.json'))
    assert execution['source_commit'] == expected and execution['exit_code'] == 0
    console = (ROOT / 'build' / (role + '-console.log')).read_text()
    assert sum(line.startswith('COMPILED ') for line in console.splitlines()) == units
    assert not any(line.startswith('CACHED ') for line in console.splitlines())
    dll = build / name
    assert dll.stat().st_size == report['bytes'] and sha(dll) == report['sha256']
    assert b'base-r5-hf4' in dll.read_bytes()
    if role == 'core':
        for shader in ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders'):
            assert report[shader]['passed'] is True
    baseline, baseline_sha = BASELINES[role]
    assert sha(baseline) == baseline_sha
    before, after = inspect(baseline), inspect(dll)
    assert 'IMAGE_FILE_MACHINE_AMD64' in after and 'IMAGE_FILE_DLL' in after
    assert pe.parse_exports(before) == pe.parse_exports(after), name
    old_imports, new_imports = pe.parse_imports(before), pe.parse_imports(after)
    assert {(x['kind'], x['name'].casefold()) for x in old_imports} == {(x['kind'], x['name'].casefold()) for x in new_imports}, name
    (ROOT / 'evidence' / ('pe-' + name + '.txt')).write_text(after)
    member = 'OptiScaler64/' + name
    payload[member] = {'path': str(dll), 'bytes': dll.stat().st_size, 'sha256': sha(dll), 'architecture': 'x64'}
    abi[member] = {'baseline_sha256': baseline_sha, 'new_sha256': sha(dll),
                   'exports': pe.parse_exports(after), 'export_names_and_ordinals_unchanged': True,
                   'imports_before': old_imports, 'imports_after': new_imports, 'import_module_sets_unchanged': True}

runtime = ROOT / 'build/nr'
binary = (runtime / 'MochizukiNrRuntime.dll').read_bytes()
edition = 'Mochi 0.1.0 / Lemmylevni 1.1 base-r5-hf4'
assert edition.encode() in binary
commands = [row for row in read(runtime / 'commands.json') if '/c' in row['command']]
stamp_define = '/DNR_BUILD_STAMP="' + expected + '"'
assert len(commands) == 7 and all(row['command'].count(stamp_define) == 1 for row in commands)
stamp_hash = 1469598103934665603
for byte in expected.encode():
    stamp_hash = ((stamp_hash ^ byte) * 1099511628211) & ((1 << 64) - 1)
assert stamp_hash.to_bytes(8, 'little') in binary
stamp = {'source_commit': expected, 'runtime_edition': edition, 'edition_embedded': True,
         'compile_definitions_checked': 7, 'commands_sha256': sha(runtime / 'commands.json'),
         'build_stamp_pal_hash': f'{stamp_hash:016x}', 'build_stamp_hash_embedded': True,
         'raw_source_revision_string_embedded': expected.encode() in binary,
         'explanation': 'NR_BUILD_STAMP is retained as the optimized pal::hash cache-identity value.'}
(ROOT / 'evidence/runtime-build-identity.json').write_text(json.dumps(stamp, indent=2) + '\n')
(ROOT / 'evidence/abi-comparison.json').write_text(json.dumps(abi, indent=2) + '\n')

tests = read(ROOT / 'build/cpu/results.json')
assert tests['passed'] is True and tests['source_unchanged'] is True
assert tests['source_commit'] == expected and tests['source_manifest_sha256'] == digest
assert len(tests['steps']) == 48 and all(row['exit'] == 0 for row in tests['steps'])
review = read(ROOT / 'evidence/independent-review.json')
assert review['critical'] == review['important'] == 0
required_review = {
    'OptiScaler/diagnostics/HostProgress.h',
    'OptiScaler/diagnostics/CoreGuideDetails.h',
    'OptiScaler/dlssnr/amd/PresentExperimental.h',
    'OptiScaler/dlssnr/amd/MotionEvidence.h',
    'OptiScaler/dlssnr/backend/LmxxfBackend.h',
    'OptiScaler/dlssnr/backend/LmxxfBackend.cpp',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp',
    'third_party/mochizuki/windows/src/core/nr_renodx.cpp',
    'third_party/mochizuki/windows/src/core/nr_renodx.hpp',
}
assert required_review <= set(review['reviewed_files'])
for name, expected_sha in review['reviewed_files'].items():
    assert sha(REPO / name) == expected_sha, 'Source changed after review: ' + name

archive = ROOT / 'delivery/Mochi-R5-HF4.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for member, value in payload.items():
        z.write(value['path'], member)
with zipfile.ZipFile(archive) as z:
    assert z.namelist() == list(payload) and z.testzip() is None
    for member, value in payload.items():
        assert hashlib.sha256(z.read(member)).hexdigest() == value['sha256']
result = {
    'schema': 1, 'release': '1.1 base-r5-hf4', 'source_commit': expected, 'source_tree': tree,
    'source_manifest_sha256': digest, 'payload': payload,
    'archive': str(archive), 'archive_bytes': archive.stat().st_size, 'archive_sha256': sha(archive),
    'full_clean_core_build': True, 'full_clean_runtime_build': True,
    'compiled_translation_units': {'core': 283, 'runtime': 7}, 'reused_objects': 0,
    'runtime_edition_embedded': edition, 'build_stamp_pal_hash': f'{stamp_hash:016x}',
    'existing_exports_unchanged': True, 'import_module_sets_unchanged': True,
    'workflow_groups_passed': len(tests['steps']), 'independent_review': {'critical': 0, 'important': 0},
    'physical_gpu_or_game_executed': False, 'observed_game_failure_confirmed_fixed': False,
    'scope': 'Independent completed guide snapshots; bounded Interleaved capacity reuse and one-slot recovery; compatible precise CoreGuides journal and nonblocking status publication.',
    'remaining_boundary': 'The previous physical CoreGuides stall is not attributable to a single API from its logs. Native neural feature-history/descriptor allocation remains lazy. No game/physical-driver timing validation here.',
    'install': 'With the game closed, back up and replace these two OptiScaler64 DLLs over HF3.',
    'rollback': 'Restore both backed-up DLLs together.',
}
(ROOT / 'delivery/manifest.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
