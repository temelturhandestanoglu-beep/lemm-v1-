#!/usr/bin/env python3
"""Build the minimal x86 host for the unchanged Microsoft SM5 compiler DLL."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--toolchain', type=Path, required=True)
    parser.add_argument('--d3dcompiler', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    source = args.repo.resolve() / 'tools/f5-sm5-compile.c'
    tools, out = args.toolchain.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    llvm, sdk = tools / 'usr/lib/llvm-20/bin', tools / 'msvc'
    env = os.environ.copy()
    env['LD_LIBRARY_PATH'] = str(tools / 'usr/lib/x86_64-linux-gnu') + os.pathsep + env.get('LD_LIBRARY_PATH', '')
    original = sha(source)
    obj, binary = out / 'compile.obj', out / 'compile.exe'
    commands = [[llvm / 'clang', '--driver-mode=cl', '--target=i686-pc-windows-msvc', '/nologo', '/TC',
                 '/O1', '/GS-', '/clang:-fno-builtin',
                 *['/imsvc' + str(sdk / path) for path in
                   ('sdk/include/um', 'sdk/include/shared', 'sdk/include/ucrt', 'crt/include')],
                 '/c', '/Fo' + str(obj), '--', source],
                [llvm / 'lld-link', '/MACHINE:X86', '/SUBSYSTEM:CONSOLE', '/ENTRY:entry', '/NODEFAULTLIB',
                 '/Brepro', '/OUT:' + str(binary), obj, sdk / 'sdk/lib/um/x86/KERNEL32.lib',
                 sdk / 'sdk/lib/um/x86/d3dcompiler.lib']]
    report = dict(passed=False, source_sha256=original, source=str(source), steps=[])
    try:
        for index, command in enumerate(commands):
            result = subprocess.run(list(map(str, command)), capture_output=True, env=env, timeout=120)
            (out / f'build-{index}.log').write_bytes(result.stdout + result.stderr)
            report['steps'].append(dict(command=list(map(str, command)), exit_code=result.returncode))
            if result.returncode:
                raise RuntimeError('compiler host build failed; see build log')
        if sha(source) != original:
            raise RuntimeError('compiler host source changed during build')
        data = binary.read_bytes()
        if data[:2] != b'MZ' or struct.unpack_from('<H', data, struct.unpack_from('<I', data, 60)[0] + 4)[0] != 0x14c:
            raise RuntimeError('compiler host is not x86 PE')
        dll = out / 'd3dcompiler_47.dll'
        shutil.copyfile(args.d3dcompiler, dll)
        report.update(passed=True, source_unchanged=True, sha256=sha(binary), bytes=len(data),
                      d3dcompiler_47_sha256=sha(dll), compiler_sha256=sha(llvm / 'clang'),
                      linker_sha256=sha(llvm / 'lld-link'))
    except Exception as error:
        report['error'] = str(error)
    (out / 'build.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
