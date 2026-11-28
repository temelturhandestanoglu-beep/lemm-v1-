#!/usr/bin/env python3
"""Bind HF3's sole Windows runtime payload to its clean source and evidence."""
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
ROOT = Path('/workspace/library-files/lemmylevni-r5-hf3-20261129')
CROSS = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain/tools/windows-cross')
BASELINE = Path('/workspace/library-files/lemmylevni-r5-stability-20261128/validation/package/opennr/MochizukiNrRuntime.dll')
BASE_SHA = 'c2b1ba6996255d91f1bc155c35b14864177ab4d05472e16f9ede8eac4dadf549'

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

identity = load('hf3_delivery_identity', REPO / 'packaging/h025/rebuild/source_identity.py')
pe = load('hf3_pe_validation', REPO / 'packaging/h024/rebuild-tools/verify-h024-build.py')
expected = (ROOT / 'notes/expected-commit.txt').read_text().strip()
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip() == expected
assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=REPO).strip()
snapshot = identity.source_snapshot(REPO)
digest = identity.snapshot_digest(snapshot)
build = ROOT / 'build/nr'
report = read(build / 'build-result.json')
assert all(report.get(key) is True for key in ('passed', 'full_clean_build', 'source_matches_revision', 'source_unchanged'))
assert report['source_commit'] == report['source_revision'] == expected
assert report['source_manifest_sha256'] == digest == report['source_manifest_sha256_after']
assert report['compiled_translation_units'] == 7
assert read(build / 'source-manifest.json') == snapshot
console = (ROOT / 'build/nr-console.log').read_text()
assert sum(line.startswith('COMPILED ') for line in console.splitlines()) == 7
assert not any(line.startswith('CACHED ') for line in console.splitlines())
dll = build / 'MochizukiNrRuntime.dll'
assert dll.stat().st_size == report['bytes'] and sha(dll) == report['sha256']
binary = dll.read_bytes()
edition = 'Mochi 0.1.0 / Lemmylevni 1.1 base-r5-hf3'
assert edition.encode() in binary
# NR_BUILD_STAMP feeds pal::hash in nr_pipeline_binary.hpp; optimized builds
# retain the computed cache-identity value, not necessarily the source string.
# Bind both the actual compile definitions and their retained binary value.
compile_commands = [row for row in read(build / 'commands.json') if '/c' in row['command']]
assert len(compile_commands) == 7
stamp_define = '/DNR_BUILD_STAMP="' + expected + '"'
assert all(row['command'].count(stamp_define) == 1 for row in compile_commands)
stamp_hash = 1469598103934665603
for byte in expected.encode():
    stamp_hash = ((stamp_hash ^ byte) * 1099511628211) & ((1 << 64) - 1)
assert stamp_hash.to_bytes(8, 'little') in binary
stamp_evidence = {
    'source_commit': expected, 'runtime_edition': edition,
    'edition_embedded': True, 'compile_definitions_checked': 7,
    'commands_sha256': sha(build / 'commands.json'),
    'build_stamp_pal_hash': f'{stamp_hash:016x}',
    'build_stamp_hash_embedded': True,
    'raw_source_revision_string_embedded': expected.encode() in binary,
    'explanation': 'The optimizer retains the cache-identity hash of NR_BUILD_STAMP; a raw commit literal is not required by this runtime.',
}
(ROOT / 'evidence/runtime-build-identity.json').write_text(json.dumps(stamp_evidence, indent=2) + '\n')
assert sha(BASELINE) == BASE_SHA
env = dict(os.environ)
env['LD_LIBRARY_PATH'] = str(CROSS / 'usr/lib/x86_64-linux-gnu') + ':' + env.get('LD_LIBRARY_PATH', '')

def inspect(path):
    return subprocess.check_output([str(CROSS / 'usr/lib/llvm-20/bin/llvm-readobj'),
        '--file-headers', '--coff-exports', '--coff-imports', str(path)], env=env, text=True)

before, after = inspect(BASELINE), inspect(dll)
assert 'IMAGE_FILE_MACHINE_AMD64' in after and 'IMAGE_FILE_DLL' in after
assert pe.parse_exports(before) == pe.parse_exports(after)
assert len(pe.parse_exports(after)) == 9
old_imports, new_imports = pe.parse_imports(before), pe.parse_imports(after)
assert {(x['kind'], x['name'].casefold()) for x in old_imports} == {(x['kind'], x['name'].casefold()) for x in new_imports}
(ROOT / 'evidence/pe-MochizukiNrRuntime.txt').write_text(after)
(ROOT / 'evidence/abi-comparison.json').write_text(json.dumps({
    'baseline_sha256': BASE_SHA, 'new_sha256': sha(dll), 'architecture': 'x64',
    'exports': pe.parse_exports(after), 'export_names_and_ordinals_unchanged': True,
    'imports_before': old_imports, 'imports_after': new_imports,
    'import_module_sets_unchanged': True,
}, indent=2) + '\n')
tests = read(ROOT / 'build/cpu/results.json')
assert tests['passed'] is True and tests['source_unchanged'] is True
assert tests['source_commit'] == expected and tests['source_manifest_sha256'] == digest
assert len(tests['steps']) == 47 and all(row['exit'] == 0 for row in tests['steps'])
review = read(ROOT / 'evidence/independent-review.json')
assert review['critical'] == review['important'] == 0
required_review = {
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiComposition110.hpp',
    'third_party/mochizuki/windows/src/core/nr_renodx.cpp',
    'third_party/mochizuki/windows/src/core/nr_renodx.hpp',
}
assert required_review <= set(review['reviewed_files'])
for name, expected_sha in review['reviewed_files'].items():
    assert sha(REPO / name) == expected_sha, 'Source changed after review: ' + name
fixture_review = read(ROOT / 'evidence/fixture-compat-review.json')
root_review = read(ROOT / 'evidence/fixture-compat-root-review.json')
assert fixture_review['critical'] == fixture_review['important'] == []
assert root_review['critical'] == root_review['important'] == 0
fixture_hashes = {row['path']: row['sha256'] for row in fixture_review['reviewed_files']}
assert not set(fixture_hashes) & set(root_review['reviewed_files'])
fixture_hashes.update(root_review['reviewed_files'])
assert len(fixture_hashes) == 21
for name, expected_sha in fixture_hashes.items():
    assert sha(REPO / name) == expected_sha, 'Fixture changed after review: ' + name
archive = ROOT / 'delivery/Mochi-R5-HF3.zip'
member = 'OptiScaler64/MochizukiNrRuntime.dll'
with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    z.write(dll, member)
with zipfile.ZipFile(archive) as z:
    assert z.namelist() == [member] and z.testzip() is None
    assert hashlib.sha256(z.read(member)).hexdigest() == sha(dll)
result = {
    'schema': 1, 'release': '1.1 base-r5-hf3-runtime',
    'source_commit': expected, 'source_manifest_sha256': digest,
    'payload': {member: {'bytes': dll.stat().st_size, 'sha256': sha(dll), 'architecture': 'x64'}},
    'archive': str(archive), 'archive_bytes': archive.stat().st_size, 'archive_sha256': sha(archive),
    'compiled_translation_units': 7, 'full_clean_runtime_build': True, 'reused_objects': 0,
    'runtime_edition_embedded': edition, 'build_stamp_pal_hash': f'{stamp_hash:016x}',
    'build_stamp_hash_embedded': True,
    'existing_runtime_exports_unchanged': True, 'import_module_sets_unchanged': True,
    'workflow_groups_passed': len(tests['steps']), 'independent_review': {'critical': 0, 'important': 0},
    'reviewed_existing_fixture_compatibility_files': len(fixture_hashes),
    'physical_gpu_or_game_executed': False, 'observed_game_failure_confirmed_fixed': False,
    'scope': 'Prepare selected Interleaved Stage pipelines/images in the existing background builder; key/admission guards, bounded insufficient-budget response, depth-view cleanup.',
    'remaining_boundary': 'Native neural feature-history and descriptor allocation remains lazy; physical driver/game timing is unmeasured.',
    'install': 'Extract into the Black Ops II game directory over HF2, preserving OptiScaler64.',
    'rollback': 'Restore the backed-up OptiScaler64/MochizukiNrRuntime.dll.',
}
(ROOT / 'delivery/manifest.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
