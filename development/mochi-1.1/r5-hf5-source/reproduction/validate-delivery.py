#!/usr/bin/env python3
"""Validate the frozen HF5 core repair and create exactly the one required DLL patch."""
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
ROOT = Path('/workspace/library-files/lemmylevni-r5-hf5-20261129')
REPO = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix')
HF4 = Path('/workspace/library-files/lemmylevni-r5-hf4-20261129')
CROSS = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain/tools/windows-cross')
BASE = '06222f809475575e7edabd990bdbf56f089eaabc'
CORE_BASE_SHA = '0dc0e2bed3d101b18a308508035356ab39be5e44b6bc26858f2f695ef5635d24'
RUNTIME_SHA = '2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154'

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

def git(*args):
    return subprocess.check_output(['git', *args], cwd=REPO)

identity = load('hf5_source_identity', REPO / 'packaging/h025/rebuild/source_identity.py')
pe = load('hf5_pe_validation', REPO / 'packaging/h024/rebuild-tools/verify-h024-build.py')
expected = (ROOT / 'notes/expected-commit.txt').read_text().strip()
assert git('rev-parse', 'HEAD').decode().strip() == expected
assert not git('status', '--porcelain').strip()
snapshot = identity.source_snapshot(REPO)
digest = identity.snapshot_digest(snapshot)
tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
assert (ROOT / 'notes/expected-tree.txt').read_text().strip() == tree
build = ROOT / 'build/core'
report = read(build / 'build-result.json')
assert all(report.get(key) is True for key in ('passed', 'full_clean_build', 'source_matches_revision', 'source_unchanged'))
assert report['source_revision'] == expected
assert report['source_manifest_sha256'] == digest == report['source_manifest_sha256_after']
assert report['compiled_translation_units'] == 283
assert read(build / 'source-manifest.json') == snapshot
execution = read(ROOT / 'build/core-execution.json')
assert execution['source_commit'] == expected and execution['exit_code'] == 0
console = (ROOT / 'build/core-console.log').read_text()
assert sum(line.startswith('COMPILED ') for line in console.splitlines()) == 283
assert not any(line.startswith('CACHED ') for line in console.splitlines())
for shader in ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders'):
    assert report[shader]['passed'] is True
dll = build / 'OptiScaler.dll'
assert dll.stat().st_size == report['bytes'] and sha(dll) == report['sha256']
assert b'base-r5-hf5' in dll.read_bytes() and expected[:12].encode() in dll.read_bytes()

baseline = HF4 / 'build/core/OptiScaler.dll'
runtime = HF4 / 'build/nr/MochizukiNrRuntime.dll'
assert sha(baseline) == CORE_BASE_SHA and sha(runtime) == RUNTIME_SHA
assert b'Mochi 0.1.0 / Lemmylevni 1.1 base-r5-hf4' in runtime.read_bytes()
assert not git('diff', BASE, expected, '--', 'OptiScaler/dlssnr/backend/mochizuki_runtime', 'third_party/mochizuki/windows').strip()
env = {**os.environ, 'LD_LIBRARY_PATH': str(CROSS / 'usr/lib/x86_64-linux-gnu') + ':' + os.environ.get('LD_LIBRARY_PATH', '')}
def inspect(path):
    return subprocess.check_output([str(CROSS / 'usr/lib/llvm-20/bin/llvm-readobj'), '--file-headers',
                                    '--coff-exports', '--coff-imports', str(path)], env=env, text=True)
before, after = inspect(baseline), inspect(dll)
assert 'IMAGE_FILE_MACHINE_AMD64' in after and 'IMAGE_FILE_DLL' in after
assert pe.parse_exports(before) == pe.parse_exports(after)
old_imports, new_imports = pe.parse_imports(before), pe.parse_imports(after)
assert {(item['kind'], item['name'].casefold()) for item in old_imports} == {(item['kind'], item['name'].casefold()) for item in new_imports}
(ROOT / 'evidence/pe-OptiScaler.dll.txt').write_text(after)
abi = {'core_baseline_sha256': CORE_BASE_SHA, 'core_new_sha256': sha(dll),
       'export_names_and_ordinals_unchanged': True, 'exports': pe.parse_exports(after),
       'import_module_sets_unchanged': True, 'imports_before': old_imports, 'imports_after': new_imports,
       'runtime_unchanged': True, 'runtime_sha256': RUNTIME_SHA,
       'runtime_source_edition': 'Mochi 0.1.0 / Lemmylevni 1.1 base-r5-hf4'}
(ROOT / 'evidence/abi-comparison.json').write_text(json.dumps(abi, indent=2) + '\n')

tests = read(ROOT / 'build/cpu/results.json')
assert tests['passed'] is True and tests['source_unchanged'] is True
assert tests['source_commit'] == expected and tests['source_manifest_sha256'] == digest
assert len(tests['steps']) == 48 and all(item['exit'] == 0 for item in tests['steps'])
review = read(ROOT / 'evidence/independent-review.json')
assert review['critical'] == review['important'] == 0
assert review['source_commit'] == expected
changed = set(git('diff', '--name-only', BASE, expected).decode().splitlines())
assert changed == set(review['reviewed_files'])
for name, expected_sha in review['reviewed_files'].items():
    assert sha(REPO / name) == expected_sha, 'Source changed after review: ' + name

member = 'OptiScaler64/OptiScaler.dll'
archive = ROOT / 'delivery/Mochi-R5-HF5.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    z.write(dll, member)
with zipfile.ZipFile(archive) as z:
    assert z.namelist() == [member] and z.testzip() is None
    assert hashlib.sha256(z.read(member)).hexdigest() == sha(dll)
result = {
    'schema': 1, 'release': '1.1 base-r5-hf5', 'base_source_commit': BASE,
    'source_commit': expected, 'source_tree': tree, 'source_manifest_sha256': digest,
    'payload': {member: {'path': str(dll), 'bytes': dll.stat().st_size, 'sha256': sha(dll), 'architecture': 'x64'}},
    'archive': str(archive), 'archive_bytes': archive.stat().st_size, 'archive_sha256': sha(archive),
    'full_clean_core_build': True, 'compiled_translation_units': {'core': 283}, 'reused_objects': 0,
    'runtime_rebuilt': False, 'required_existing_runtime': {'release': 'base-r5-hf4', 'sha256': RUNTIME_SHA},
    'existing_exports_unchanged': True, 'import_module_sets_unchanged': True,
    'workflow_groups_passed': len(tests['steps']),
    'independent_review': {key: review[key] for key in ('critical', 'important', 'minor')},
    'physical_gpu_or_game_executed': False, 'observed_game_failure_confirmed_fixed': False,
    'scope': 'Bounded completion observation of the independent guide producer; precise PrepareGuides operation details and flow-provider transition evidence.',
    'remaining_boundary': 'The HF4 GuidePrepare172ms stall was not attributable to one API. This patch instruments that gap; a new physical game test is required. IL3/off/IL2 capacity reuse was not exercised in the latest game log.',
    'install': 'With game closed, back up and replace only OptiScaler64/OptiScaler.dll over the existing HF4 installation.',
    'rollback': 'Restore the backed-up HF4 OptiScaler.dll.',
}
(ROOT / 'delivery/manifest.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
