"""2,00 için sentetik artım deneyi. Ağ, aygıt veya eski çıktı kullanmaz."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parent
SEED = 420071
N = 1024
CASES = ('still', 'light', 'new_surface', 'depth', 'reversal', 'brake',
         'rim', 'two_hops', 'broken_chain', 'missing_mv', 'thin', 'alias', 'flicker')
POLICIES = ('base', 'surface', 'motion', 'chain', 'edge', 'joint')


def digest(x):
    return sha256(x).hexdigest()


def norm(x):
    return np.sqrt(np.sum(x*x, axis=-1))


def peak(x):
    return np.max(np.abs(x), axis=-1)


def band(d, a, b):
    u = np.clip((d-a)/(b-a), 0., 1.)
    return 1.-u*u*(3.-2.*u)


def evaluate(a, policy):
    if policy not in POLICIES:
        raise ValueError(policy)
    f, x, h0, p0, h1, p1, m, old, side, vert, light, peer = a.transpose(1, 0, 2)
    two = ((m[:, 3:4] == 2) & (policy in ('chain', 'joint')))
    h = np.where(two, h1, h0)
    p = np.where(two, p1, p0)
    valid = ((m[:, 2] == 1) & (h[:, 3] == 1) & np.isin(m[:, 3], [1, 2]))
    c = f[:, 3].clip(0, 1)
    required = [h, m, f]
    with np.errstate(invalid='ignore', divide='ignore'):
        if policy in ('surface', 'joint'):
            required += [x, p, light]
            valid &= np.minimum(x[:, 3], p[:, 3]) > 0
            delta = np.where(two, light[:, 1:2], light[:, 0:1])
            photo = peak(x[:, :3]-p[:, :3]-delta)
            depth = np.abs(x[:, 3]-p[:, 3])/np.maximum(x[:, 3], p[:, 3])
            c *= band(photo, 2., 10.) * band(depth, .01, .05)
        if policy in ('motion', 'joint'):
            required += [old, side, vert]
            accel = norm((m[:, :2]-old[:, :2])-old[:, 2:])
            def pair(s):
                return np.minimum(norm(m[:, :2]-s[:, :2]), norm(m[:, :2]-s[:, 2:]))
            c *= band(np.maximum(accel, np.maximum(pair(side), pair(vert))), .5, 2.)
        r = h[:, :3]-f[:, :3]
        if policy in ('edge', 'joint'):
            required += [peer, light]
            budget = 1.+peak(peer[:, :3])
            excess = np.maximum(peak(r)-budget, 0.)
            edge = (light[:, 2]*peer[:, 3]).clip(0, 1)
            c *= budget/(budget+edge*excess)
    for v in required:
        valid &= np.isfinite(v).all(axis=1)
    c = np.where(valid, c, 0.)
    return 2.*f[:, :3]+c[:, None]*np.where(valid[:, None], r, 0.), c


def bank(case, n=N):
    """Two slots of each latent pair. Only a (the twelve vec4s) reaches evaluate."""
    if case not in CASES:
        raise ValueError(case)
    rng = np.random.default_rng(SEED + CASES.index(case))
    def noise(k, width=3):
        return rng.integers(-k, k+1, size=(n, width)).astype('<f4')
    x = 111.+noise(80)
    common = noise(12)
    phase = noise(4)+noise(2)
    local = phase + noise(2)
    if case == 'thin':
        phase += np.where(noise(1) >= 0, 9., -9.).astype('<f4')
    legs = np.stack((common+phase, common-phase))
    fresh = legs.reshape(-1, 3)
    target = legs[::-1].reshape(-1, 3)
    peer = np.stack((-2.*local, 2.*local)).reshape(-1, 3)
    donor = np.stack((noise(21), noise(21))).reshape(-1, 3)
    a = np.zeros((2*n, 12, 4), dtype='<f4')
    f, now, h, p, hh, pp, m, old, side, vert, light, near = a.transpose(1, 0, 2)
    f[:, :3] = fresh
    f[:, 3] = 1.
    now[:, :3] = np.tile(x, (2, 1))
    now[:, 3] = 2.
    h[:, :3] = target+np.tile(noise(2)*.25, (2, 1))
    h[:, 3] = 1.
    p[:] = now
    m[:] = [3., -1., 1., 1.]
    old[:, :2] = m[:, :2]
    near[:, :3] = peer
    near[:, 3] = 1.
    if case in ('new_surface', 'depth', 'reversal', 'rim', 'alias'):
        h[:, :3] = donor
    if case == 'light':
        p[:, :3] -= 18.
        light[:, :2] = 18.
    if case == 'flicker':
        p[:, :3] -= [1., 8., 16.]
        light[:, :2] = 8.
    if case == 'new_surface':
        p[:, :3] += np.tile(noise(24), (2, 1))
    if case == 'depth':
        p[:, 3] = 2.3
    if case == 'reversal':
        old[:, :2] *= -1.
    if case == 'brake':
        m[:, :2] = 0.
        old[:, 2:] = -old[:, :2]
    for cross in (side, vert):
        cross[:] = np.tile(m[:, :2], (1, 2))
    if case in ('rim', 'thin'):
        light[:, 2] = 1.
        side[:, :2] *= -1.
        if case == 'rim':
            side[:, 2:] *= -1.
    if case == 'missing_mv':
        m[:, 2] = 0.
        h[:, :3] = donor
    hh[:] = h
    pp[:] = p
    if case in ('two_hops', 'broken_chain'):
        m[:, 3] = 2.
        h[:, :3] = donor
        p[:, :3] += [6., -2., 4.]
        if case == 'broken_chain':
            hh[:, 3] = 0.
            hh[:, :3] = donor
    return a, fresh+target


def rgb8(x):
    return np.rint((x/255.).clip(0., 1.).astype('<f2').astype('f8')*255.)


def measure(a, target, policy):
    y, c = evaluate(a, policy)
    x = a[:, 1, :3]
    err = y-target
    code = rgb8(x+y)-rgb8(x+target)
    hue = code[:, [0, 2]]-code[:, 1:2]
    def rms(t):
        return float(np.sqrt(np.mean(t.astype('f8')**2)))
    return dict(raw_rms=rms(err), rgb8_mae=float(np.abs(code).mean()),
                rgb8_peak=int(peak(code).max()), opp_rms=rms(hue),
                energy_ratio=rms(y)/rms(target),
                less_than_half=int((2*norm(y) < norm(target)).sum()),
                opposite=int((np.sum(y*target, axis=1) < 0).sum()),
                reject=int((c == 0).sum()), mean_weight=float(c.mean(dtype='f8'))), peak(code)


def experiment():
    evidence = {}
    for case in CASES:
        a, target = bank(case)
        scores = {}
        for policy in POLICIES:
            row, residual = measure(a, target, policy)
            if policy == 'base':
                baseline = residual
            row.update(better=int((residual < baseline).sum()), worse=int((residual > baseline).sum()))
            scores[policy] = row
        evidence[case] = dict(inputs=digest(a.tobytes()), target=digest(target.tobytes()), scores=scores)
    return evidence


def compile_all():
    def run(*args):
        return subprocess.check_output(args, cwd=ROOT, stderr=subprocess.STDOUT, text=True).splitlines()
    builds = dict(glslang=run('glslangValidator', '--version')[0],
                  validator=run('spirv-val', '--version')[0], target='vulkan1.3', spv_sha256={})
    with tempfile.TemporaryDirectory() as work:
        for i, policy in enumerate(POLICIES):
            f = str(Path(work)/'test.spv')
            run('glslangValidator', '-V', '--target-env', builds['target'], f'-DPOLICY={i}', 'gate42.comp', '-o', f)
            run('spirv-val', '--target-env', builds['target'], f)
            builds['spv_sha256'][policy] = digest(Path(f).read_bytes())
    return builds


def record():
    src = ['PLAN.md', 'gate42.py', 'gate42.comp', 'test_gate42.py', 'sources.json']
    return dict(files={f: digest((ROOT/f).read_bytes()) for f in src},
                cases=experiment(), seed=SEED, per_case=2*N, precision='numpy.float32',
                quantization='float16 -> float64 -> rint(255*x)')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--save', action='store_true')
    cli.add_argument('--compile', action='store_true')
    args = cli.parse_args()
    path = ROOT/'results.json'
    doc = record()
    if args.compile:
        doc['builds'] = compile_all()
    if args.save:
        if not args.compile:
            cli.error('--save requires --compile')
        with path.open('x') as out:
            json.dump(doc, out, indent=2, allow_nan=False)
            out.write('\n')
    else:
        expected = json.loads(path.read_text())
        if not args.compile:
            del expected['builds']
        if doc != expected:
            raise ValueError('Kayıt uyuşmadı')
        print('Eşleşti', len(doc['cases']), 'koşul', doc['per_case'], 'girdi/koşul')
