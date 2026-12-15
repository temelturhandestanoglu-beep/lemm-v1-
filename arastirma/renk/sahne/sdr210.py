"""WARP regressions for old-game RGB8 guards. Synthetic pairs, not captured game frames."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp

W, H = 256, 144
Y = np.array([.2126, .7152, .0722])
# Low, medium and high chroma, with a small hue shift in the answer.
PATCHES = [([164, 92, 73], [142, 108, 88]), ([167, 112, 52], [145, 110, 88]),
           ([38, 92, 135], [65, 86, 117]), ([188, 89, 98], [153, 112, 112]),
           ([92, 132, 75], [109, 121, 84]), ([196, 146, 104], [168, 146, 118]),
           ([145, 63, 197], [131, 83, 163]), ([84, 151, 164], [97, 144, 140])]


def pairs():
    game = np.zeros((H, W, 4), 'u1')
    game[..., 3] = np.arange(W)
    # Approximate the logged 0.182/255 neural luminance over zero input.
    # Only frame statistics are known. The synthetic noise pattern is ours.
    answer = game.copy()
    answer[::2, ::2, 1] = 1
    yield game, answer
    # Two identical nonzero answers before and after a return to black.
    # On the unchanged source, stale temporal history can otherwise re-light black.
    high = game.copy()
    high[..., :3] = 6
    yield game, high
    yield game, answer
    yield game, high
    edge = game.copy()
    edge[:, W//2, :3] = 1
    yield edge, edge
    # A dark 1-code field is not the same as absolute zero.
    near = game.copy()
    near[..., :3] = 1
    yield near, near
    src, nr = game.copy(), game.copy()
    for i, (f, a) in enumerate(PATCHES):
        band = np.s_[:, i*32:(i+1)*32, :3]
        src[band], nr[band] = f, a
    yield src, nr


def hue(rgb):
    # Same OKLab hue definition as PassiveSdr.h. All patches have visible chroma.
    v = rgb / 255.
    linear = np.where(v <= .04045, v/12.92, ((v+.055)/1.055)**2.4)
    lms = linear @ np.array([[.41222147, .53633254, .05144599],
                             [.21190350, .68069955, .10739696],
                             [.08830246, .28171884, .62997870]]).T
    a, b = (np.cbrt(lms) @ np.array([[1.97799850, -2.42859221, .45059371],
                                      [.02590404, .78277177, -.80867577]]).T).T
    assert (np.hypot(a, b) > .03).all()
    return np.arctan2(b, a)


def check(run):
    for dither, temporal in [(False, False), (True, False), (False, True), (True, True)]:
        mode = 8 | (2 if temporal else 0)  # WARP harness mask, including halo reduction.
        on = run(mode | warp.BOTH, dither)
        off = run(mode | warp.LIGHT, dither)
        for out in (on, off):
            assert np.isfinite(out).all()
            assert (np.rint(out[..., 3]*255) == np.arange(W)).all()
        black = on[[0, 2], ..., :3]
        assert np.count_nonzero(black) == 0, ('black residual', black.max(), mode, dither)
        assert off[0, ..., :3].max() > 0, 'black correction acted while disabled'
        assert np.array_equal(on[1], on[3]), 'stale temporal history after black'
        assert on[1, ..., :3].mean() > 0, 'larger residual was crushed'
        assert np.array_equal(on[4, :, W//2-1:W//2+2], off[4, :, W//2-1:W//2+2]), 'edge'
        assert np.array_equal(on[5], off[5]), 'near black'
        if not (dither or temporal):
            continue
        src, nr = np.array(PATCHES, float).transpose(1, 0, 2)
        final = np.array([on[-1, :, i*32+4:i*32+28, :3].mean(axis=(0, 1))*255 for i in range(len(src))])

        def error(image):
            diff = hue(image) - hue(src)
            return np.abs(np.degrees(np.arctan2(np.sin(diff), np.cos(diff)))).mean()

        before, after = error(nr), error(final)
        luma = np.max(np.abs((final - nr) @ Y))
        print('SDR210', dither, temporal, 'hue', before, '->', after, 'max Y drift', luma, flush=True)
        assert after < .85*before
        assert luma < .1, 'mid-tone brightness changed'
    print('PASS SDR210 black/history/edge/near black/hue/alpha')


def main():
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        exe = warp.compile_test(tmp, False)
        frames = list(pairs())
        for i, (f, a) in enumerate(frames):
            f.tofile(tmp / f'giris-{i:03d}.rgba')
            a.tofile(tmp / f'nr-{i:03d}.rgba')

        def run(mode, dither):
            subprocess.run([exe, tmp, str(W), str(H), str(len(frames)), '0', '0', '0',
                            str(int(dither)), str(mode)], cwd=tmp, check=True, timeout=120,
                           stdout=subprocess.DEVNULL)
            return np.stack([np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(H, W, 4)
                             for i in range(len(frames))]).astype(float)

        check(run)


if __name__ == '__main__':
    main()
