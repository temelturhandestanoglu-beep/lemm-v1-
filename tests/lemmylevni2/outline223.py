"""The halo rule's own shader text on the CPU: against the numpy reference and limits of edge_line217.py, then the scenes and limits of the
older halo tests (halo210-halo213). A quick look on any machine; the same checks run with the shipped bytecode on D3D12 WARP."""
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests/lemmylevni2'), str(ROOT / 'arastirma/renk/sahne')]
import edge_line217 as line  # noqa: E402
import halo210, halo211, halo212, halo213  # noqa: E402,E401

MAIN = r'''
int main(int argc, char**)
{
    int size[2];
    if (fread(size, 4, 2, stdin) != 2)
        return 1;
    w = size[0];
    h = size[1];
    const size_t n = size_t(w) * h * 3;
    std::vector<float> f(n), a(n), o(n);
    if (fread(f.data(), 4, n, stdin) != n || fread(a.data(), 4, n, stdin) != n)
        return 2;
    frame.data = f.data();
    answer.data = a.data();
    for (int y = 0; y < int(h); ++y)
        for (int x = 0; x < int(w); ++x)
        {
            const size_t k = (size_t(y) * w + x) * 3;
            const float3 r = EdgeLine(int2(x, y), float3(f[k], f[k + 1], f[k + 2]), float3(a[k], a[k + 1], a[k + 2]), argc > 1);
            o[k] = r.x;
            o[k + 1] = r.y;
            o[k + 2] = r.z;
        }
    return fwrite(o.data(), 4, n, stdout) == n ? 0 : 3;
}
'''


def build(folder, text=None):
    """text: the rule to compile; today's product text by default."""
    if text is None:
        text = (ROOT / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h').read_text(encoding='utf-8-sig')
    assert text.count('// EDGELINE_BEGIN\n') == text.count('// EDGELINE_END\n') == 1
    rule = text[text.index('// EDGELINE_BEGIN\n'):text.index('// EDGELINE_END\n')]
    exe = Path(folder) / 'rule'
    source = '#include "hlsl_cpu.h"\n' + re.sub(r'\[(unroll|branch|loop)\]', '', rule) + MAIN
    subprocess.run(['g++', '-std=c++17', '-O2', '-w', '-I' + str(ROOT / 'tests'), '-x', 'c++', '-', '-o', exe], input=source, text=True, check=True)
    return exe


def apply(exe, game, nr, hdr):
    h, w = game.shape[:2]
    raw = np.int32([w, h]).tobytes() + b''.join(np.ascontiguousarray(v[..., :3], '<f4').tobytes() for v in (game, nr))
    out = subprocess.run([exe] + (['hdr'] if hdr else []), input=raw, stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(out, '<f4').reshape(h, w, 3)


def stored(out):
    """What a D3D12 card keeps of it in an RGBA16F texture: a write cuts the value off, it does not round it."""
    half = out.astype('<f2')
    return np.where(half.astype('f') > out, np.nextafter(half, np.float16(-np.inf)), half).astype('<f2')


def scenes(exe):
    for hdr in (False, True):
        for name, game, nr in line.scenes():
            if hdr:
                game, nr = ((3 * v ** 2.2).astype('<f2').astype('f') for v in (game, nr))
                back = lambda v: (np.maximum(v, 0) / 3) ** (1 / 2.2)
            else:
                game, nr = ((np.rint(v * 255) / 255).astype('f') for v in (game, nr))
                back = lambda v: v
            out = apply(exe, game, nr, hdr)
            line.same(back(out), back(line.reference(game, nr, hdr)), name, .6 / 255)
            line.limits(f'{"linear" if hdr else "display"} {name}', name, back(game), back(nr), back(out))


def older(exe):
    """Glints, wires, highlights and one-pixel arcs of halo211-213 and the helmet of halo210, with their own limits."""
    def run(f, nr, mode):
        hdr = mode == halo210.FP16
        out = apply(exe, *(v.astype('f') / (1 if hdr else 255) for v in (f, nr)), hdr)
        return stored(out).astype('f') if hdr else np.rint(out * 255)

    def left(out, f, nr, mask):
        src = f[mask, :3].astype('f')
        part = (out[mask] - src) / (nr[mask, :3] - src)
        assert part.min() >= 0 and part.max() <= 1
        return part

    for mode in (halo210.FP16, halo211.SURFACE8):
        kept = 0
        for kind, f, nr, mask in halo211.trials(mode):
            out = run(f, nr, mode)
            if kind == 'fringe':
                assert left(out, f, nr, mask).max() < .65, (mode, kind)
            else:
                np.testing.assert_array_equal(out[mask], nr[mask, :3], err_msg=f'211 {mode} {kind}')
                kept += 1
        for kind, f, nr, mask in halo212.trials(mode):
            out = run(f, nr, mode)
            np.testing.assert_array_equal(out[~mask], nr[~mask][:, :3])
            if kind in ('curve', 'thin'):
                assert left(out, f, nr, mask).mean() < (.12 if kind == 'thin' else .65), (mode, kind)
            else:
                np.testing.assert_array_equal(out[mask], nr[mask, :3], err_msg=f'212 {mode} {kind}')
                kept += 1
        arcs = []
        for f, nr, arc in halo213.trials(mode):
            out = run(f, nr, mode)
            if arc is None:
                np.testing.assert_array_equal(out, nr[..., :3], err_msg=f'213 {mode} glint')
                kept += 1
                continue
            np.testing.assert_array_equal(out[~arc], nr[~arc][:, :3])
            part = left(out, f, nr, arc)
            assert not np.count_nonzero(part[:, 0] == 1), (mode, 'a missed pixel on an arc')
            arcs.append(part.mean())
        assert len(arcs) == 48 and np.mean(arcs) < .058
        print(f'mode {mode}: {kept} glints, wires and highlights untouched, {len(arcs)} arcs, {np.mean(arcs):.3f} of their added light left')
    for mode in (halo210.FP16, halo210.SDR):
        for i in range(2):
            f, nr = halo210.pair(mode, i == 1)
            edge = nr.shape[1] - (3 if mode == halo210.FP16 else 0)  # The last three columns are padding the pass copies.
            out = nr.astype('f').copy()
            out[:, :edge, :3] = run(f[:, :edge], nr[:, :edge], mode)
            halo210.judge(out, f, nr, mode, i)
        for wide in (False, True):
            for sky in (False, True):
                f, nr, mask, protected = halo210.helmet(mode, wide, sky)
                out = run(f, nr, mode)
                np.testing.assert_allclose(out[protected], nr[protected, :3], rtol=0, atol=1 if mode == halo210.SDR else 0)
                added = nr[mask, 0].astype('f') - f[mask, 0].astype('f')
                stays = out[mask, 0] - f[mask, 0].astype('f')
                assert stays.min() >= 0 and stays.mean() < .78 * added.mean(), (mode, wide, sky)


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        program = build(folder)
        scenes(program)
        older(program)
    print("PASS outline223: the rule's text equals its reference and keeps the limits of the older halo tests (CPU)")
