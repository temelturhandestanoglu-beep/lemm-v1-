"""Offline Surface or isolated Present halo pass. A CPU Vulkan ICD is required.

LEMMY_222_ZIP points to the verified 2.1.22 release archive. No DLL is loaded.
Dependencies: numpy, g++ (C++17), libvulkan-dev, glslang-tools, spirv-tools,
vkd3d-compiler, mesa-vulkan-drivers (lavapipe). Run from a clean Linux build.
"""
import argparse
import functools
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zipfile

import numpy as np

BASE = Path(__file__).resolve().parents[2]
PACKAGE = '5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759'
DLL = '55b94fa4fd2169576a98a8f333426c404673ed09457b869e372a6688e8a0511b'
# Offsets and hashes in that one verified OptiScaler.dll, not arbitrary bytecode.
DXBC = {
    'Surface': (29880816, 69468, '14fb1e877a5ba259445c32fb12fc098549a5bb7ae7148403321b3ba4c85dbd3c'),
    'Apply': (29788784, 78880, '2ee20abaf9370968b29db18da3530993a58c9727cc3e33bcfb887228e2fe923d'),
    'Scene': (29667584, 121200, 'c4fc0172d0aa728767023a4740fc9b1312f2d3d7c73baf589731e32e4ba35a36'),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source(root=None):
    """Match tools/gen_nr_guard.ps1 raw literal joining, without the terminating NUL."""
    path = Path(root or BASE) / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h'
    chunks = re.findall(r'inline constexpr char GoruntuKorumaShader\[\] =\s*R"\((.*?)\)";',
                        path.read_text(encoding='utf-8'), re.S)
    if len(chunks) != 1:
        raise ValueError('ambiguous guard source')
    return ''.join(re.split(r'\)"\s+R"\(', chunks[0]))


@functools.lru_cache(maxsize=1)
def _embedded(path):
    with path.open('rb') as archive:
        if path.stat().st_size != 392057798 or hashlib.file_digest(archive, 'sha256').hexdigest() != PACKAGE:
            raise ValueError('not the pinned Lemmylevni 2.1.22 archive')
        with zipfile.ZipFile(archive) as z:
            dll = z.read('OptiScaler.dll')
    if sha(dll) != DLL:
        raise ValueError('wrong OptiScaler.dll')
    blobs = {}
    for entry, (offset, size, digest) in DXBC.items():
        b = dll[offset:offset + size]
        if b[:4] != b'DXBC' or struct.unpack_from('<I', b, 24)[0] != size or sha(b) != digest:
            raise ValueError(f'wrong {entry} shader')
        blobs[entry] = b
    return blobs


@functools.lru_cache(maxsize=1)
def _runner():
    folder = tempfile.TemporaryDirectory(prefix='edge_vk223-')
    binary = Path(folder.name) / 'replay'
    cpp = Path(__file__).with_suffix('.cpp')
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++17', '-O2', cpp, '-lvulkan', '-o', binary],
                   check=True)
    return folder, binary, sha(binary.read_bytes())


def _canonical_slots(code, entry, dxbc):
    """Check b0/t0/t1/u3. Only renumber the Binding decorations emitted by vkd3d."""
    slots = {'cb0_0': 8, 't0': 0, 't1': 1, 'u3': 12}
    if entry != 'Surface':
        slots.update({'t2': 2, 't3': 3, 't4': 4, 't5': 5, 't6': 6, 't7': 7, 'u4': 13, 'u5': 14, 'u7': 16})
    words = np.frombuffer(code, dtype='<u4').copy()
    names, found = {}, []
    pos = 5
    while pos < len(words):
        size, op = divmod(int(words[pos]), 65536)
        if not size or pos + size > len(words):
            raise ValueError('broken SPIR-V')
        if op == 5:  # OpName
            names[words[pos + 1]] = words[pos + 2:pos + size].tobytes().split(b'\0')[0].decode()
        if op == 71:  # OpDecorate
            decoration = words[pos + 2]
            if decoration == 34 and words[pos + 3] != 0:
                raise ValueError('expected descriptor set 0')
            if decoration == 33:
                if dxbc:
                    words[pos + 3] = slots[names[words[pos + 1]]]
                found.append(int(words[pos + 3]))
        pos += size
    if sorted(found) != sorted(slots.values()):
        raise ValueError(f'unexpected bindings: {found}')
    result = words.tobytes()
    subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', '-'], input=result, check=True)
    return result


@functools.lru_cache(maxsize=24)
def _compile(program, entry, dxbc):
    name = 'Apply' if entry == 'Scene' else entry
    if dxbc:
        cmd = ['vkd3d-compiler', '-x', 'dxbc-tpf', '-b', 'spirv-binary', '-o', '-', '-']
        code = subprocess.check_output(cmd, input=program)
        name = 'main'
    else:
        with tempfile.TemporaryDirectory() as tmp:
            hlsl, spv = Path(tmp) / 'guard.hlsl', Path(tmp) / 'guard.spv'
            hlsl.write_bytes(program)
            cmd = ['glslangValidator', '-S', 'comp', '-V', '-D', '--shift-UBO-binding', 'comp', '8',
                   '--shift-image-binding', 'comp', '9', '--no-storage-format', '-e', name]
            if entry == 'Scene':
                cmd.append('-DLEMMY_SCENE_SDR=1')
            proc = subprocess.run([*cmd, hlsl, '-o', spv], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if proc.returncode:
                raise ValueError(proc.stdout.decode())
            code = spv.read_bytes()
    return name, _canonical_slots(code, entry, dxbc)


def run(frame, answer, *, shader='hlsl', hdr=False, sade=True, active=None, root=None, metadata=None,
        entry='Surface', fp16=False, package=None):
    """t0 game and t1 NR arrays [N,H,W,4], only. Return float32. active=(width,height).

    Pass shader='dxbc' for the exact 2.1.22 embedded program, 'hlsl' for
    current production source, or a full test-specific HLSL source string.
    Input channels are already decoded texture values. Optional fp16=True
    uses the production output precision. No model or time history is mocked.
    """
    f, a = (np.asarray(x, dtype='<f4') for x in (frame, answer))
    if f.shape != a.shape or f.ndim != 4 or f.shape[-1] != 4 or not f.size:
        raise ValueError('expected matching non-empty [N,H,W,4] arrays')
    if not np.isfinite(f).all() or not np.isfinite(a).all():
        raise ValueError('non-finite input')
    n, h, w, _ = f.shape
    aw, ah = (w, h) if active is None else active
    if not (0 < aw <= w and 0 < ah <= h) or entry not in DXBC:
        raise ValueError('invalid active bounds or entry point')
    if entry == 'Surface':
        flags = (1 if hdr else 0) | (2 if sade else 0)
        params = struct.pack('<12I', aw, ah, w, h, 0, 0, 0, 0, flags, 0, 0, 0)
    else:
        if hdr or (aw, ah) != (w, h):
            raise ValueError('isolated Present requires SDR without padding')
        flags = 128 | (2048 if sade else 0)
        params = struct.pack('<4I4f4I', w, h, (w + 15) // 16, (h + 15) // 16, 0, 0, 0, .1, flags, 0, 16, 0)
    dxbc = shader == 'dxbc'
    if dxbc:
        program = _embedded(Path(package or os.environ['LEMMY_222_ZIP']))[entry]
    else:
        program = (source(root) if shader == 'hlsl' else shader).encode('utf-8')
    name, spv = _compile(program, entry, dxbc)
    _, exe, binary_hash = _runner()
    header = struct.pack('<5I', w, h, n, int(fp16), len(spv) // 4) + params
    payload = header + spv + np.stack((f, a), axis=1).tobytes()
    proc = subprocess.run([exe, name], input=payload, capture_output=True)
    device = proc.stderr.decode().strip()
    if proc.returncode or not device:
        raise RuntimeError(f'Vulkan replay exited {proc.returncode}: {device}')
    if len(proc.stdout) != f.size * (2 if fp16 else 4):
        raise RuntimeError(f'unexpected Vulkan readback: {proc.stdout[:1200]!r}')
    output = np.frombuffer(proc.stdout, dtype='<f2' if fp16 else '<f4').reshape(f.shape).astype(np.float32)
    if not np.isfinite(output).all():
        raise ValueError('unwritten or non-finite output')
    if metadata is not None:
        metadata.update(entry=entry, device=device, flags=flags, active=[aw, ah], shape=list(f.shape),
                        store='RGBA16F' if fp16 else 'RGBA32F', runner_sha256=binary_hash,
                        path='2.1.22 DXBC' if dxbc else 'source' if shader == 'hlsl' else 'test HLSL',
                        shader_sha256=sha(program), spirv_sha256=sha(spv), output_sha256=sha(proc.stdout))
        if dxbc:
            metadata.update(package_sha256=PACKAGE, dll_sha256=DLL)
    return output
