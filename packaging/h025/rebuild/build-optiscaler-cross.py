#!/usr/bin/env python3
"""Build the full Release|x64 vcxproj using clang-cl/lld on Linux.

Reads source lists, per-file definitions/includes, release dependencies and delay
loads from the project. Generated metadata, resource and object files stay outside
the repository. Does not run Windows postbuild packaging hooks.
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import xml.etree.ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import pe_version
from source_identity import source_revision, source_snapshot, snapshot_digest

def case_insensitive_overlay(roots, output):
    """Match the header lookup behavior of a Windows filesystem on Linux."""
    def directory(path):
        children = []
        for child in sorted(path.iterdir()):
            if child.name in {'.git', '.superpowers', '__pycache__'}:
                continue
            if child.is_dir():
                node = directory(child)
                if node['contents']:
                    children.append(node)
            elif child.suffix.lower() in {'.h', '.hpp', '.inl', '.inc', '.c', '.cpp', '.def', '.hlsli'}:
                children.append({'type': 'file', 'name': child.name, 'external-contents': str(child)})
        return {'type': 'directory', 'name': path.name, 'contents': children}
    nodes = []
    for root in roots:
        node = directory(root)
        node['name'] = str(root)
        nodes.append(node)
    output.write_text(json.dumps({'version': 0, 'case-sensitive': False,
                                  'use-external-names': False, 'roots': nodes}))

ROOT = Path(__file__).resolve().parent
DEFAULT_TOOLS = ROOT.parent.parent / 'buildenv/work/tools'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--out', type=Path, default=ROOT / 'host-build')
parser.add_argument('--jobs', type=int, default=4)
parser.add_argument('--tools-root', type=Path, default=DEFAULT_TOOLS, help='Directory containing windows-cross/ and pwsh-7.4.6/')
parser.add_argument('--only', help='Compile matching relative paths only; no link')
parser.add_argument('--no-pch', action='store_true')
parser.add_argument('--reuse-objects-except', help='Controlled incremental follow-up: rebuild matching paths and link all existing objects. Requires the immediately preceding full compile journal.')
parser.add_argument('--skip-generate', action='store_true')
parser.add_argument('--clean', action='store_true', help='Delete prior object files before compiling')
parser.add_argument('--shader-compiler', type=Path, help='Pinned D3DCompile host for the embedded F5 SM5 shader')
parser.add_argument('--windows-runner', type=Path, help='Task-local PE CPU runner for the shader compiler')
parser.add_argument('--shader-verify-only', action='store_true',
                    help='CI without the pinned SM5 host: do not recompile the embedded SM5 shaders; verify the '
                         'checked-in bytecode against its recorded source closure (F5) or pinned source/header '
                         'hashes (Daniel Fast) and require it in the linked DLL. Recorded as shader_mode=verify-source.')
args = parser.parse_args()
if args.shader_verify_only == bool(args.shader_compiler or args.windows_runner):
    parser.error('pass either --shader-compiler with --windows-runner, or --shader-verify-only')
if not args.shader_verify_only and not (args.shader_compiler and args.windows_runner):
    parser.error('compilation requires both --shader-compiler and --windows-runner')
SHADER_MODE = 'verify-source' if args.shader_verify_only else 'compile'
# Daniel Fast SM5 source/header pair checked with the pinned D3DCompile host (--check) for release 1.1.5
# (b885f390). A changed HLSL or header must be regenerated with that host and these pins updated.
DANIEL_FAST_PINS = {'OptiScaler/dlssnr/backend/DanielFast.hlsl':
                        '8b2b2c9716147a9f765d5ca93de176df45f0b9d168c33b68597df9f459e62eb3',
                    'OptiScaler/dlssnr/backend/DanielFastBytecode.h':
                        '5bd3f6c77f71cf9b89215386576c55676b6dfff9fa0db4afc710a333400fcfda'}
REPO = args.repo.resolve()
source_before = source_snapshot(REPO)
version_inputs = pe_version.source_hashes(REPO, "OptiScaler/OptiScaler.rc")
version_expected = pe_version.read_version(REPO)
if any(source_before["files"].get(name) != digest for name, digest in version_inputs.items()):
    raise RuntimeError("Uncommitted version resource input")
PROJECT = REPO / 'OptiScaler'
OUT = args.out.resolve()
OBJ = OUT / 'obj'
TOOL_ROOT = args.tools_root.resolve()
TOOLS = TOOL_ROOT / 'windows-cross'
LLVM = TOOLS / 'usr/lib/llvm-20/bin'
MSVC = TOOLS / 'msvc'
if args.reuse_objects_except and (args.clean or args.only):
    parser.error('--reuse-objects-except cannot be combined with --clean or --only')
if args.reuse_objects_except and not (OUT / 'commands.json').is_file():
    parser.error('--reuse-objects-except requires a prior complete compile journal')
if args.clean and OBJ.exists():
    shutil.rmtree(OBJ)
for directory in [OUT, OBJ]:
    directory.mkdir(parents=True, exist_ok=True)
env = os.environ.copy()
env['LD_LIBRARY_PATH'] = str(TOOLS / 'usr/lib/x86_64-linux-gnu') + ':' + env.get('LD_LIBRARY_PATH', '')
env['PATH'] = str(LLVM) + ':' + str(TOOL_ROOT / 'pwsh-7.4.6') + ':' + env.get('PATH', '')
ns = {'v': 'http://schemas.microsoft.com/developer/msbuild/2003'}
xml = ET.parse(PROJECT / 'OptiScaler.vcxproj').getroot()

def expand(value):
    return value.replace('$(ProjectDir)', str(PROJECT) + '/').replace('$(SolutionDir)', str(REPO) + '/') \
        .replace('$(IntDir)', str(OBJ) + '/').replace('\\', '/')

def pieces(value):
    return [expand(item) for item in (value or '').split(';') if item and '%(' not in item]

def release_node(tag, child=None):
    for element in xml.findall('v:' + tag, ns):
        if "=='Release|x64'" in element.attrib.get('Condition', '') and (not child or element.find('v:' + child, ns) is not None):
            return element
    raise RuntimeError(f'Release node missing: {tag}')

properties = release_node('PropertyGroup', 'IncludePath')
definitions = release_node('ItemDefinitionGroup')
includes = pieces(properties.find('v:IncludePath', ns).text)
includes.append(str(OBJ))
libpaths = pieces(properties.find('v:LibraryPath', ns).text)
cpp = definitions.find('v:ClCompile', ns)
link = definitions.find('v:Link', ns)
macros = pieces(cpp.find('v:PreprocessorDefinitions', ns).text) + ['UNICODE', '_UNICODE']
system_includes = [MSVC / 'crt/include', MSVC / 'sdk/include/ucrt', MSVC / 'sdk/include/um',
                   MSVC / 'sdk/include/shared', MSVC / 'sdk/include/winrt']
overlay = OUT / 'windows-header-case.json'
case_insensitive_overlay([PROJECT, REPO / 'external', *system_includes], overlay)
common = [str(LLVM / 'clang'), '--driver-mode=cl', '--target=x86_64-pc-windows-msvc',
          '/nologo', '/std:c++latest', '/utf-8', '/MD', '/EHsc', '/O2', '/Ob2', '/Gy', '/Gw', '/fp:fast',
          '/Zc:__cplusplus', '/Zc:preprocessor', '/W0', '/bigobj',
          '/clang:-fms-compatibility-version=19.44', '/clang:-ferror-limit=12']
common += ['/D' + value for value in macros]
common += ['/I' + value for value in includes]
common += ['/imsvc' + str(value) for value in system_includes]
common += ['/clang:-ivfsoverlay', '/clang:' + str(overlay)]

commands = []
command_lock = threading.Lock()
def run(command, name, cwd=PROJECT):
    with command_lock:
        receipt = {'name': name, 'cwd': str(cwd), 'command': command}
        commands.append(receipt)
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, errors='replace')
    receipt['exit_code'] = result.returncode
    (OUT / (name + '.log')).write_text(result.stdout + result.stderr)
    if result.returncode:
        print('FAIL', name, 'exit', result.returncode, '\n', (result.stdout + result.stderr)[-14000:], flush=True)
    (OUT / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
    return result.returncode

# The shipped compute bytecode is checked in. Always recompile and compare it
# before compiling host objects, including --skip-generate / incremental builds.
# All generated artifacts stay under OUT; a clean build never refreshes source.
f5_smooth = ([sys.executable, str(REPO / 'tools/build-f5-smooth-shader.py'), '--repo', str(REPO),
              '--out', str(OBJ / 'f5-smooth'), '--verify-source'] if args.shader_verify_only else
             [sys.executable, str(REPO / 'tools/build-f5-smooth-shader.py'), '--repo', str(REPO),
              '--shader-compiler', str(args.shader_compiler.resolve()), '--windows-runner', str(args.windows_runner.resolve()),
              '--out', str(OBJ / 'f5-smooth'), '--check'])
if run(f5_smooth, 'verify-f5-smooth-shader'):
    sys.exit(1)
f5_smooth_report = json.loads((OBJ / 'f5-smooth/results.json').read_text())

f5_match = ([sys.executable, str(REPO / 'tools/build-f5-smooth-shader.py'), '--repo', str(REPO),
             '--entry', 'Match', '--out', str(OBJ / 'f5-match'), '--verify-source'] if args.shader_verify_only else
            [sys.executable, str(REPO / 'tools/build-f5-smooth-shader.py'), '--repo', str(REPO),
             '--entry', 'Match', '--shader-compiler', str(args.shader_compiler.resolve()),
             '--windows-runner', str(args.windows_runner.resolve()), '--out', str(OBJ / 'f5-match'), '--check'])
if run(f5_match, 'verify-f5-match-shader'):
    sys.exit(1)
f5_match_report = json.loads((OBJ / 'f5-match/results.json').read_text())

source_detail = [sys.executable, str(REPO / 'tools/build-nr-source-detail-shader.py'),
                 '--source', str(PROJECT / 'dlssnr/amd/NrSourceDetail.hlsl'),
                 '--header', str(PROJECT / 'dlssnr/amd/NrSourceDetailShader.h'),
                 '--dxc', str(TOOLS / 'dxc/bin/dxc'),
                 '--out', str(OBJ / 'nr-source-detail'), '--check']
if run(source_detail, 'verify-nr-source-detail-shader'):
    sys.exit(1)

if args.shader_verify_only:
    daniel_pin_actual = {name: source_before['files'].get(name) for name in DANIEL_FAST_PINS}
    (OBJ / 'daniel-fast').mkdir(parents=True, exist_ok=True)
    (OBJ / 'daniel-fast/pins.json').write_text(json.dumps(dict(expected=DANIEL_FAST_PINS, actual=daniel_pin_actual),
                                                          indent=2) + '\n')
    if daniel_pin_actual != DANIEL_FAST_PINS:
        print('FAIL verify-daniel-fast-shaders: source/header differ from the pins; regenerate with the pinned host',
              json.dumps(daniel_pin_actual, indent=2), flush=True)
        sys.exit(1)
    daniel_fast_header = (PROJECT / 'dlssnr/backend/DanielFastBytecode.h').read_bytes()
else:
    daniel_fast = [sys.executable, str(REPO / 'tools/build-daniel-fast-shaders.py'),
                   '--compiler', str(args.shader_compiler.resolve()),
                   '--runner', str(args.windows_runner.resolve()),
                   '--out', str(OBJ / 'daniel-fast'), '--check']
    if run(daniel_fast, 'verify-daniel-fast-shaders'):
        sys.exit(1)
    daniel_fast_header = (OBJ / 'daniel-fast/DanielFastBytecode.h').read_bytes()
daniel_fast_bytecode = {
    name: bytes(int(value, 16) for value in re.findall(r'0x([0-9a-fA-F]{2})', body))
    for name, body in re.findall(r'inline constexpr unsigned char (\w+)\[\] = \{(.*?)\};',
                                 daniel_fast_header.decode('ascii'), re.S)
}
if set(daniel_fast_bytecode) != {'Prep', 'Coefficients', 'Mean', 'Apply'} or any(
        not code.startswith(b'DXBC') for code in daniel_fast_bytecode.values()):
    raise RuntimeError('Daniel Fast shader inventory differs from the verified four-stage pipeline')

scene_transient = [sys.executable, str(REPO / 'tools/build-scene-transient-shader.py'),
                   '--dxc', str(TOOLS / 'dxc/bin/dxc'),
                   '--out', str(OBJ / 'scene-transient'), '--check']
if run(scene_transient, 'verify-scene-transient-shader'):
    sys.exit(1)

# 1.3.6: both default and opt-in shader variants must match their checked headers.
for label,script,extra in [('nr-trust','build-nr-trust-shader.py',[]),
                           ('nr-exposure','build-nr-trust-shader.py',['--exposure']),
                           ('nr-layers','build-nr-layers-shader.py',[]),
                           ('nr-colour-guard','build-nr-colour-guard-shader.py',[])]:
    command=[sys.executable,str(REPO/'tools'/script),'--dxc',str(TOOLS/'dxc/bin/dxc'),
             '--out',str(OBJ/label),'--check',*extra]
    if run(command,'verify-'+label):
        sys.exit(1)

if not args.skip_generate:
    pwsh = TOOL_ROOT / 'pwsh-7.4.6/pwsh'
    identity = [str(pwsh), '-NoProfile', '-File', str(REPO / 'tools/write-amd-graphics-source-id.ps1'),
                '-ProjectDirectory', str(PROJECT), '-OutputPath', str(OBJ / 'amd_graphics_source_id.h')]
    if run(identity, 'generate-source-identity'):
        sys.exit(1)
    dxc = TOOLS / 'dxc/bin/dxc'
    shaders = [str(pwsh), '-NoProfile', '-File', str(REPO / 'tools/gen_ffx_opticalflow.ps1'),
               '-SdkDirectory', str(REPO / 'external/FidelityFX-SDK-v2'),
               '-OutputDirectory', str(OBJ / 'ffx-of'), '-DxcPath', str(dxc)]
    if run(shaders, 'generate-optical-flow'):
        sys.exit(1)

stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M%S')
revision = source_revision(REPO)
(OBJ / 'resource_build_date.h').write_text(f'#define VER_BUILD_DATE "{stamp}"\n')
(OBJ / 'resource_build_revision.h').write_text(f'#define OPTI_SOURCE_REVISION "{revision}"\n')
(OBJ / 'resource_build_commit.h').write_text(f'#define VER_BUILD_COMMIT "{revision[:12]}"\n')

entries = []
for element in xml.findall('v:ItemGroup/v:ClCompile', ns):
    options = {}
    for child in element:
        condition = child.attrib.get('Condition', '')
        if not condition or "=='Release|x64'" in condition:
            options[child.tag.split('}')[-1]] = child.text
    for name in pieces(element.attrib['Include']):
        path = Path(name)
        if not path.is_absolute():
            path = PROJECT / path
        path = Path(os.path.abspath(path))
        relative = str(path.relative_to(REPO))
        if path.name == 'pch.cpp':
            continue
        entries.append((path, relative, options))
missing = [str(path) for path, _, _ in entries if not path.is_file()]
if missing:
    print('MISSING SOURCES', json.dumps(missing, indent=2)); sys.exit(1)

pch = OBJ / 'OptiScaler.pch'
if not args.no_pch:
    if run(common + ['/c', '/Ycpch.h', '/Fp' + str(pch), '/Fo' + str(OBJ / 'pch.obj'),
                     '--', str(PROJECT / 'pch.cpp')], 'pch'):
        sys.exit(1)

# Header timestamps are included in every cache signature. --clean forces a
# completely fresh build when restored files have preserved timestamps.
header_state = []
for tree in [PROJECT, REPO / 'external', OBJ]:
    for path in tree.rglob('*'):
        if path.suffix.lower() in {'.h', '.hpp', '.inl', '.inc', '.hlsli'} and path.is_file():
            if path.name.startswith('resource_build_') or path.name == 'amd_graphics_source_id.h':
                continue
            stat = path.stat()
            header_state.append((str(path), stat.st_size, stat.st_mtime_ns))
header_fingerprint = hashlib.sha256(json.dumps(sorted(header_state)).encode()).hexdigest()

def compile_one(entry):
    path, relative, options = entry
    name = relative.replace('/', '_').replace('.', '_')
    obj = OBJ / (name + '.obj')
    if args.reuse_objects_except and not re.search(args.reuse_objects_except, relative):
        if not obj.is_file():
            raise RuntimeError('Cannot reuse missing object: ' + relative)
        return 0, obj
    command = common.copy()
    floating_point = options.get('FloatingPointModel')
    if floating_point in {'Precise', 'Strict', 'Fast'}:
        command += ['/fp:' + floating_point.lower()]
    command += ['/D' + value for value in pieces(options.get('PreprocessorDefinitions'))]
    command += ['/I' + value for value in pieces(options.get('AdditionalIncludeDirectories'))]
    command += ['/FI' + value for value in pieces(options.get('ForcedIncludeFiles'))]
    if not args.no_pch and options.get('PrecompiledHeader') != 'NotUsing':
        command += ['/Yupch.h', '/Fp' + str(pch)]
    command += ['/c', '/Fo' + str(obj), '--', str(path)]
    # The response hash invalidates flags changes and source changes. Header
    # changes should be rebuilt with --clean after a first successful build.
    material = json.dumps(command).encode() + path.read_bytes() + header_fingerprint.encode()
    for forced in pieces(options.get('ForcedIncludeFiles')):
        material += Path(forced).read_bytes()
    fingerprint = hashlib.sha256(material).hexdigest()
    signature = obj.with_suffix('.fingerprint')
    if obj.exists() and signature.exists() and signature.read_text() == fingerprint:
        print('CACHED', relative, flush=True)
        return 0, obj
    code = run(command, name)
    if not code:
        signature.write_text(fingerprint)
        print('COMPILED', relative, flush=True)
    return code, obj

selected = [entry for entry in entries if not args.only or re.search(args.only, entry[1])]
with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
    results = list(pool.map(compile_one, selected))
(OUT / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
if any(code for code, _ in results):
    print('COMPILE FAILED', sum(bool(code) for code, _ in results), 'of', len(results)); sys.exit(1)
if args.only:
    print('SELECTED COMPILE OK', len(results)); sys.exit(0)

# LLVM's RC accepts UTF-8 input. Convert the tracked UTF-16 resource only in OBJ.
rc = OBJ / 'OptiScaler.rc'
rc.write_text((PROJECT / 'OptiScaler.rc').read_text(encoding='utf-16'), encoding='utf-8')
res = OBJ / 'OptiScaler.res'
rc_command = [str(LLVM / 'llvm-rc'), '/DOPTISCALER_BUILD_METADATA', '/DUNICODE', '/D_UNICODE',
              '/I' + str(PROJECT), '/I' + str(OBJ)]
rc_command += ['/I' + str(path) for path in system_includes]
# End RC options before a POSIX input path (e.g. /dev/shm starts with /D).
rc_command += ['/FO' + str(res), '--', str(rc)]
if run(rc_command, 'resource'):
    sys.exit(1)

dll = OUT / 'OptiScaler.dll'
link_command = [str(LLVM / 'lld-link'), '/DLL', '/MACHINE:X64', '/SUBSYSTEM:WINDOWS',
                '/OPT:REF', '/OPT:ICF' if link.findtext('v:EnableCOMDATFolding', default='false', namespaces=ns).lower() == 'true' else '/OPT:NOICF', '/INCREMENTAL:NO', '/DEBUG:FULL',
                '/PDB:' + str(OUT / 'OptiScaler.pdb'), '/PDBALTPATH:OptiScaler.pdb', '/MAP:' + str(OUT / 'OptiScaler.map'),
                '/OUT:' + str(dll), '/IMPLIB:' + str(OUT / 'OptiScaler.lib'),
                '/DEF:' + str(PROJECT / 'Source.def')]
# lld on Linux also needs Windows-style case lookup for pragma/default libraries.
# Keep SDK bytes immutable; these build-local aliases mirror Windows lookup.
case_libs = OUT / 'lib-case'
case_libs.mkdir(exist_ok=True)
for requested in ['Dbghelp.lib', 'Version.lib']:
    candidates = [MSVC / 'sdk/lib/um/x86_64' / requested.lower()]
    actual = next((p for p in candidates if p.is_file()), None)
    if actual is None:
        raise RuntimeError('Missing SDK library: ' + requested)
    alias = case_libs / requested
    if not alias.exists():
        alias.symlink_to(actual)
link_command += ['/LIBPATH:' + str(case_libs)]
link_command += ['/LIBPATH:' + value for value in libpaths]
link_command += ['/LIBPATH:' + str(MSVC / 'crt/lib/x86_64'),
                 '/LIBPATH:' + str(MSVC / 'sdk/lib/um/x86_64'),
                 '/LIBPATH:' + str(MSVC / 'sdk/lib/ucrt/x86_64')]
link_command += pieces(link.find('v:AdditionalDependencies', ns).text)
link_command += ['kernel32.lib', 'user32.lib', 'gdi32.lib', 'winspool.lib', 'comdlg32.lib',
                 'advapi32.lib', 'shell32.lib', 'ole32.lib', 'oleaut32.lib', 'uuid.lib',
                 'odbc32.lib', 'odbccp32.lib', 'delayimp.lib']
link_command += ['/DELAYLOAD:' + value for value in pieces(link.find('v:DelayLoadDLLs', ns).text)]
link_command += [str(obj) for _, obj in results]
if not args.no_pch:
    link_command.append(str(OBJ / 'pch.obj'))
link_command.append(str(res))
rsp = OUT / 'link.rsp'
rsp.write_text('\n'.join('"' + item.replace('"', '\\"') + '"' for item in link_command[1:]) + '\n')
code = run([link_command[0], '@' + str(rsp)], 'link')
(OUT / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
if code:
    sys.exit(code)
try:
    version_record = pe_version.verify_pe(dll, version_expected)
except Exception:
    dll.unlink(missing_ok=True)
    raise
data = dll.read_bytes()
def checked_f5_bytecode(entry):
    import importlib.util
    spec = importlib.util.spec_from_file_location('f5_smooth_shader_tool', REPO / 'tools/build-f5-smooth-shader.py')
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool.read_checked(REPO, entry)[1]
shader_compiled_required = not args.shader_verify_only
smooth_bytecode = (checked_f5_bytecode('Smooth') if args.shader_verify_only
                   else (OBJ / 'f5-smooth/Smooth.cso').read_bytes())
if (not f5_smooth_report.get('passed') or (shader_compiled_required and not f5_smooth_report.get('shader_compiled'))
        or smooth_bytecode not in data):
    dll.unlink()
    raise RuntimeError('Verified Smooth shader is absent from the linked runtime DLL')
match_bytecode = (checked_f5_bytecode('Match') if args.shader_verify_only
                  else (OBJ / 'f5-match/Match.cso').read_bytes())
if (not f5_match_report.get('passed') or (shader_compiled_required and not f5_match_report.get('shader_compiled'))
        or match_bytecode not in data):
    dll.unlink()
    raise RuntimeError('Verified Match shader is absent from the linked runtime DLL')
for entrypoint, bytecode in daniel_fast_bytecode.items():
    if bytecode not in data:
        dll.unlink()
        raise RuntimeError('Verified Daniel Fast shader is absent from the linked runtime DLL: ' + entrypoint)
source_after = source_snapshot(REPO)
if source_after != source_before:
    dll.unlink()
    raise RuntimeError('Source changed during build; DLL cannot be released')
(OUT / 'source-manifest.json').write_text(json.dumps(source_before, ensure_ascii=False, indent=2) + '\n')
result = {'file': str(dll), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
          'compiler': subprocess.check_output([str(LLVM / 'clang'), '--version'], env=env, text=True),
          'compiled_translation_units': len(results), 'source_revision': revision,
          'runtime_tested': False, 'controlled_incremental_rebuild': args.reuse_objects_except,
          'pe_version': version_record, 'version_source_sha256': version_inputs,
          'version_resource_sha256': pe_version.sha(res),
          'version_resource_tool_sha256': pe_version.sha(LLVM / 'llvm-rc'),
          'source_manifest_sha256': snapshot_digest(source_before),
          'source_manifest_sha256_after': snapshot_digest(source_after),
          'source_file_count': len(source_before['files']),
          'source_matches_revision': True, 'source_unchanged': True,
          'full_clean_build': bool(args.clean and not args.only and not args.reuse_objects_except),
          'shader_mode': SHADER_MODE,
          'build_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'f5_smooth_shader': {key: f5_smooth_report[key] for key in
              ('passed', 'shader_compiled', 'source_unchanged', 'profile', 'entrypoint',
               'bytecode_sha256', 'bytes', 'compiler')},
          'f5_match_shader': {key: f5_match_report[key] for key in
              ('passed', 'shader_compiled', 'source_unchanged', 'profile', 'entrypoint',
               'bytecode_sha256', 'bytes', 'compiler')},
          'daniel_fast_shaders': {
              'passed': True, 'profile': 'cs_5_0', 'embedded_in_dll': True,
              'verified_by': 'pins' if args.shader_verify_only else 'pinned-d3dcompile-check',
              'source_sha256': source_before['files']['OptiScaler/dlssnr/backend/DanielFast.hlsl'],
              'embedded_header_sha256': hashlib.sha256(daniel_fast_header).hexdigest(),
              'entrypoints': {name: {'bytes': len(code), 'sha256': hashlib.sha256(code).hexdigest()}
                              for name, code in daniel_fast_bytecode.items()}},
          'passed': True}
(OUT / 'build-result.json').write_text(json.dumps(result, indent=2) + '\n')
print('BUILD OK', json.dumps(result, indent=2), flush=True)
