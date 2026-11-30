#!/usr/bin/env python3
"""Build and verify an x86 graphics proxy with pinned clang-cl/lld on Linux.

Prepare the toolchain with packaging/toolchain/bootstrap-pinned.py and xwin's
--arch x86 (or x86,x86_64) option. No downloads or source edits occur here.
The result is a cross-compiled DLL, not a Windows, GPU, or game runtime test.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pe_version


UNITS = [
    'tools/dx9-x86/proxy_dxgi.cpp',
    'third_party/minhook/src/buffer.c',
    'third_party/minhook/src/hook.c',
    'third_party/minhook/src/trampoline.c',
    'third_party/minhook/src/hde/hde32.c',
]
DEFS = ['tools/dx9-x86/exports_dxgi.def', 'tools/dx9-x86/exports_dxgi_mingw.def']
EXTRA = ['third_party/minhook/COMMIT', 'third_party/minhook/LICENSE.txt', 'tools/build-dxgi-proxy-cross.py']
TARGETS = {
    'dxgi': dict(units=UNITS, defs=DEFS, count=21,
                 symbols=['__CreateDXGIFactory@8', '__CreateDXGIFactory1@8', '__CreateDXGIFactory2@12', '__OptiScalerX86Status@4'],
                 libraries=[], link_options=[]),
    'd3d9': dict(units=['tools/dx9-x86/proxy.cpp'],
                 defs=['tools/dx9-x86/exports.def', 'tools/dx9-x86/exports_d3d9_mingw.def'], count=12,
                 symbols=['__Direct3DCreate9@4', '__Direct3DCreate9Ex@8', '__OptiScalerX86Status@4'],
                 libraries=['dxgi.lib'], link_options=[]),
    'opengl32': dict(units=['tools/dx9-x86/proxy_gl.cpp'], defs=['tools/dx9-x86/exports_opengl32.def'], count=369,
                 symbols=['__OptiScalerX86Status@4'],
                 libraries=['gdi32.lib', 'd3d11.lib', 'dxgi.lib', 'delayimp.lib'],
                 link_options=['/DELAYLOAD:d3d11.dll', '/DELAYLOAD:dxgi.dll']),
}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_hashes(repo, kind='dxgi'):
    target = TARGETS[kind]
    extra = EXTRA if kind == 'dxgi' else ['tools/build-dxgi-proxy-cross.py']
    pending = [repo / name for name in target['units'] + target['defs'] + extra]
    found = {}
    while pending:
        path = pending.pop()
        require(path.is_file() and not path.is_symlink(), 'Missing or symlinked source: ' + str(path))
        path = path.resolve()
        require(repo in path.parents, 'Local include escapes source tree: ' + str(path))
        relative = path.relative_to(repo).as_posix()
        if relative in found:
            continue
        require(len(found) < 128 and path.stat().st_size <= 16 * 1024 * 1024, 'Source input limit exceeded')
        data = path.read_bytes()
        found[relative] = hashlib.sha256(data).hexdigest()
        for name in re.findall(rb'^\s*#\s*include\s*"([^"\r\n]+)"', data, re.M):
            pending.append(path.parent / name.decode('utf-8'))
    found.update(pe_version.source_hashes(repo, pe_version.TEMPLATE))
    return dict(sorted(found.items()))


def source_identity(repo, revision, allow_working_tree, kind='dxgi'):
    hashes = source_hashes(repo, kind)
    differences = []
    if (repo / '.git').exists():
        actual = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
        require(revision is None or revision == actual, '--revision must match the current HEAD')
        revision = actual
        for name, digest in hashes.items():
            result = subprocess.run(['git', '-C', str(repo), 'show', revision + ':' + name], capture_output=True)
            if result.returncode or hashlib.sha256(result.stdout).hexdigest() != digest:
                differences.append(name)
        require(allow_working_tree or not differences,
                'Inputs differ from HEAD; commit them or explicitly use --allow-working-tree: ' + ', '.join(differences))
    else:
        marker, manifest = repo / 'SOURCE_REVISION.txt', repo / 'SOURCE-SHA256.json'
        require(marker.is_file() and manifest.is_file(), 'Source archive requires revision and SHA-256 manifest')
        actual = marker.read_text(encoding='ascii').strip()
        require(revision is None or revision == actual, 'Source archive revision mismatch')
        revision = actual
        identity = json.loads(manifest.read_text(encoding='utf-8'))
        require(identity.get('schema') == 1 and identity.get('revision') == revision, 'Invalid source manifest')
        for name, digest in hashes.items():
            rows = [row for row in identity.get('files', []) if row.get('path') == name]
            require(len(rows) == 1 and rows[0].get('sha256') == digest and
                    rows[0].get('bytes') == (repo / name).stat().st_size, 'Source manifest mismatch: ' + name)
    require(re.fullmatch('[0-9a-f]{40}', revision or ''), 'Full 40-character source revision required')
    return revision, hashes, differences


def overlay(roots, output):
    def node(path):
        children = []
        for child in sorted(path.iterdir()):
            if child.is_symlink():
                continue  # The underlying file is represented once, case insensitively.
            if child.is_dir():
                children.append(node(child))
            elif child.is_file():
                children.append({'type': 'file', 'name': child.name, 'external-contents': str(child)})
        return {'type': 'directory', 'name': path.name, 'contents': children}
    nodes = []
    for root in roots:
        item = node(root)
        item['name'] = str(root)
        nodes.append(item)
    output.write_text(json.dumps({'version': 0, 'case-sensitive': False,
                                 'use-external-names': False, 'roots': nodes}))


def definition_exports(path):
    entries = {}
    for line in path.read_text().splitlines():
        line = line.split(';', 1)[0].strip()
        if not line or line == 'EXPORTS' or line.startswith('LIBRARY '):
            continue
        match = re.fullmatch(r'(\w+)=(\S+)(?:\s+@(\d+))?', line)
        require(match is not None, 'Unsupported export definition: ' + line)
        name, target, ordinal = match.groups()
        require(name not in entries, 'Duplicate export: ' + name)
        entries[name] = {'target': target, 'ordinal': int(ordinal) if ordinal else None}
    return entries


def verify_pe(path, expected, dll_name='dxgi.dll'):
    data = path.read_bytes()
    require(len(data) >= 64 and data[:2] == b'MZ', 'Missing DOS header')
    pe = struct.unpack_from('<I', data, 60)[0]
    require(pe >= 64 and data[pe:pe + 4] == b'PE\0\0', 'Missing PE header')
    machine, sections, _, _, _, opt_size, characteristics = struct.unpack_from('<HHIIIHH', data, pe + 4)
    opt = pe + 24
    require(machine == 0x14c and struct.unpack_from('<H', data, opt)[0] == 0x10b and
            characteristics & 0x2000, 'Output is not an x86 PE32 DLL')
    table = opt + opt_size
    ranges = [struct.unpack_from('<IIII', data, table + n * 40 + 8) for n in range(sections)]

    def offset(rva):
        for virtual_size, start, raw_size, raw in ranges:
            if start <= rva < start + max(virtual_size, raw_size):
                position = raw + rva - start
                require(position < len(data), 'Invalid PE RVA')
                return position
        raise RuntimeError('Unmapped PE RVA')

    def string(rva):
        start = offset(rva)
        end = data.index(b'\0', start)
        return data[start:end].decode('ascii')

    export_rva, export_size = struct.unpack_from('<II', data, opt + 96)
    require(export_rva and export_size, 'Missing export directory')
    values = struct.unpack_from('<IIHHIIIIIII', data, offset(export_rva))
    _, _, _, _, name_rva, base, function_count, name_count, addresses, names, ordinals = values
    require(string(name_rva).lower() == dll_name, 'Unexpected DLL export name')
    exports = {}
    for index in range(name_count):
        name = string(struct.unpack_from('<I', data, offset(names) + index * 4)[0])
        ordinal_index = struct.unpack_from('<H', data, offset(ordinals) + index * 2)[0]
        address = struct.unpack_from('<I', data, offset(addresses) + ordinal_index * 4)[0]
        require(address and not export_rva <= address < export_rva + export_size, 'Unexpected PE forwarder')
        require(name not in exports, 'Duplicate PE export')
        exports[name] = base + ordinal_index
    require(exports == expected and function_count == len(expected), 'Export names or ordinals differ from contract')
    imports = []
    import_rva, _ = struct.unpack_from('<II', data, opt + 104)
    if import_rva:
        position = offset(import_rva)
        while any(data[position:position + 20]):
            imports.append(string(struct.unpack_from('<I', data, position + 12)[0]))
            position += 20
    require(dll_name not in [name.lower() for name in imports], 'Proxy imports itself')
    return {'architecture': 'x86', 'machine': '0x014c', 'pe_kind': 'PE32 DLL',
            'exports': exports, 'imports': sorted(imports)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--toolchain', type=Path, required=True)
    parser.add_argument('--sdk', type=Path, help='xwin output; defaults to toolchain/msvc')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--revision')
    parser.add_argument('--kind', choices=tuple(TARGETS), default='dxgi')
    parser.add_argument('--allow-working-tree', action='store_true',
                        help='Explicitly record source differences from HEAD; never label them as a clean commit build')
    args = parser.parse_args()
    repo, out, cross = args.repo.resolve(), args.out.resolve(), args.toolchain.resolve()
    if (cross / 'windows-cross').is_dir():
        cross /= 'windows-cross'
    sdk = args.sdk.resolve() if args.sdk else cross / 'msvc'
    require(not out.exists() and repo not in out.parents and out != repo, 'Output must be a new directory outside the repo')
    target = TARGETS[args.kind]
    revision, before, differences = source_identity(repo, args.revision, args.allow_working_tree, args.kind)
    compiler = cross / 'usr/lib/llvm-20/bin/clang'
    linker, readobj = compiler.with_name('lld-link'), compiler.with_name('llvm-readobj')
    resource = compiler.with_name('llvm-rc')
    for tool in (compiler, linker, readobj, resource):
        require(tool.is_file(), 'Missing pinned tool: ' + str(tool))
    includes = [sdk / name for name in ['crt/include', 'sdk/include/ucrt', 'sdk/include/um',
                                       'sdk/include/shared', 'sdk/include/winrt']]
    libraries = [sdk / name / 'x86' for name in ['crt/lib', 'sdk/lib/ucrt', 'sdk/lib/um']]
    require(all(path.is_dir() for path in includes + libraries), 'x86 CRT/SDK missing; prepare xwin with --arch x86')
    out.mkdir(parents=True)
    copied, objects = out / 'source', out / 'obj'
    objects.mkdir()
    for name, digest in before.items():
        dest = copied / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((repo / name).read_bytes())
        require(sha(dest) == digest, 'Source changed while copying')
    msvc_def = definition_exports(copied / target['defs'][0])
    mingw_def = definition_exports(copied / target['defs'][-1])
    # MSVC assigns unspecified ordinals in lexicographic export-name order.
    expected = {name: row['ordinal'] if row['ordinal'] is not None else n+1
                for n, (name, row) in enumerate(sorted(mingw_def.items()))}
    require(set(msvc_def) == set(mingw_def) and len(expected) == target['count'] and
            sorted(expected.values()) == list(range(1, target['count']+1)), 'Proxy export contract is incomplete')
    for name, row in msvc_def.items():
        require(row['ordinal'] in (None, expected[name]), 'Export definitions disagree: ' + name)
        symbol = row['target']
        require(symbol == mingw_def[name]['target'] or symbol == '_' + mingw_def[name]['target'],
                'Export definitions use different implementation symbols: ' + name)
    case_overlay = out / 'windows-header-case.json'
    overlay(includes, case_overlay)
    env = os.environ.copy()
    env['LD_LIBRARY_PATH'] = str(cross / 'usr/lib/x86_64-linux-gnu') + os.pathsep + env.get('LD_LIBRARY_PATH', '')
    binary = out / (args.kind + '.dll')
    report = {'source_revision': revision, 'source_sha256': before, 'source_differences_from_revision': differences,
              'source_identity_mode': 'git-head' if (repo / '.git').exists() else 'archive-manifest',
              'source_matches_revision': not differences, 'working_tree_explicitly_allowed': args.allow_working_tree,
              'build_script_sha256': sha(Path(__file__)),
              'tool_sha256': {str(tool): sha(tool) for tool in (compiler, linker, readobj, resource)},
              'full_clean_build': True,
              'commands': [], 'windows_executed': False, 'gpu_executed': False, 'game_executed': False,
              'cross_compiled': True, 'production_files_modified': False, 'proxy_kind': args.kind}

    def run(label, command):
        result = subprocess.run(command, cwd=copied, env=env, capture_output=True, text=True, errors='replace')
        (out / (label + '.log')).write_text(result.stdout + result.stderr)
        report['commands'].append({'kind': label, 'cwd': str(copied), 'command': command, 'exit_code': result.returncode})
        require(result.returncode == 0, label + ' failed; see ' + str(out / (label + '.log')))
        return result.stdout

    try:
        report['compiler_version'] = run('compiler-version', [str(compiler), '--version']).strip()
        toolchain_inputs = {str(path.relative_to(sdk)): sha(path) for root in includes + libraries
                            for path in sorted(root.rglob('*')) if path.is_file() and not path.is_symlink()}
        (out / 'toolchain-inputs.json').write_text(json.dumps(toolchain_inputs, indent=2) + '\n')
        report['toolchain_inputs_sha256'] = sha(out / 'toolchain-inputs.json')
        common = [str(compiler), '--driver-mode=cl', '--target=i686-pc-windows-msvc', '/nologo', '/MT',
                  '/O2', '/Gy', '/Gw', '/W4', '/utf-8', '/DNDEBUG', '/DWIN32_LEAN_AND_MEAN', '/DNOMINMAX',
                  '/DUNICODE', '/D_UNICODE', '/D_WIN32_WINNT=0x0A00', '/DWINVER=0x0A00',
                  '/clang:-fms-compatibility-version=19.44', '/clang:-ivfsoverlay', '/clang:' + str(case_overlay),
                  '/clang:-ffile-prefix-map=' + str(copied) + '=SOURCE']
        common += ['/imsvc' + str(path) for path in includes]
        object_paths = []
        for index, name in enumerate(target['units']):
            obj = objects / (str(index) + '-' + Path(name).stem + '.obj')
            command = common + (['/std:c++20', '/EHsc'] if name.endswith('.cpp') else ['/TC'])
            run('compile-' + Path(name).stem, command + ['/c', '/Fo' + str(obj), '--', name])
            object_paths.append(obj)
        symbols = run('proxy-symbols', [str(readobj), '--symbols', str(object_paths[0])])
        stdcall = target['symbols']
        require(all('Name: ' + name + '\n' in symbols for name in stdcall),
                'Expected x86 stdcall implementation symbols are missing')
        report['stdcall_symbols_verified'] = stdcall
        command = [str(linker), '/DLL', '/MACHINE:X86', '/SUBSYSTEM:WINDOWS', '/Brepro', '/INCREMENTAL:NO',
                   '/OPT:REF', '/OPT:ICF', '/DYNAMICBASE', '/NXCOMPAT', '/SAFESEH', '/BASE:0x10000000',
                   '/OUT:' + str(binary), '/IMPLIB:' + str(out / (args.kind + '.lib')),
                   '/DEF:' + str(copied / target['defs'][0])] + target['link_options']
        command += ['/LIBPATH:' + str(path) for path in libraries]
        version_plan = pe_version.prepare_resource(copied, objects, binary.name,
                                                   'Lemmylevni x86 ' + args.kind + ' proxy', 'dll', resource, includes)
        run('version-resource', version_plan['command'])
        command += [str(path) for path in object_paths] + [str(version_plan['resource'])]
        command += ['user32.lib', 'kernel32.lib', 'dxguid.lib', 'psapi.lib'] + target['libraries']
        run('link', command)
        run('pe-inspection', [str(readobj), '--file-headers', '--coff-exports', '--coff-imports', str(binary)])
        report.update(verify_pe(binary, expected, binary.name))
        report['pe_version'] = pe_version.verify_pe(binary, version_plan['expected'])
        report['version_source_sha256'] = version_plan['source_sha256']
        report['version_resource_sha256'] = sha(version_plan['resource'])
        after_revision, after, after_differences = source_identity(repo, revision, args.allow_working_tree, args.kind)
        require(after_revision == revision and before == after and differences == after_differences,
                'Source changed during build; output rejected')
        require(sha(Path(__file__)) == report['build_script_sha256'], 'Build recipe changed during build')
        require(all(sha(Path(path)) == digest for path, digest in report['tool_sha256'].items()),
                'Build tool changed during build')
        report.update(source_sha256_after=after, source_unchanged=True, sha256=sha(binary),
                      bytes=binary.stat().st_size, path=binary.name, passed=True)
    except Exception as error:
        binary.unlink(missing_ok=True)
        report.update(passed=False, error=str(error))
    (out / 'build-result.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['source_revision', 'source_matches_revision', 'passed']}, indent=2))
    if report.get('error'):
        print(report['error'])
    elif report.get('sha256'):
        print(binary.name + ' SHA-256: ' + report['sha256'])
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
