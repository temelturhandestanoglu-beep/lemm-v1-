#!/usr/bin/env python3
"""Build the complete official v0.1.0 PE route as the explicitly loaded MochizukiNative.dll.

The source list mirrors upstream build_asi.sh. Native module startup is owned by the
Lemmylevni route controller; InitializeASI is deliberately absent from this target.
Network/outer shader payloads come from the hash-verified matching v0.1.0 release.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pe_version

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--out', required=True, type=Path)
parser.add_argument('--tools-root', required=True, type=Path)
parser.add_argument('--glslang', required=True, type=Path)
parser.add_argument('--jobs', type=int, default=2)
parser.add_argument('--clean', action='store_true')
parser.add_argument('--development', action='store_true', help='Permit uncommitted inputs; output is not release evidence')
parser.add_argument('--incremental', action='store_true', help='Development only; reuses only identical complete input fingerprints')
parser.add_argument('--only', nargs='+', help='Development only; compile named source stems, without linking')
args = parser.parse_args()
repo, out = args.repo.resolve(), args.out.resolve()
if out.is_relative_to(repo) or out in repo.parents:
    parser.error('--out must be outside and must not contain the repository')
if (args.incremental or args.only) and not args.development:
    parser.error('partial/incremental work requires --development')
sys.path.insert(0, str(repo / 'packaging/h025/rebuild'))
from source_identity import source_revision, source_snapshot, snapshot_digest
# Verify committed bytes before deleting output or invoking any compiler. This is
# the same complete snapshot used by the host and compatibility runtime builders.
source_before = None if args.development else source_snapshot(repo)
stamp = source_revision(repo)
if args.clean and out.exists(): shutil.rmtree(out)
if out.exists() and any(out.iterdir()) and not args.incremental:
    parser.error('nonempty output requires --clean or --development --incremental')
obj = out / 'obj'; obj.mkdir(parents=True, exist_ok=True)
tools_root = args.tools_root.resolve()
if (tools_root / 'windows-cross').is_dir(): tools_root /= 'windows-cross'
llvm, msvc = tools_root / 'usr/lib/llvm-20/bin', tools_root / 'msvc'
up = repo / 'third_party/mochizuki'
pe, core = up / 'windows/src/pe', up / 'windows/src/core'
imgui = repo / 'OptiScaler/include/imgui'
minhook = repo / 'third_party/minhook'
host = repo / 'OptiScaler/dlssnr/backend'
vulkan = repo / 'external/vulkan'
env = dict(os.environ)
env['LD_LIBRARY_PATH'] = str(tools_root / 'usr/lib/x86_64-linux-gnu') + ':' + env.get('LD_LIBRARY_PATH', '')
commands = []
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def run(command, name):
    command = [str(x) for x in command]
    receipt = {'name': name, 'command': command}
    commands.append(receipt)
    p = subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True, errors='replace')
    receipt['exit_code'] = p.returncode
    (out / (name + '.log')).write_text(p.stdout + p.stderr)
    if p.returncode: print('FAIL', name, (p.stdout + p.stderr)[-14000:], flush=True)
    return p

core_names = ['nr_runtime', 'nr_native_plan', 'nr_renodx', 'nr_frame_reuse', 'nr_wilsjo2']
pe_names = ['nr_pe_log', 'nr_pe_crash', 'nr_pe_interop', 'nr_vram_ledger', 'nr_pe_vkdevice',
    'nr_pe_session', 'nr_pe_bridge', 'nr_pe_d3d12split', 'nr_pe_config', 'nr_dlssnr_model',
    'nr_pe_renodx_route', 'nr_pe_control', 'nr_screenshot', 'nr_asi_main', 'nr_asi_wilsjo2',
    'nr_asi_wilsjo2_vk', 'nr_asi_hudcap', 'nr_pe_menu', 'nr_d3d12_direct_state',
    'nr_d3d12_passthrough', 'nr_d3d12_passthrough_backend', 'nr_d3d12_passthrough_net',
    'nr_renodx_d3d12', 'nr_frame_reuse_d3d12', 'nr_d3d12_passthrough_panel']
imgui_names = ['imgui', 'imgui_draw', 'imgui_tables', 'imgui_widgets',
               'imgui_impl_dx11', 'imgui_impl_vulkan', 'imgui_impl_dx12']
sources = [core / (n + '.cpp') for n in core_names] + [pe / (n + '.cpp') for n in pe_names]
recipe = up / 'windows/build/build_asi.sh'
official_routes = set(re.findall(r'-c (windows/src/(?:core|pe)/[A-Za-z0-9_]+\.cpp)\b', recipe.read_text()))
declared_routes = {s.relative_to(up).as_posix() for s in sources}
if declared_routes != official_routes:
    raise RuntimeError('Native upstream source coverage mismatch: missing=' + repr(sorted(official_routes - declared_routes)) +
                       ', extra=' + repr(sorted(declared_routes - official_routes)))
sources += [host / 'MochizukiNative.cpp'] + [imgui / (n + '.cpp') for n in imgui_names]
sources += [minhook / 'src' / (n + '.c') for n in ['hook', 'buffer', 'trampoline', 'hde/hde64']]
assert len(sources) == 42, 'Complete native source list changed; review against upstream build_asi.sh'
manifest = {}
for folder in [up / 'windows/src', imgui, minhook, vulkan / 'include', host / 'mochizuki_runtime']:
    for f in sorted(folder.rglob('*')):
        if f.is_file() and f.suffix.lower() in {'.cpp', '.c', '.h', '.hpp', '.inl'}:
            manifest[f.relative_to(repo).as_posix()] = digest(f)
for f in host.glob('MochizukiNative*'):
    if f.is_file(): manifest[f.relative_to(repo).as_posix()] = digest(f)
for f in [Path(__file__).resolve(), recipe, vulkan / 'registry/vk.xml', up / 'windows/build/arch/rdna4.sh',
          up / 'windows/build/generate_device_chain.py', up / 'windows/build/embed_font.py',
          up / 'windows/build/vulkan_lazy.sh', repo / 'OptiScaler/menu/font/Hack-Regular.ttf',
          up / 'windows/shaders/control/menu_compose.vert', up / 'windows/shaders/control/menu_compose.frag']:
    manifest[f.relative_to(repo).as_posix()] = digest(f)
manifest.update(pe_version.source_hashes(repo, pe_version.TEMPLATE))
(out / 'source-files.json').write_text(json.dumps(manifest, indent=2) + '\n')
source_id = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
if source_before:
    for relative, sha256 in manifest.items():
        if source_before['files'].get(relative) != sha256:
            raise RuntimeError('Uncommitted native build input: ' + relative)
tool_manifest = {}
for name, path in [('clang', llvm / 'clang'), ('lld-link', llvm / 'lld-link'), ('glslang', args.glslang.resolve())]:
    p = run([path, '--version'], 'version-' + name)
    if p.returncode: sys.exit(p.returncode)
    tool_manifest[name] = {'path': str(path), 'sha256': digest(path), 'version': p.stdout.strip()}
(out / 'toolchain.json').write_text(json.dumps(tool_manifest, indent=2) + '\n')
for command, name in [
    ([sys.executable, up / 'windows/build/generate_device_chain.py', vulkan, obj / 'nr_device_chain_sizes.hpp'], 'device-chain'),
    ([sys.executable, up / 'windows/build/embed_font.py', repo / 'OptiScaler/menu/font/Hack-Regular.ttf', obj / 'nr_menu_font.hpp', 'kMenuFont'], 'menu-font'),
    ([args.glslang, '-V', '--target-env', 'vulkan1.0', '--vn', 'kMenuComposeVert', up / 'windows/shaders/control/menu_compose.vert', '-o', obj / 'menu_compose_vert.h'], 'menu-vert'),
    ([args.glslang, '-V', '--target-env', 'vulkan1.0', '--vn', 'kMenuComposeFrag', up / 'windows/shaders/control/menu_compose.frag', '-o', obj / 'menu_compose_frag.h'], 'menu-frag')]:
    if run(command, name).returncode: sys.exit(1)
system = [msvc / 'crt/include', msvc / 'sdk/include/ucrt', msvc / 'sdk/include/um',
          msvc / 'sdk/include/shared', msvc / 'sdk/include/winrt']
includes = [vulkan / 'include', up / 'windows/src', core, pe, up / 'windows/src/ui', host,
            host / 'mochizuki_runtime', host / 'mochizuki_runtime/compat', obj,
            minhook / 'include', minhook / 'src', imgui]
base = [llvm / 'clang', '--driver-mode=cl', '--target=x86_64-pc-windows-msvc', '/nologo', '/std:c++20',
        '/O2', '/EHsc', '/MT', '/DNDEBUG', '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/DNR_INT4=1', '/DNR_EMBEDDED_OWNER=1',
        '/DNR_BUILD_STAMP="0.1.0-lemmylevni-' + pe_version.read_version(repo)['text'] + '-' + stamp[:12] + '"',
        '/clang:-fms-compatibility-version=19.44', '/clang:-ferror-limit=12']
base += ['/I' + str(p) for p in includes] + ['/imsvc' + str(p) for p in system]
base += ['/FI' + str(pe / 'nr_msvc_compat.h')]
product_defines = re.findall(r'-D[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_.]+)?',
    (up / 'windows/build/arch/rdna4.sh').read_text().split('NR_PRODUCT_DEFINES=')[1])
def compile_one(source):
    name = source.stem
    target = obj / (name + '.obj')
    flags = base + (['/TC'] if source.suffix == '.c' else [])
    if name == 'nr_runtime': flags += [x.replace('-D', '/D', 1) for x in product_defines]
    command = flags + ['/c', '/Fo' + str(target), '--', source]
    fingerprint = hashlib.sha256((source_id + json.dumps([str(x) for x in command])).encode()).hexdigest()
    state = obj / (name + '.fingerprint')
    if args.incremental and target.exists() and state.exists() and state.read_text() == fingerprint:
        print('REUSED', name, flush=True); return 0, target
    p = run(command, name)
    if not p.returncode: state.write_text(fingerprint); print('COMPILED', name, flush=True)
    return p.returncode, target
selected = [s for s in sources if not args.only or s.stem in args.only]
with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
    results = list(pool.map(compile_one, selected))
(out / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
if any(c for c, _ in results) or args.only:
    sys.exit(1 if any(c for c, _ in results) else 0)

# Keep the official late Vulkan loader and generate only the COFF-compatible tail-jump assembly.
nm = run([llvm / 'llvm-nm', '--undefined-only', '--format=posix'] + [o for _, o in results], 'vulkan-symbols')
if nm.returncode: sys.exit(nm.returncode)
vk = sorted(set(re.findall(r'^(vk[A-Za-z0-9_]+)\s+U\b', nm.stdout, re.M)))
if not vk: raise RuntimeError('No Vulkan symbols found in the complete native object list')
assembly = '.text\n' + ''.join('.globl {0}\n{0}:\n  jmp *nr_vk_p_{0}(%rip)\n'.format(n) for n in vk)
assembly += '.data\n' + ''.join('.globl nr_vk_p_{0}\n.p2align 3\nnr_vk_p_{0}:\n  .quad nr_vk_unresolved\n'.format(n) for n in vk)
(obj / 'vulkan_lazy.s').write_text(assembly)
instance = re.compile(r'^vk(CreateInstance|DestroyInstance|EnumerateInstance.*|EnumeratePhysicalDevice.*|GetPhysicalDevice.*|CreateDevice|EnumerateDevice.*|GetInstanceProcAddr|GetDeviceProcAddr|Create.*SurfaceKHR|DestroySurfaceKHR|.*DebugUtils.*|.*DebugReport.*)$')
c = '#include <windows.h>\nlong nr_vk_unresolved(void) { return -3; }\n'
c += ''.join('extern void* nr_vk_p_' + n + ';\n' for n in vk)
c += 'static const char* const nr_vk_names[] = {' + ','.join('"' + n + '"' for n in vk) + '};\n'
c += 'static void* const nr_vk_fallbacks[] = {' + ','.join('(void*)nr_vk_unresolved' for _ in vk) + '};\n'
c += 'static void** const nr_vk_slots[] = {' + ','.join('&nr_vk_p_' + n for n in vk) + '};\n'
c += 'static const unsigned char nr_vk_device_level[] = {' + ','.join('0' if instance.match(n) else '1' for n in vk) + '};\n'
loader = (up / 'windows/build/vulkan_lazy.sh').read_text()
c += loader.split("cat <<'C'\n", 1)[1].split('\nC\n', 1)[0]
(obj / 'vulkan_lazy.c').write_text(c)
for command, name in [
    ([llvm / 'clang', '--target=x86_64-pc-windows-msvc', '-c', obj / 'vulkan_lazy.s', '-o', obj / 'vulkan_lazy_s.obj'], 'vulkan-lazy-asm'),
    (base + ['/TC', '/c', '/Fo' + str(obj / 'vulkan_lazy_c.obj'), '--', obj / 'vulkan_lazy.c'], 'vulkan-lazy-c')]:
    if run(command, name).returncode: sys.exit(1)
# clang-cl selects Intel syntax for inline asm. Keep the upstream x64 thunk unchanged as an external GAS TU.
main_source = (pe / 'nr_asi_main.cpp').read_text()
thunk = main_source.split('asm(R"(\n', 1)[1].split('\n)");', 1)[0]
(obj / 'nr_vk_front_thunk.s').write_text(thunk + '\n')
if run([llvm / 'clang', '--target=x86_64-pc-windows-msvc', '-c', obj / 'nr_vk_front_thunk.s',
        '-o', obj / 'nr_vk_front_thunk.obj'], 'vk-front-thunk').returncode: sys.exit(1)
libraries = ['d3d12.lib', 'd3d11.lib', 'dxgi.lib', 'ole32.lib', 'version.lib', 'kernel32.lib',
             'user32.lib', 'gdi32.lib', 'advapi32.lib', 'shell32.lib', 'psapi.lib', 'dbghelp.lib', 'd3dcompiler.lib']
link_base = [llvm / 'lld-link', '/nologo', '/MACHINE:X64', '/OPT:REF', '/OPT:ICF', '/INCREMENTAL:NO']
link_base += ['/LIBPATH:' + str(p) for p in [msvc / 'crt/lib/x86_64', msvc / 'sdk/lib/um/x86_64', msvc / 'sdk/lib/ucrt/x86_64']]
dll = out / 'MochizukiNative.dll'
probe = out / 'nr_present_probe.exe'
version_plan = pe_version.prepare_resource(repo, obj, dll.name, 'Lemmylevni Mochizuki native runtime',
                                           'dll', llvm / 'llvm-rc', system)
probe_version_plan = pe_version.prepare_resource(repo, obj, probe.name, 'Lemmylevni native Present diagnostic',
                                                 'exe', llvm / 'llvm-rc', system)
for plan, label in ((version_plan, 'version-resource'), (probe_version_plan, 'probe-version-resource')):
    if run(plan['command'], label).returncode: sys.exit(1)
link = link_base + ['/DLL', '/OUT:' + str(dll), '/IMPLIB:' + str(out / 'MochizukiNative.lib')]
link += [o for _, o in results] + [obj / 'vulkan_lazy_s.obj', obj / 'vulkan_lazy_c.obj', obj / 'nr_vk_front_thunk.obj', version_plan['resource']] + libraries
if run(link, 'link').returncode: sys.exit(1)
if compile_one(pe / 'nr_present_probe.cpp')[0]: sys.exit(1)
if run(link_base + ['/SUBSYSTEM:CONSOLE', '/OUT:' + str(probe), obj / 'nr_present_probe.obj', probe_version_plan['resource']] + libraries, 'present-probe-link').returncode: sys.exit(1)
inspection = run([llvm / 'llvm-readobj', '--coff-imports', '--coff-exports', dll], 'pe-inspection')
if inspection.returncode: sys.exit(1)
if 'Name: MochizukiNativeGetApi' not in inspection.stdout or 'Name: InitializeASI' in inspection.stdout or 'name: vulkan-1.dll' in inspection.stdout.lower():
    raise RuntimeError('Native explicit-load ABI or lazy Vulkan boundary failed')
try:
    version_record = pe_version.verify_pe(dll, version_plan['expected'])
    probe_version_record = pe_version.verify_pe(probe, probe_version_plan['expected'])
    changed = [n for n, before in manifest.items() if not (repo / n).exists() or digest(repo / n) != before]
    if changed:
        raise RuntimeError('Inputs changed during build: ' + ', '.join(changed[:12]))
    source_after = None if args.development else source_snapshot(repo)
    if source_before != source_after:
        raise RuntimeError('Complete source snapshot changed during build; native DLL cannot be released')
except Exception:
    dll.unlink(missing_ok=True)
    probe.unlink(missing_ok=True)
    raise
if source_before:
    (out / 'source-manifest.json').write_text(json.dumps(source_before, ensure_ascii=False, indent=2) + '\n')
result = {'passed': True, 'release_evidence': not args.development, 'source_revision': stamp,
          'source_manifest_sha256': snapshot_digest(source_before) if source_before else None,
          'source_manifest_sha256_after': snapshot_digest(source_after) if source_after else None,
          'source_file_count': len(source_before['files']) if source_before else None,
          'runtime_source_manifest_file': 'source-files.json',
          'runtime_source_manifest_sha256': digest(out / 'source-files.json'),
          'runtime_source_file_count': len(manifest),
          'full_clean_build': not args.incremental and not args.only,
          'source_matches_revision': not args.development, 'source_unchanged': True,
          'build_script_sha256': digest(Path(__file__).resolve()),
          'compiled_translation_units': len(sources),
          'compiled_source_files': [s.relative_to(repo).as_posix() for s in sources],
          'official_route_source_files': sorted(official_routes), 'official_build_recipe_sha256': digest(recipe),
          'vulkan_entry_points': len(vk), 'source_built_native_routes': True,
          'font': 'Retained licensed Lemmylevni Hack Regular', 'imgui': str(imgui.relative_to(repo)),
          'embedded_flags': ['NR_EMBEDDED_OWNER=1', 'NR_INT4=1'], 'product_defines': product_defines,
          'file': str(dll), 'bytes': dll.stat().st_size, 'sha256': digest(dll),
          'present_probe_sha256': digest(probe), 'physical_gpu_tested': False,
          'pe_version': version_record, 'version_source_sha256': version_plan['source_sha256'],
          'version_resource_sha256': digest(version_plan['resource']),
          'version_resource_tool_sha256': digest(llvm / 'llvm-rc'),
          'present_probe': {'file': str(probe), 'bytes': probe.stat().st_size, 'sha256': digest(probe),
                            'architecture': 'x64', 'pe_version': probe_version_record,
                            'version_resource_sha256': digest(probe_version_plan['resource'])}}
(out / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
(out / 'build-result.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
