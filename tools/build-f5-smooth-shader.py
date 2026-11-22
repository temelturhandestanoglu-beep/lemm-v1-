#!/usr/bin/env python3
"""Generate or verify the exact SM5 Smooth or Match bytecode used by F5's runtime PSO.

Generation writes a candidate header and identity JSON only under --out. Copy
reviewed outputs explicitly. --check recompiles with Microsoft D3DCompile and rejects
stale embedded bytes. --verify-source verifies the committed source closure and
bytecode without invoking a shader compiler. No shader-model upgrade is used.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

SOURCE = 'OptiScaler/legacy_motion/motion/OpticalFlow_Hlsl.h'
HEADER = 'OptiScaler/legacy_motion/native/F5LowShaderBytecode.h'
MANIFEST = 'OptiScaler/legacy_motion/native/F5SmoothShader.json'
DRIVER_SOURCE = 'tools/f5-sm5-compile.c'
FLAGS = 0x8000  # D3DCOMPILE_OPTIMIZATION_LEVEL3; secondary flags are zero.


def array_pattern(entry):
    return rf'inline constexpr unsigned char OpticalFlow_{entry}\[\] = \{{(.*?)\}};'


def manifest_path(entry):
    return Path(MANIFEST).with_name(f'F5{entry}Shader.json')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source_manifest(root):
    root = Path(root).resolve()
    base = root / 'OptiScaler/legacy_motion/motion'
    pending, files = [root / SOURCE], {}
    while pending:
        path = pending.pop()
        require(path.is_file() and not path.is_symlink(), 'missing or linked F5 shader source: ' + str(path))
        path = path.resolve()
        require(base in path.parents, 'F5 shader source include escapes its directory')
        relative = path.relative_to(root).as_posix()
        if relative in files:
            continue
        data = path.read_bytes()
        files[relative] = dict(path=relative, bytes=len(data), sha256=digest(data))
        for include in re.findall(r'^\s*#\s*include\s+"([^"\r\n]+)"', data.decode('utf-8-sig'), re.M):
            pending.append(path.parent / include)
    return [files[name] for name in sorted(files)]


def embedded_bytecode(text, entry='Smooth'):
    arrays = list(re.finditer(array_pattern(entry), text, re.S))
    require(len(arrays) == 1, 'F5 shader bytecode array missing or ambiguous')
    body = arrays[0].group(1)
    require(not re.sub(r'0x[0-9a-f]{2}|[\s,]', '', body), 'F5 shader bytecode array malformed')
    return bytes(int(value, 16) for value in re.findall(r'0x([0-9a-f]{2})', body))


def dxbc_profile(data):
    require(len(data) >= 36 and data[:4] == b'DXBC', 'invalid DXBC container')
    version, size, count = struct.unpack_from('<III', data, 20)
    require(version == 1 and size == len(data) and 0 < count <= 64 and 32 + count * 4 <= size,
            'invalid DXBC header/size')
    chunks, profiles = [], []
    for index in range(count):
        offset = struct.unpack_from('<I', data, 32 + index * 4)[0]
        require(offset >= 32 + count * 4 and offset + 8 <= size, 'invalid DXBC chunk offset')
        length = struct.unpack_from('<I', data, offset + 4)[0]
        require(offset + 8 + length <= size, 'invalid DXBC chunk size')
        chunks.append((offset, offset + 8 + length))
        if data[offset:offset + 4] in (b'SHEX', b'SHDR'):
            require(length >= 8 and length % 4 == 0, 'invalid DXBC instruction chunk')
            profile, words = struct.unpack_from('<II', data, offset + 8)
            require(words * 4 == length, 'invalid DXBC instruction length')
            profiles.append(profile)
    ordered = sorted(chunks)
    require(all(a[1] <= b[0] for a, b in zip(ordered, ordered[1:])), 'overlapping DXBC chunks')
    require(profiles == [0x50050], 'F5 shader must remain compute SM5.0')
    return profiles[0]


def read_checked(root, entry='Smooth'):
    root = Path(root)
    path = root / manifest_path(entry)
    require(path.is_file() and not path.is_symlink(), 'F5 shader source/bytecode manifest missing; regenerate')
    metadata = json.loads(path.read_text())
    require(metadata.get('schema') == 1 and metadata.get('entrypoint') == entry
            and metadata.get('profile') == 'cs_5_0' and metadata.get('flags') == FLAGS,
            'F5 shader entry/profile/flags mismatch')
    require(metadata.get('sources') == source_manifest(root), 'F5 shader source closure is stale')
    compiler = metadata.get('compiler', {})
    require(compiler.get('api') == 'D3DCompile' and
            all(re.fullmatch('[0-9a-f]{64}', compiler.get(key, '')) for key in
                ('driver_sha256', 'driver_source_sha256', 'd3dcompiler_47_sha256')), 'F5 shader compiler identity missing')
    driver_source = root / DRIVER_SOURCE
    require(driver_source.is_file() and not driver_source.is_symlink() and
            digest(driver_source.read_bytes()) == compiler['driver_source_sha256'], 'F5 shader compiler source differs')
    require(re.fullmatch('[0-9a-f]{64}', metadata.get('expanded_source_sha256', '')),
            'F5 shader expanded source identity missing')
    header = root / HEADER
    require(header.is_file() and not header.is_symlink(), 'F5 shader bytecode header missing or linked')
    bytecode = embedded_bytecode(header.read_text(), entry)
    require(digest(bytecode) == metadata.get('bytecode_sha256') and len(bytecode) == metadata.get('bytes'),
            'F5 shader embedded bytecode identity differs')
    dxbc_profile(bytecode)
    return metadata, bytecode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entry', choices=['Smooth', 'Match'], default='Smooth')
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--shader-compiler', type=Path, help='No-CRT host built from tools/f5-sm5-compile.c')
    parser.add_argument('--windows-runner', type=Path, help='Windows PE CPU runner; tested with pinned Wibo')
    parser.add_argument('--cxx', default='c++')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--verify-source', action='store_true')
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    entry = args.entry
    source_directories = [(root / SOURCE).parent, (root / HEADER).parent]
    if any(out == directory or directory in out.parents for directory in source_directories):
        parser.error('--out must be outside the shader source/header directories')
    if not args.verify_source and (not args.shader_compiler or (os.name != 'nt' and not args.windows_runner)):
        parser.error('compilation requires --shader-compiler; Linux additionally requires --windows-runner')
    out.mkdir(parents=True, exist_ok=True)
    before = source_manifest(root)
    original_header = (root / HEADER).read_text()
    report = dict(passed=False, shader_compiled=False, physical_gpu=False, profile='cs_5_0', entrypoint=entry,
                  sources=before, checked_header=HEADER, steps=[])
    env = os.environ.copy()

    def run(name, command):
        result = subprocess.run(list(map(str, command)), cwd=out, capture_output=True, env=env, timeout=120)
        output = result.stdout + result.stderr
        (out / (name + '.log')).write_bytes(output)
        report['steps'].append(dict(name=name, command=list(map(str, command)), exit_code=result.returncode,
                                   log=name + '.log', log_sha256=digest(output)))
        require(result.returncode == 0, name + ' failed: ' + output.decode(errors='replace')[-6000:])

    try:
        if args.verify_source:
            metadata, bytecode = read_checked(root, entry)
        else:
            driver = args.shader_compiler.resolve()
            compiler_dll = driver.parent / 'd3dcompiler_47.dll'
            require(driver.is_file() and compiler_dll.is_file(), 'D3DCompile host/Microsoft compiler DLL pair missing')
            driver_build = json.loads((driver.parent / 'build.json').read_text())
            require(driver_build.get('passed') is True and driver_build.get('source_unchanged') is True
                    and driver_build.get('source_sha256') == digest((root / DRIVER_SOURCE).read_bytes())
                    and driver_build.get('sha256') == digest(driver.read_bytes())
                    and driver_build.get('d3dcompiler_47_sha256') == digest(compiler_dll.read_bytes()),
                    'D3DCompile host build/source identity differs')
            extractor = out / 'extract.cpp'
            extractor.write_text('#include <cstdio>\n#include <cstring>\n'
                                 '#ifdef _WIN32\n#include <io.h>\n#include <fcntl.h>\n#endif\n'
                                 '#include "legacy_motion/motion/OpticalFlow_Hlsl.h"\n'
                                 'int main(){\n#ifdef _WIN32\n_setmode(_fileno(stdout),_O_BINARY);\n#endif\n'
                                 'const char* s=OpticalFlowHlsl::kSource;return std::fwrite(s,1,std::strlen(s),stdout)==std::strlen(s)?0:1;}\n')
            executable = out / ('extract.exe' if os.name == 'nt' else 'extract')
            run('extract-build', [args.cxx, '-std=c++20', '-I' + str(root / 'OptiScaler'), extractor, '-o', executable])
            expanded = subprocess.run([str(executable)], capture_output=True, check=True).stdout
            hlsl = out / (entry + '.hlsl'); hlsl.write_bytes(expanded)
            blob = out / (entry + '.cso')
            require(not blob.is_symlink(), 'linked compiler output is not supported')
            blob.unlink(missing_ok=True)
            command = ([str(args.windows_runner.resolve())] if args.windows_runner else []) + [str(driver),
                       hlsl.name, blob.name, entry, hlsl.name]
            run('d3dcompile-' + entry.lower(), command)
            bytecode = blob.read_bytes(); dxbc_profile(bytecode)
            metadata = dict(schema=1, profile='cs_5_0', entrypoint=entry, flags=FLAGS, sources=before,
                            expanded_source_sha256=digest(expanded), bytecode_sha256=digest(bytecode), bytes=len(bytecode),
                            compiler=dict(api='D3DCompile', driver_sha256=digest(driver.read_bytes()),
                                          driver_source_sha256=digest((root / DRIVER_SOURCE).read_bytes()),
                                          d3dcompiler_47_sha256=digest(compiler_dll.read_bytes())))
            if args.windows_runner:
                report['windows_runner_sha256'] = digest(args.windows_runner.read_bytes())
            report['shader_compiled'] = True
            if args.check:
                checked, embedded = read_checked(root, entry)
                require(checked == metadata and embedded == bytecode,
                        'F5 shader embedded bytecode is stale or compiler differs; regenerate explicitly')
            else:
                # Replace only this array; every unrelated embedded shader remains byte-identical.
                body = '\n'.join('    ' + ', '.join('0x%02x' % value for value in bytecode[i:i+20]) + ','
                                 for i in range(0, len(bytecode), 20))
                replacement = f'inline constexpr unsigned char OpticalFlow_{entry}[] = {{\n' + body + '\n};'
                candidate, count = re.subn(array_pattern(entry), lambda _: replacement, original_header, flags=re.S)
                require(count == 1, 'F5 shader bytecode replacement is ambiguous')
                (out / Path(HEADER).name).write_text(candidate)
            (out / manifest_path(entry).name).write_text(json.dumps(metadata, indent=2) + '\n')
        report.update(bytecode_sha256=digest(bytecode), bytes=len(bytecode), compiler=metadata['compiler'],
                      expanded_source_sha256=metadata['expanded_source_sha256'])
        require(source_manifest(root) == before and (root / HEADER).read_text() == original_header,
                'F5 shader source or embedded header changed during verification')
        report.update(source_unchanged=True, passed=True)
    except Exception as error:
        report['error'] = str(error)
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('passed', 'shader_compiled', 'profile')}, sort_keys=True))
    if not report['passed']:
        print(report['error'], file=sys.stderr)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
