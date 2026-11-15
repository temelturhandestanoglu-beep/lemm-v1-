#!/usr/bin/env python3
"""Package the standalone Daniel public-NGX diagnostic, never the game mod.

The package contains our executable/controller and a separate probe profile.
It must not redistribute NeuralHub, NVIDIA models, or a game configuration.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import zipfile


HOST_SHA256 = '5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b'
PACKAGE_NAME = 'Lemmylevni-1.6.4-Daniel-On-Kontrol'
CONTROLLER_FILES = (
    'DANIEL-TANI.bat', 'Invoke-DanielDiagnostic.ps1', 'DanielDiagnostic.psm1',
    'neuralhub.ini', 'OKU.txt',
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--probe', required=True, type=Path)
    parser.add_argument('--compiled-source', required=True, type=Path)
    parser.add_argument('--host', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=root, text=True)
    require(not dirty, 'Commit the reviewed source before packaging; working tree is not clean.')
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    require(args.host.is_file() and sha(args.host) == HOST_SHA256, 'Host input identity mismatch.')
    require(args.probe.is_file() and not args.probe.is_symlink(), 'Probe must be a regular file.')
    require(args.compiled_source.is_file(), 'Compiled source is missing.')
    source_dir = root / 'tools/daniel-host-diagnostic'
    require(sha(args.compiled_source) == sha(source_dir / 'probe.cpp'), 'Compiled source differs from reviewed source.')

    data = args.probe.read_bytes()
    require(len(data) >= 64 and data[:2] == b'MZ', 'Probe is not a PE executable.')
    pe = struct.unpack_from('<I', data, 60)[0]
    require(pe + 26 <= len(data) and data[pe:pe + 4] == b'PE\0\0', 'Probe PE header is invalid.')
    machine, characteristics = struct.unpack_from('<H', data, pe + 4)[0], struct.unpack_from('<H', data, pe + 22)[0]
    require(machine == 0x8664 and struct.unpack_from('<H', data, pe + 24)[0] == 0x20B,
            'Probe must be AMD64 PE32+.')
    require(not characteristics & 0x2000, 'Probe must be an executable, not a DLL.')
    require(b'LEMMYLEVNI_PROBE ' in data, 'Probe protocol marker is absent.')

    stage = out / PACKAGE_NAME
    require(not stage.exists(), 'Use a fresh output directory; existing staged files are not overwritten.')
    stage.mkdir(parents=True)
    for name in CONTROLLER_FILES:
        source = source_dir / name
        require(source.is_file() and not source.is_symlink(), f'Missing regular controller file: {name}')
        shutil.copyfile(source, stage / name)
    shutil.copyfile(args.probe, stage / 'DanielHostProbe.exe')
    metadata = {
        'schema_version': 1,
        'probe_filename': 'DanielHostProbe.exe',
        'probe_sha256': sha(args.probe),
        'host_sha256': HOST_SHA256,
        'protocol': 'LEMMYLEVNI_PROBE_JSONL_V1',
        'build_id': '1.6.4-daniel-public-core-probe-v2',
        'source_commit': revision,
        'probe_source_sha256': sha(args.compiled_source),
        'package_kind': 'standalone_diagnostic_not_main_mod',
        'windows_execution_verified_here': False,
        'frame_generation_verified': False,
    }
    (stage / 'probe-build.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    names = sorted([*CONTROLLER_FILES, 'DanielHostProbe.exe', 'probe-build.json'])
    checksums = ''.join(f'{sha(stage / name)}  {name}\n' for name in names)
    (stage / 'SHA256SUMS.txt').write_text(checksums, encoding='utf-8')
    names.append('SHA256SUMS.txt')
    archive_path = out / (PACKAGE_NAME + '.zip')
    with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(names):
            archive.write(stage / name, PACKAGE_NAME + '/' + name)
    with zipfile.ZipFile(archive_path) as archive:
        require(archive.testzip() is None, 'ZIP CRC check failed.')
        expected = {PACKAGE_NAME + '/' + name for name in names}
        require(set(archive.namelist()) == expected, 'Unexpected file in diagnostic ZIP.')
        for name in names:
            require(archive.read(PACKAGE_NAME + '/' + name) == (stage / name).read_bytes(),
                    f'Archived bytes differ: {name}')
    result = {
        'package': str(archive_path), 'package_sha256': sha(archive_path),
        'source_commit': revision, 'files': names,
        'host_bundled': False, 'nvidia_models_bundled': False,
        'main_mod_bundled': False, 'crc_and_member_bytes_verified': True,
        'probe_sha256': sha(args.probe),
    }
    (out / 'package-result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
