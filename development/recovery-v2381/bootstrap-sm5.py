#!/usr/bin/env python3
"""Fetch exact official inputs and build the unchanged SM5 compiler host."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import urllib.request
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download(record, output):
    request = urllib.request.Request(record['url'], headers={'User-Agent': 'Lemmylevni-verification-only/1.0'})
    count = 0
    with urllib.request.urlopen(request, timeout=120) as response, output.open('xb') as stream:
        while block := response.read(1024 * 1024):
            count += len(block)
            require(count <= record['bytes'], 'Download exceeded pinned byte count')
            stream.write(block)
    require(count == record['bytes'] and sha(output) == record['sha256'], 'Official input identity mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--tools', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    root, tools, out = args.source.resolve(), args.tools.resolve(), args.out.resolve()
    require(not out.exists(), 'SM5 output already exists')
    out.mkdir(parents=True)
    assets = out / 'assets'
    assets.mkdir()
    pin = json.loads(Path(__file__).with_name('additional-tools.json').read_text())
    wibo = assets / 'wibo-x86_64'
    package = assets / 'windowsdesktop-win-x86.nupkg'
    download(pin['wibo'], wibo)
    download(pin['compiler_package'], package)
    wibo.chmod(0o755)
    definition = pin['compiler_package']
    with zipfile.ZipFile(package) as archive:
        matches = [entry for entry in archive.infolist() if entry.filename == definition['member']]
        require(len(matches) == 1, 'Pinned compiler package member is missing or duplicated')
        entry = matches[0]
        require(not entry.is_dir() and entry.file_size == definition['member_bytes'], 'Compiler member size mismatch')
        data = archive.read(entry)
    require(hashlib.sha256(data).hexdigest() == definition['member_sha256'], 'Compiler DLL SHA256 mismatch')
    require(data[:2] == b'MZ' and struct.unpack_from('<H', data, struct.unpack_from('<I', data, 60)[0] + 4)[0] == 0x14c,
            'Compiler DLL is not the required x86 PE')
    dll = assets / 'd3dcompiler_47.dll'
    dll.write_bytes(data)
    checked = []
    for entrypoint in ('Smooth', 'Match'):
        metadata = json.loads((root / f'OptiScaler/legacy_motion/native/F5{entrypoint}Shader.json').read_text())
        require(metadata['compiler']['d3dcompiler_47_sha256'] == definition['member_sha256'] and
                metadata['compiler']['driver_sha256'] == pin['compiler_host_sha256'],
                'Pinned SM5 tools differ from unchanged production shader metadata')
        checked.append(entrypoint)
    command = ['python3', '-B', str(root / 'tools/build-f5-sm5-compiler.py'), '--repo', str(root),
               '--toolchain', str(tools / 'windows-cross'), '--d3dcompiler', str(dll), '--out', str(out / 'compiler')]
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (out / 'compiler-host.log').write_bytes(result.stdout)
    require(result.returncode == 0, 'SM5 compiler host build failed; see compiler-host.log')
    require(sha(out / 'compiler/compile.exe') == pin['compiler_host_sha256'],
            'SM5 compiler host differs from pinned production compiler')
    report = dict(schema=1, passed=True, official_inputs=pin, shader_metadata_checked=checked,
                  command=command, compiler_host_sha256=sha(out / 'compiler/compile.exe'),
                  product_shaders_recompiled_here=False, physical_gpu_executed=False)
    (out / 'additional-tools-result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'passed': True, 'compiler_host_sha256': report['compiler_host_sha256']}))


if __name__ == '__main__':
    main()

