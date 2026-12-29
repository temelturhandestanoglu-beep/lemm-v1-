"""Reproduce the 80×80 residual before trying any new guard. Never accepts an image candidate."""
from pathlib import Path
import json
import runpy
import subprocess
import sys

import numpy as np

from edge_vk223 import BASE, run, sha

RELEASES = ['9532cdcd5d791e10b106ff6b1c886a3a044bd35a', '63312fbb6eed0e4ce8f803119dc171c88f5ac9be']


def reproduce(root):
    files = ['OptiScaler/dlssnr/amd/GoruntuKoruma.h', 'tests/lemmylevni2/edge_line217.py']
    for name in files:
        for rev in RELEASES:
            original = subprocess.check_output(['git', 'show', f'{rev}:{name}'], cwd=root)
            if original != (root / name).read_bytes():
                raise ValueError(f'unmatched baseline {rev} {name}')
    reference = runpy.run_path(str(root / files[1]))['reference']
    cases = [(x, z, w) for x, z in [(39, 230), (40, 230), (39, 120)] for w in (1, 2, 3, 4, 5, 8, 12, 16)]
    f = np.full((len(cases), 80, 80, 4), 40 / 255, 'f')
    f[:, :, 40:, :3] = 150 / 255
    a = f.copy()
    a[..., 3] = np.indices((80, 80)).sum(0) / 256
    for d, (x, z, w) in zip(a, cases):
        start = 40 - w if x == 39 else 40
        d[:, start:start+w, :3] = z / 255
    cpu = np.stack([reference(x[..., :3], y[..., :3], False) for x, y in zip(f, a)])
    report = dict(sources=RELEASES, method='stationary SDR grey, code units /255, middle row',
                  files={p: sha((root / p).read_bytes()) for p in files}, frames=len(cases),
                  tool=sha(Path(__file__).read_bytes()), runs=[])
    for entry, padded in [('Surface', False), ('Apply', False), ('Surface', True)]:
        ff, aa = f, a
        if padded:
            ff, aa = [np.pad(t, ((0, 0), (0, 1), (0, 3), (0, 0)), constant_values=k)
                      for t, k in [(f, .25), (a, .875)]]
        results = []
        for shader in ('hlsl', 'dxbc'):
            meta = {}
            opts = dict(root=root, entry=entry, shader=shader, active=(80, 80), fp16=padded)
            b = run(ff, aa, metadata=meta, **opts)
            if b.tobytes() != run(ff, aa, **opts).tobytes():
                raise ValueError('different repeats')
            for region in [np.s_[..., 3], np.s_[:, 80:], np.s_[:, :, 80:]]:
                if b[region].tobytes() != aa[region].tobytes():
                    raise ValueError('alpha or padding changed')
            rgb = b[:, :80, :80, :3]
            np.testing.assert_allclose(rgb, cpu, atol=.6/255, rtol=0)  # edge_line217.py SDR
            meta.update(repeats=2, alpha_padding='exact', cpu_max_abs_codes=float(np.max(abs(rgb - cpu)) * 255),
                        input_sha256=sha(ff.tobytes() + aa.tobytes()))
            report['runs'].append(meta)
            results.append(b)
        if results[0].tobytes() != results[1].tobytes():
            raise ValueError(f'source and embedded differ on {entry}, padding={padded}')
        if not padded:
            report[entry] = [dict(x=x, injection=z, width=w, cpu=float(cpu[i, 40, x, 0] * 255),
                                  hlsl_and_dxbc=float(results[0][i, 40, x, 0] * 255))
                             for i, (x, z, w) in enumerate(cases)]
    return report


if __name__ == '__main__':
    print(json.dumps(reproduce(Path(sys.argv[1]) if len(sys.argv) > 1 else BASE), indent=2))
