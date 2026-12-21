"""Compare two complete RenoDX SPIR-V sets on an independent SDR motion sequence.

Run from the repository with python3 -B tests/fast_surface/holdout.py PREVIOUS CANDIDATE.
The tone filter is stateless. The measured history belongs to the processing path.
"""
import argparse
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np


NAMES = ('control', 'railing', 'flashlight', 'pan', 'reverse', 'overlap', 'HUD', 'smoke', 'thin')
N, F, H, W = len(NAMES), 15, 144, 256
Y, X = np.mgrid[:H, :W]
CUTS = np.arange(N) % 4 + 6
HUD = ((abs(X-130) < 2) & (abs(Y-70) < 18)) | ((abs(Y-70) < 2) & (abs(X-130) < 18))


def shift(i, t):
    if i == 4:
        return 9. - abs(t*5.75)
    return t*(1.5 if i == 7 else 7.75)


def generate(path):
    """Paired inputs differ only in the foreground colour before each cut."""
    noise = np.random.default_rng(20261221).normal(0, 5, (H, W, 1))
    screen = np.zeros((N, F, H, W), bool)
    tracked = np.zeros_like(screen)
    with path.open('wb') as file:
        for i, cut in enumerate(CUTS):
            dx = 2.5 if i in (3, 6) else 0.
            a, b = ([64,70,77], [67,70,75]) if i == 7 else ([217,165,76], [52,96,195])
            for f in range(F):
                t = f - cut
                x, y = X-118-shift(i,t), Y-70
                u = X + dx*t
                bg = np.stack([88+32*np.sin(u*.12+Y*.078), 115+23*np.cos(Y*.33),
                               155+21*np.sin((u+Y)*.5)], axis=-1)
                if i in (1,7,8):
                    bg = np.full_like(bg, [55.,64.,71.])
                if i == 2:
                    bg *= .15
                if i == 5:
                    bg += noise
                alpha = np.clip(32-np.sqrt((x/1.5)**2+y*y), 0, 1)
                if i == 1:
                    alpha = ((abs(x)<71) & (abs(y)<58) & ((x%13)<3)).astype(float)
                elif i == 2:
                    alpha = np.exp(-((x/31)**2+(y/24)**2)*2.8)
                elif i == 4:
                    alpha = ((abs(x)<29) & (abs(y)<43)).astype(float)
                elif i == 5:
                    alpha = np.maximum(alpha, (abs(x+y*.52)<12) & (abs(y)<63))
                elif i == 7:
                    alpha = np.clip(.5+.4*np.sin(x*.08+y*.07),0,1)*np.exp(-((x/59)**2+(y/43)**2))
                elif i == 8:
                    alpha = (abs(x+.38*y)<1.25).astype(float)

                mv = np.zeros((H,W,2))
                mv[...,0] = dx
                mv[alpha>.5,0] = shift(i,t-1) - shift(i,t)
                if i in (2,4,7,8) or f == 0:
                    mv *= 0.
                for colour in (a, b if i and t < 0 else a):
                    rgb = (1.-alpha[...,None])*bg + alpha[...,None]*colour
                    if i == 6:
                        rgb[HUD] = [250,246,233]
                    rgba = np.dstack([np.clip(np.rint(rgb),0,255), np.full_like(X,255)])
                    file.write(rgba.astype('u1').tobytes())
                file.write(mv.astype('<f2').tobytes())
                file.write(np.where(alpha>.5,.15,.69).astype('<f4').tobytes())
                if not i:
                    continue  # Identical control is checked separately, never scored.
                if t == -1:
                    last = alpha > .035
                    source = last.copy()
                    if i == 6:
                        source &= ~HUD
                if 0 <= t < 4:
                    # Original screen-space test. Keep only the initial strip while exposed.
                    clear = alpha <= .035
                    last &= clear
                    screen[i,f] = last
                    # Track the same background texels from t=-1. In pan/HUD the
                    # foreground-independent backward flow is +2.5 so the background
                    # moves left. Round total displacement once, half pixels away from 0.
                    # Remain in source coordinates between frames to avoid drift.
                    shift_x = int(np.floor(dx*(t+1)+.5))
                    if i == 6:
                        clear &= ~HUD
                    source[:, :shift_x] = False
                    source[:, shift_x:] &= clear[:, :W-shift_x]
                    tracked[i,f,:,:W-shift_x] = source[:, shift_x:]
    assert screen.sum()*3 == 73458 and tracked.sum()*3 == 77994
    assert not tracked[6,:,HUD].any()
    assert np.array_equal(screen[[1,2,4,5,7,8]], tracked[[1,2,4,5,7,8]])
    return screen, tracked


@dataclass(frozen=True)
class Error:
    total: int
    count: int
    changed: int
    peak: int

    @classmethod
    def measure(cls, values):
        return cls(int(values.sum()), values.size, np.count_nonzero(values), int(values.max()))

    @property
    def mae(self):
        return self.total / self.count


def read(path, tag, mode):
    a, b = np.fromfile(path/f'{tag}-tone-{mode}', 'u1').reshape(2,N,F,H,W,3).astype('i2')
    assert np.array_equal(a[0],b[0]), 'Identical control changed'
    assert all(np.any(a[i,t-1] != b[i,t-1]) for i,t in enumerate(CUTS) if i), 'Missing foreground contrast'
    return a, b


def report(path, masks, strict, names=NAMES):
    post = np.arange(F)[None,:] >= CUTS[:,None]
    post[0] = False
    areas = [("Whole", post)]
    if masks is not None:
        areas += [("Screen", masks[0]), ("Tracked", masks[1])]
    failures = []
    print('256x144 SDR, 8 moving scenes and 1 identical control, 15 frames per scene.')
    print('Whole = all frames after input convergence.')
    if masks is not None:
        print('Both reveal tests cover four frames. Screen in screen space, Tracked follows motion without HUD.')
    print('The identical control is checked separately. MAE is measured on raw 8-bit channels.')
    print('Quality = MAE against real passes, pooled across active scenes. Lower is better.')

    def check(label, passed):
        print('  ', 'PASS' if passed else 'FAIL', label)
        if not passed:
            failures.append(label)

    for n in ('2','3'):
        print(f'\nStrength {n}.00')
        real, twin = read(path, 'ref', 'real'+n)
        assert np.array_equal(real[post],twin[post]), 'Real reference retained earlier colours'
        metrics = {}
        for label, tag, mode in [('Extrapolation','ref','ext'), ('Previous','baseline','fast'),
                                 ('Candidate','candidate','fast')]:
            a, b = read(path, tag, mode+n)
            delta = np.abs(a-b)
            regions = [Error.measure(delta[mask]) for _, mask in areas]
            residual = a[1:] - real[1:]
            absolute = int(np.abs(residual).sum())
            temporal = int(np.abs(np.diff(residual,axis=1)).sum())
            metrics[label] = (regions, absolute, temporal)
            print(f'{label}  realMAE={absolute/residual.size:.8f}  '
                  f'temporalMAE={temporal/((N-1)*(F-1)*H*W*3):.8f}')
            for (region, _), err in zip(areas, regions, strict=True):
                print(f'  {region:6s}  MAE={err.mae:.8f}  changed={err.changed}/{err.count}  peak={err.peak}')
            if label == 'Candidate':
                for i, name in enumerate(names[1:],1):
                    values = delta[i,CUTS[i]:]
                    counts = ' '.join(f'{label}Changed={np.count_nonzero(delta[i][mask[i]])}'
                                      for label, mask in areas)
                    print(f'    {name}  {counts}  peak={values.max()}  realMAE={np.abs(residual[i-1]).mean():.8f}')

        ext, previous, candidate = (metrics[k] for k in ('Extrapolation','Previous','Candidate'))
        for idx, (region, _) in enumerate(areas):
            old, new = previous[0][idx], candidate[0][idx]
            assert old.count == new.count
            reduction = (f'{100*(old.total-new.total)/old.total:.5f}%' if old.total
                         else 'undefined because the previous error was zero')
            # Equal sample counts permit an exact threshold test before any display rounding.
            check(f'{n}.00 {region} MAE reduction >=95% ({reduction})', 20*new.total <= old.total)
            check(f'{n}.00 {region} zero residual in Extrapolation', ext[0][idx].total == 0)
            check(f'{n}.00 {region} zero residual in candidate', new.total == 0)
        check(f'{n}.00 pooled realMAE <= previous', candidate[1] <= previous[1])
        check(f'{n}.00 pooled temporalMAE <= previous', candidate[2] <= previous[2])
    if strict and failures:
        raise SystemExit(f'{len(failures)} holdout checks failed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('previous', type=Path, help='Complete 2.2 RenoDX SPIR-V directory')
    p.add_argument('candidate', type=Path, help='Complete candidate RenoDX SPIR-V directory')
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--blind', action='store_true', help='Use the second set of eight scenes, full frame only')
    p.add_argument('--strict', action='store_true',
                   help='Require >=95%% lower raw MAE, zero candidate and extrapolation residuals, '
                        'and no regression in either pooled quality measure at each strength')
    args = p.parse_args()
    if not __debug__ or args.jobs < 1:
        p.error('Enable assertions and use at least one job')
    for key in list(os.environ):
        if key.startswith('NR_IL_'):
            del os.environ[key]
    import compare
    args.paths = ('fast',)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        if args.blind:
            import blind
            import hashlib
            blind.generate(path/'frames.bin')
            with (path/'frames.bin').open('rb') as frames:
                assert hashlib.sha256(frames.read()).hexdigest() == (
                    '147744cb18ad437894cb71dab96efbdbe4da2fa8676617a7a4894dda596cd754')
            masks, names = None, blind.NAMES
        else:
            masks, names = generate(path/'frames.bin'), NAMES
        compare.build(path, dimensions=(W,H,F,N), shader=Path(__file__).with_name('tone.comp').resolve(),
                      filters=('tone','alternate'))
        compare.simulate(path, args, filters=('tone',), references=('real','ext'))
        report(path, masks, args.strict, names)


if __name__ == '__main__':
    main()
