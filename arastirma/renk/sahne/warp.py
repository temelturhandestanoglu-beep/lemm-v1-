"""Run the 2.1.3 image guard and its predecessor on the same synthetic SDR pairs, with no NR binaries."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
Y = np.array([.2126, .7152, .0722], 'f')
PAIRS = 4
BLACK, LIGHT, UPSCALE, LATE, PRESENT = 512, 1024, 2048, 4096, 8192
BOTH = BLACK | LIGHT


def compile_test(tmp, prior, header=None):
    src = (ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    if not prior:
        anchor = '    double elapsed = 0;'
        assert src.count(anchor) == 1
        src = src.replace(anchor, '''
    const LemmySdr::ScenePath path { true, bool(mode & 2048), bool(mode & 8192), true,
                                     bool(mode & 4096), true, 0, 0, 0 };
    if (path.Allowed())
    {
        s.adaptiveBlack = (mode & 512) != 0;
        s.lightColour = (mode & 1024) != 0;
    }
''' + anchor)
        src = '#include "' + (AMD / 'SceneSdr.h').as_posix() + '"\n' + src
    hdr = header or (tmp / 'prior.h' if prior else AMD / 'GoruntuKoruma.h')
    src = src.replace('../OptiScaler/dlssnr/amd/GoruntuKoruma.h', hdr.as_posix())
    out = tmp / ('before.exe' if prior else 'after.exe')
    (tmp / 'run.cpp').write_text(src, encoding='utf-8')
    subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX',
                    '/I'+str(AMD), 'run.cpp', '/Fe:' + str(out), '/link', 'windowscodecs.lib'], cwd=tmp, check=True)
    return out


def sample(w, h, k):
    # Lifted, crushed, locally mixed and an independent warm/cool gradient after quantizer tuning.
    x = np.arange(w, dtype='f')[None, :] / w
    y = np.arange(h, dtype='f')[:, None] / h
    rng = np.random.default_rng([107, 319, 7661, 11867][k])
    if k == 3:
        t = .5 + .46*np.sin(8*x+3*y+1.5*np.sin(7*y))
        hue = np.where((y < .53)[..., None], [39, -7, -35], [-33, 7, 29]).astype('f')
    elif k == 2:
        t = .5 + .26*np.cos(13*x+1.2*np.sin(9*y)) + .23*np.sin(18*y+5*x)
        hue = np.array([-38, 11, 19], 'f')
    else:
        t = np.broadcast_to(x, (h, w))
        hue = np.array([32, -10, -21], 'f')
    l = (7 + 227*t + rng.normal(0, 1.2, (h, w)).astype('f')).clip(0, 250)
    sat = np.minimum(1, np.minimum(l, 255-l)/43)
    rgb = np.rint(l[..., None]+sat[..., None]*hue).clip(0, 255)
    src = np.empty((h, w, 4), 'u1')
    src[..., :3] = rgb
    src[..., 3] = (np.arange(w) % 256)[None, :]
    nr = src.copy()
    lift = (6, -6, np.where(y < .5, 5, -7).astype('f'), np.where(x < .46, -5, 4).astype('f'))[k]
    drift = np.where(l < 53, lift, np.where(l >= 172, -22, 0))
    mean = rgb @ Y
    edited = mean[..., None]+(.81 if k == 3 else .73)*(rgb-mean[..., None])+drift[..., None]
    nr[..., :3] = np.rint(edited).clip(0, 255)
    # Unchanged HUD strokes and a bright one-pixel world edge over a moving field.
    src[30:66, 30:300, :3] = nr[30:66, 30:300, :3] = 29
    src[32:65:4, 30:300, :3] = nr[32:65:4, 30:300, :3] = 238
    src[:, w//2, :3] = 240
    nr[:, w//2, :3] = 195
    # A neutral control and a small alternating residual with zero local mean.
    nr[-48:] = src[-48:]
    src[80:100, :120, :3] = nr[80:100, :120, :3] = 25
    nr[80:100, :120:2, :3] = 29
    nr[80:100, 1:120:2, :3] = 21
    return src, nr


def metrics(src, out):
    a = src[..., :3].astype('f')
    b = out[..., :3].astype('f')
    x, y = a @ Y, b @ Y
    err = abs(x-y)
    chroma = np.linalg.norm((a-x[..., None])-(b-y[..., None]), axis=-1)
    dark = x < 44
    high = x >= 185
    mid = (x >= 68) & (x < 150)
    return np.array([err[dark].mean(), err[high].mean(), chroma[mid].mean(), err[mid].mean()])


def compare(root, prior, current, h):
    w = h*16//9
    for i in range(PAIRS):
        f, a = sample(w, h, i)
        f.tofile(root / f'giris-{i:03d}.rgba')
        a.tofile(root / f'nr-{i:03d}.rgba')
        del f, a

    def run(exe, mode, legacy=False):
        args = ['.35', '.25', '.4', '1'] if legacy else ['0']*4
        subprocess.run([exe, root, str(w), str(h), str(PAIRS), *args, str(mode)], cwd=root,
                       stdout=subprocess.DEVNULL, check=True, timeout=420)
        return [root / f'cikis-{i:03d}.f16' for i in range(PAIRS)]

    def signatures(exe, mode, legacy=False):
        return [hashlib.sha256(p.read_bytes()).hexdigest() for p in run(exe, mode, legacy)]

    for guard, legacy in [(8, False), (10, True)]:
        old = signatures(prior, guard, legacy)
        # Old controls remain enabled while each new option is requested but ineligible.
        for flags in [0, BOTH | UPSCALE, BOTH | LATE, BOTH | PRESENT]:
            assert old == signatures(current, guard | flags, legacy), (h, guard, flags)
        print('PASS RGBA16F', h, guard, 'off/upscale/late/present', old[0], flush=True)

    def read(name, k):
        return np.fromfile(root / f'{name}-{k:03d}.rgba', 'u1').reshape(h, w, 4)

    for k in range(PAIRS):
        print('SCORE', h, k, 'nr', *metrics(read('giris', k), read('nr', k)), flush=True)
    for guard in [0, 8]:
        scores = {}
        for flag in [0, BLACK, LIGHT, BOTH]:
            if guard or flag:
                run(current, guard | flag)
            values = []
            for k in range(PAIRS):
                src, nr = read('giris', k), read('nr', k)
                if guard or flag:
                    data = np.fromfile(root / f'cikis-{k:03d}.f16', '<f2').reshape(h, w, 4)
                    assert np.isfinite(data).all()
                    out = np.rint(255*data.astype('f')).clip(0, 255).astype('u1')
                else:
                    out = nr
                assert np.array_equal(out[..., 3], nr[..., 3])
                if not flag:
                    np.save(root / f'control{k}.npy', out)
                base = np.load(root / f'control{k}.npy', mmap_mode='r')
                for roi in [np.s_[32:64, 32:298], np.s_[:, w//2], np.s_[-45:], np.s_[83:97, 3:117]]:
                    assert np.array_equal(base[roi], out[roi]), (h, k, guard, flag, roi)
                values.append(metrics(src, out))
                print('MEASURE', h, k, guard, flag, *values[-1], flush=True)
            scores[flag] = np.stack(values)
        ref = scores[0]
        for flag in [BLACK, LIGHT, BOTH]:
            # No aggregate cancellation between lifted, crushed and mixed scenes.
            new = scores[flag]
            if flag & BLACK:
                assert (new[:, 0] < .85*ref[:, 0]).all(), (new, ref)
            if flag & LIGHT:
                assert (new[:, 1:3] < .85*ref[:, 1:3]).all(), (new, ref)
            assert (new <= ref+.12).all(), (new, ref)
        print('PASS SCENE', h, guard, 'alpha/HUD/strip/neutral/texture isolated+combined', flush=True)


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        # Read with today's halo rule in the place of its own: everything else has to be the same bits.
        sys.path.insert(0, str(ROOT / 'tests/lemmylevni2'))
        from halo_rule223 import with_rule
        (tmp / 'prior.h').write_text(with_rule(Path(sys.argv[1]).read_text(encoding='utf-8-sig')), encoding='utf-8')
        compare(tmp, compile_test(tmp, True), compile_test(tmp, False), int(sys.argv[2]))
