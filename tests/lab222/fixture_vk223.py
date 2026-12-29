"""Replay existing pixel assertions with software Vulkan. No D3D12 binding/command or WARP claims."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import os
import struct
import subprocess
import sys

import numpy as np

if not __debug__:
    raise RuntimeError('pixel checks require assertions')
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tests/lab222'))
import edge_vk223 as vk


def special(f, a, shader):
    # Only edge_line217.check_special injects non-finite values intentionally.
    # Invoke the lower-level replay, leaving the normal evidence gates intact.
    dxbc = shader == 'dxbc'
    src = vk._embedded(Path(os.environ['LEMMY_222_ZIP']))['Surface'] if dxbc else vk.source().encode()
    entry, code = vk._compile(src, 'Surface', dxbc)
    n, h, w, _ = f.shape
    header = struct.pack('<17I', w, h, n, 1, len(code)//4, w-3, h, w, h, 0, 0, 0, 0, 3, 0, 0, 0)
    data = header + code + np.stack((f, a), axis=1).astype('<f4').tobytes()
    raw = subprocess.check_output([vk._runner()[1], entry], input=data)
    return np.frombuffer(raw, dtype='<f2').reshape(f.shape)


def render(args, *, cwd, check, timeout):
    shader, path, width, height, count, *opts = args
    assert check and cwd == path and opts[:4] == ['0'] * 4 and len(opts) == 5
    w, h, n = map(int, (width, height, count))
    mode = int(opts[-1]) & 262143
    sade = bool(int(opts[-1]) & 262144)
    assert mode in (8, 64, 128, 256)
    hdr = mode in (64, 128)

    def decode(p):
        if mode == 128:
            u = np.fromfile(p, '<u4').reshape(h, w)
            # Inverse of halo210.pixels, including the implicit alpha channel.
            rgb = [(u & 2047) << 4, ((u >> 11) & 2047) << 4, (u >> 22) << 5]
            return np.dstack([*rgb, np.full_like(u, 0x3c00)]).astype('<u2').view('<f2')
        a = np.fromfile(p, '<f2' if hdr else 'u1').reshape(h, w, 4)
        return a if hdr else a.astype('f') / 255

    f, a = [np.stack([decode(path / f'{name}-{i:03}.rgba') for i in range(n)]) for name in ('giris', 'nr')]
    if np.isfinite(f).all() and np.isfinite(a).all():
        b = vk.run(f, a, shader=shader, hdr=hdr, sade=sade, active=(w-3, h) if mode != 8 else None,
                   entry='Apply' if mode == 8 else 'Surface', fp16=True)
    else:
        assert mode == 64 and sade and n == 8
        b = special(f, a, shader)
    for i, t in enumerate(b):
        t.astype('<f2').tofile(path / f'cikis-{i:03d}.f16')


def tests(path):
    # Reuse all the original numeric tests. Only replace the subprocess launching the Windows runner.
    src = path.read_text(encoding='utf-8').split('    with TemporaryDirectory() as folder:')[0]
    if path.name == 'edge_line217.py':
        src = src.replace("if __name__ == '__main__':", "if True:")
    ns = dict(__file__=str(path), __name__=path.stem)
    exec(compile(src + '    pass', str(path), 'exec'), ns)
    ns['subprocess'] = SimpleNamespace(run=render)
    return ns


s210 = tests(root / 'arastirma/renk/sahne/halo210.py')
s211 = tests(root / 'tests/lemmylevni2/halo211.py')
s217 = tests(root / 'tests/lemmylevni2/edge_line217.py')
with TemporaryDirectory() as tmp:
    failures = []
    for shader in ['hlsl', 'dxbc']:
        print('CPU Vulkan', shader, 'runner', vk._runner()[2], flush=True)
        for suite, check, modes in [(s210, 'check', [64, 128, 8]), (s210, 'check_helmet', [64, 8]),
                                    (s211, 'check', [64, 128, 256]), (s217, 'check', [8, 256, 64, 128]),
                                    (s217, 'check_special', [None])]:
            for mode in modes:
                try:
                    suite[check](Path(tmp), shader, *([] if mode is None else [mode]))
                except AssertionError as exc:
                    failures.append((shader, suite['__name__'], check, mode, str(exc)))
                    print('FAIL', failures[-1], flush=True)
    if failures:
        raise RuntimeError(failures)
