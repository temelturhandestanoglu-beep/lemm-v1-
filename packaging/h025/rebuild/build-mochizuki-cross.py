#!/usr/bin/env python3
"""Cross-build the unified Mochizuki runtime using the upstream MSVC recipe.

Only the DLL is built here. The pinned v0.1.0 official shader payload and verified
Lemmylevni extension payload are assembled separately by packaging/v110/build.py.
This script does not generate model data or an installable asset package.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import pe_version
from source_identity import source_snapshot, snapshot_digest

ROOT = Path.cwd()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--out', type=Path, default=ROOT / 'mochi-cross-build')
parser.add_argument('--jobs', type=int, default=3)
parser.add_argument('--tools-root', type=Path, required=True)
parser.add_argument('--glslang', type=Path, required=True)
parser.add_argument('--vulkan-include', type=Path)
parser.add_argument('--vulkan-lib', type=Path, help='Existing Vulkan loader import library')
parser.add_argument('--clean', action='store_true')
args = parser.parse_args()
repo, out = args.repo.resolve(), args.out.resolve()
if out == repo or out in repo.parents:
    parser.error('--out must not contain the source repository')
# Reject modified committed inputs before deleting output or running a tool.
source_before = source_snapshot(repo)
source_commit = source_before['revision']
build_script_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
if args.clean and out.exists():
    import shutil
    shutil.rmtree(out)
if out.exists() and any(out.iterdir()):
    parser.error('Nonempty output requires --clean; retained objects are not release evidence')
obj = out / 'obj'
obj.mkdir(parents=True, exist_ok=True)
tools = args.tools_root.resolve()
if (tools / 'windows-cross').is_dir():
    tools = tools / 'windows-cross'
llvm = tools / 'usr/lib/llvm-20/bin'
msvc = tools / 'msvc'
up = repo / 'third_party/mochizuki'
runtime = repo / 'OptiScaler/dlssnr/backend/mochizuki_runtime'
glslang = args.glslang.resolve()
vulkan = args.vulkan_include.resolve() if args.vulkan_include else repo / 'external/vulkan/include'
env = dict(os.environ)
env['LD_LIBRARY_PATH'] = str(tools / 'usr/lib/x86_64-linux-gnu') + ':' + env.get('LD_LIBRARY_PATH', '')
system = [msvc / 'crt/include', msvc / 'sdk/include/ucrt', msvc / 'sdk/include/um',
          msvc / 'sdk/include/shared', msvc / 'sdk/include/winrt']
commands = []

def runtime_source_hashes():
    hashes = {}
    for base_path in [up / 'windows/src/core', runtime]:
        for path in sorted(base_path.rglob('*')):
            if path.is_file() and path.suffix in {'.cpp','.hpp','.h','.comp','.def'}:
                hashes[path.relative_to(repo).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    hashes.update(pe_version.source_hashes(repo, pe_version.TEMPLATE))
    return hashes

def committed_shader_digest(source):
    relative = source.relative_to(repo).as_posix()
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if source_before['files'].get(relative) != digest:
        raise RuntimeError('Uncommitted runtime build input: ' + relative)
    return digest

source_hashes = runtime_source_hashes()
for relative, digest in source_hashes.items():
    # source_snapshot rejects untracked includes; GLSL .comp files also feed
    # this builder and must never silently replace the retained helpers.
    if source_before['files'].get(relative) != digest:
        raise RuntimeError('Uncommitted runtime build input: ' + relative)
(out / 'source-files.json').write_text(json.dumps(source_hashes, indent=2) + '\n')
tool_records = {}
for name, command in [('clang', [llvm / 'clang', '--version']),
                      ('lld-link', [llvm / 'lld-link', '--version']),
                      ('glslang', [glslang, '--version'])]:
    p = subprocess.run(command, env=env, capture_output=True, text=True)
    if p.returncode: raise SystemExit(p.stdout + p.stderr)
    tool_records[name] = {'path': str(command[0]), 'sha256': hashlib.sha256(command[0].read_bytes()).hexdigest(), 'version': p.stdout.strip()}
(out / 'toolchain.json').write_text(json.dumps(tool_records, indent=2) + '\n')

def run(command, name):
    receipt = {'name': name, 'cwd': str(repo), 'command': [str(x) for x in command]}
    commands.append(receipt)
    p = subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True, errors='replace')
    receipt['exit_code'] = p.returncode
    (out / (name + '.log')).write_text(p.stdout + p.stderr)
    if p.returncode:
        print('FAIL', name, (p.stdout + p.stderr)[-12000:], flush=True)
    return p.returncode

# Build the retained private RDNA3 diagnostic probes. They do not gate the official
# gfx11 ACO path. The old MZ_STAGE_DUMP/MZ_SEQ implementations are absent in v0.1.0,
# so their unused embedded shader headers are not generated or copied.
# Tool versions/hashes below state the actual compiler instead of implying the Windows recipe's pin.
helper_shaders = {'generated': {}, 'retained': {}}
for name in ['acc32', 'acc16', 'fraga', 'fragb', 'halves', 'kswap']:
    target = obj / 'rdna3_probe'
    target.mkdir(exist_ok=True)
    source = runtime / 'rdna3_probe' / (name + '.comp')
    source_digest = committed_shader_digest(source)
    if run([glslang, '--target-env', 'vulkan1.3', '--vn', 'mzr3_probe_' + name,
            '-o', target / (name + '.h'), source], 'probe-' + name):
        sys.exit(1)
    header = target / (name + '.h')
    helper_shaders['generated']['rdna3_probe/' + name] = {
        'source': source.relative_to(repo).as_posix(),
        'source_sha256': source_digest,
        'output': header.relative_to(out).as_posix(),
        'header_sha256': hashlib.sha256(header.read_bytes()).hexdigest()}
if run([sys.executable, repo / 'tools/build-nr-fast-single.py', '--glslang', glslang, '--check'], 'verify-fast-single-shaders'):
    sys.exit(1)

recipe_path = repo / 'tools/build-mochizuki-runtime.cmd'
recipe = recipe_path.read_text()
defines = re.search(r'set "NR_DEFINES=(.*?)"', recipe).group(1).split()
cflags = re.search(r'set "CFLAGS=(.*?)"', recipe).group(1).split()
assert '/DNR_LEMMY_NATIVE_UI=1' in cflags, 'unified runtime must not install its standalone panel'
mzi = re.search(r'set "MZI=(.*?)"', recipe).group(1).split()
includes = [vulkan, up / 'windows/src/core', runtime / 'compat',
            repo / 'OptiScaler/dlssnr/backend/lmxxf_runtime', obj, obj / 'rdna3_probe']
base = [str(llvm / 'clang'), '--driver-mode=cl', '--target=x86_64-pc-windows-msvc'] + cflags
base += ['/DNR_EMBEDDED_OWNER=1']
# ACO imports contain the PAL adapter's transformed machine code. Do not reuse
# a previous runtime's import after changing its splice implementation.
# 1.1.6 A9: the stamp is the splice implementation itself, not the whole source commit. With the commit every
# release missed the whole aco-cache and recompiled the network on first launch (50-70 s) although records,
# carriers and driver (all in the key already) were unchanged.
ACO_SPLICE_SOURCES = ('windows/src/core/nr_pipeline_binary.hpp', 'windows/src/core/nr_pal_binary.hpp')
aco_cache_stamp = 'aco-' + hashlib.sha256(b''.join((up / name).read_bytes() for name in ACO_SPLICE_SOURCES)).hexdigest()[:32]
base += ['/DNR_BUILD_STAMP="' + aco_cache_stamp + '"']
base += ['/clang:-fms-compatibility-version=19.44', '/clang:-ferror-limit=12']
base += ['/I' + str(p) for p in includes] + ['/imsvc' + str(p) for p in system]
sources = [
    (up / 'windows/src/core/nr_runtime.cpp', defines + mzi),
    (up / 'windows/src/core/nr_native_plan.cpp', []),
    (up / 'windows/src/core/nr_renodx.cpp', []),
    (up / 'windows/src/core/nr_wilsjo2.cpp', []),
    (runtime / 'mz_interpose.cpp', []),
    (runtime / 'MochizukiNrRuntime.cpp', ['/DLMXXF_NR_RUNTIME_EXPORTS']),
    (runtime / 'mz_rdna3.cpp', []),
]

def compile_one(entry):
    source, flags = entry
    name = source.stem
    target = obj / (name + '.obj')
    code = run(base + flags + ['/c', '/Fo' + str(target), '--', str(source)], name)
    if not code:
        print('COMPILED', name, flush=True)
    return code, target

with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
    results = list(pool.map(compile_one, sources))
(out / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
if any(code for code, _ in results):
    print('COMPILE FAILED', sum(bool(code) for code, _ in results), 'of', len(results))
    sys.exit(1)
dll = out / 'MochizukiNrRuntime.dll'
version_plan = pe_version.prepare_resource(repo, obj, dll.name, 'Lemmylevni Mochizuki NR runtime',
                                           'dll', llvm / 'llvm-rc', system)
if run(version_plan['command'], 'version-resource'):
    sys.exit(1)
link = [str(llvm / 'lld-link'), '/nologo', '/DLL', '/MACHINE:X64', '/OPT:REF', '/OPT:ICF',
        '/INCREMENTAL:NO', '/OUT:' + str(dll), '/IMPLIB:' + str(out / 'MochizukiNrRuntime.lib'),
        '/DEF:' + str(runtime / 'MochizukiNrRuntime.def')]
link += ['/LIBPATH:' + str(p) for p in [msvc / 'crt/lib/x86_64',
        msvc / 'sdk/lib/um/x86_64', msvc / 'sdk/lib/ucrt/x86_64']]
link += [str(path) for _, path in results] + [str(version_plan['resource'])]
link += [str(args.vulkan_lib.resolve() if args.vulkan_lib else repo / 'OptiScaler/library/vulkan/vulkan-1.lib'), 'd3d12.lib', 'shell32.lib',
         'kernel32.lib', 'user32.lib', 'advapi32.lib', 'ole32.lib']
code = run(link, 'link')
(out / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
if code:
    sys.exit(code)
try:
    version_record = pe_version.verify_pe(dll, version_plan['expected'])
    source_after = source_snapshot(repo)
    if source_after != source_before:
        raise RuntimeError('Source changed during build; DLL cannot be released')
    if runtime_source_hashes() != source_hashes:
        raise RuntimeError('Runtime build inputs changed during build; DLL cannot be released')
except Exception:
    dll.unlink(missing_ok=True)
    raise
(out / 'source-manifest.json').write_text(json.dumps(source_before, ensure_ascii=False, indent=2) + '\n')
data = dll.read_bytes()
result = {'file': str(dll), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
          'compiled_translation_units': len(sources), 'native_runtime_dll_only': True,
          'pe_version': version_record, 'version_source_sha256': version_plan['source_sha256'],
          'version_resource_sha256': pe_version.sha(version_plan['resource']),
          'version_resource_tool_sha256': pe_version.sha(llvm / 'llvm-rc'),
          'shader_payload': 'Mochi v0.1.0 a0b75c37 full payload plus pinned Lemmylevni extension shaders',
          'source_commit': source_commit,
          'aco_cache_stamp': aco_cache_stamp,
          'aco_cache_stamp_sources': ['third_party/mochizuki/' + name for name in ACO_SPLICE_SOURCES],
          'source_revision': source_commit,
          'passed': True,
          'build_script_sha256': build_script_sha256,
          'upstream_recipe_sha256': hashlib.sha256(recipe_path.read_bytes()).hexdigest(),
          'full_clean_build': True,
          'source_matches_revision': True, 'source_unchanged': True,
          'source_manifest_sha256': snapshot_digest(source_before),
          'source_manifest_sha256_after': snapshot_digest(source_after),
          'source_file_count': len(source_before['files']),
          'runtime_source_manifest_file': 'source-files.json',
          'runtime_source_manifest_sha256': hashlib.sha256((out / 'source-files.json').read_bytes()).hexdigest(),
          'runtime_source_file_count': len(source_hashes),
          'helper_shaders': helper_shaders,
          'runtime_tested': False}
(out / 'build-result.json').write_text(json.dumps(result, indent=2) + '\n')
print('BUILD OK', json.dumps(result, indent=2), flush=True)
