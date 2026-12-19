"""Strict integer matching. D3D12 WARP vs CPU, and cached vs uncached RGBA16F bits.

All display codes, all alpha values and all signed spatial steps must match exactly.
The historical shader is also checked on the unchanged, non-matching route.
The time printed is software rendering on a CPU.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu_ref  # noqa: E402

FRAMES = 4
STEP = (1, 3)   # pixels per frame (y, x)
BASE = '0ec005974e906bce3d1b3566ca3c0e9a44d7ff1f'


def group_addresses():
    # Exact count for every possible partial 16x16 HUD block and every changed-pixel sum.
    y, x = np.indices((16, 16))
    for height in range(1, 17):
        for width in range(1, 17):
            valid = ((x < width) & (y < height)).astype(np.float32).ravel()
            for shift in (128, 64, 32, 16, 8, 4, 2, 1):
                valid[:shift] += valid[shift:2 * shift]
            n = np.float32(width * height)
            changed = np.arange(int(n) + 1, dtype=np.float32)
            assert valid[0] == n and np.array_equal(changed / valid[0], changed / n)
    shader = (AMD / 'GoruntuKoruma.h').read_text(encoding='utf-8-sig')
    apply, scene = shader.split('[numthreads(8,8,1)]void MatchApply(', 1)[1].split('[numthreads(8,8,1)]void Apply(', 1)
    legacy = scene.split(')";', 1)[0]
    assert 'GroupMemoryBarrier' not in legacy and 'matchGrid' not in legacy
    assert 'groupshared float matchCache[3]' in shader
    assert apply.index('if(lane<3)') < apply.index('GroupMemoryBarrierWithGroupSync()') < apply.index('return;')
    print('PASS 256 block shapes with complete and partial HUD pixel counts')
    print('PASS three common signed increments, group barrier before lane exit')


def compile_harness(tmp, prior=False, uncached=False):
    header = AMD / 'GoruntuKoruma.h'
    if prior:
        old = subprocess.check_output(['git', 'show', BASE + ':OptiScaler/dlssnr/amd/GoruntuKoruma.h'], cwd=ROOT)
        assert b'groupshared float4 matchCache' not in old and b'float3 MatchCorrection(' in old
        header = tmp / 'scalar.h'
        header.write_bytes(old)
    if uncached:
        shader = header.read_text(encoding="utf-8-sig")
        i = shader.index('  if(lane<3)matchCache')
        j = shader.index('  if(id.x>=w', i)
        shader = shader[:i] + shader[j:]
        for channel in range(3):
            shader = shader.replace(f'matchCache[{channel}]', f'matchGrid[uint2({channel},(h+31)/32)]')
        header = tmp / 'uncached.h'
        header.write_text(shader, encoding='utf8')
    src = (ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    src = src.replace('../OptiScaler/dlssnr/amd/GoruntuKoruma.h', header.as_posix())
    (tmp / 'run.cpp').write_text(src, encoding='utf-8')
    exe = tmp / ('scalar.exe' if prior else 'uncached.exe' if uncached else 'match.exe')
    subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX', '/I' + str(AMD),
                    'run.cpp', '/Fe:' + str(exe), '/link', 'windowscodecs.lib'], cwd=tmp, check=True,
                   stdout=subprocess.DEVNULL)
    return exe


def box3(x):
    p = np.pad(x, ((1, 1), (1, 1), (0, 0)), mode='edge')
    h, w = x.shape[:2]
    return sum(p[j:j + h, i:i + w] for j in range(3) for i in range(3)) / 9


def canvas(h, w, seed):
    """A scene with a raised black floor (~24 codes), flat and textured areas, colour patches and hard edges."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    base = .5 + .35 * np.sin(5 * x + 2 * y) * np.cos(3 * y - x)
    noise = rng.standard_normal((h // 8 + 2, w // 8 + 2)).astype(np.float32)
    texture = np.kron(noise, np.ones((8, 8), np.float32))[:h, :w]
    texture = box3(texture[..., None])[..., 0] * .05
    lum = np.clip(base + texture * (x > .45), 0, 1)
    lum = np.where((y > .62) & (x < .4), .02 + .01 * np.sin(40 * x), lum)        # a dark flat area
    lum = np.where((y < .25) & (x > .7), .93 - .2 * y, lum)                         # a bright sky-like area
    tint = np.stack([1 + .25 * np.sin(4 * x + 1) * (y < .5), np.ones_like(x * y),
                     1 + .3 * np.cos(3 * y + 2 * x)], -1)
    rgb = np.clip(lum[..., None] * tint, 0, 1)
    rgb[(y > .3) & (y < .34) & (x > .1) & (x < .9)] = [.9, .85, .2]                # a hard bright edge
    return (24 / 255 + (1 - 24 / 255) * rgb).astype(np.float32)


def nr_like(src):
    """Crushed black floor, darker mid tones and highlights, chroma x0.85, sharpened detail (radius 1)."""
    lin = gpu_ref.s2l(src)
    L = gpu_ref.lab(lin)
    code = src @ np.array([.2126, .7152, .0722], np.float32) * 255
    shift = -8 * np.clip(1 - (code - 24) / 10, 0, 1) - 5 * np.clip((code - 40) / 40, 0, 1) * np.clip((200 - code) / 60, 0, 1)
    shift -= 9 * np.clip((code - 190) / 40, 0, 1)
    L[..., 0] += shift / 255 * .6
    L[..., 1:] *= .85
    out = gpu_ref.l2s(np.clip(gpu_ref.unlab(L), 0, 1))
    out = np.clip(out + .5 * (out - box3(out)), 0, 1)
    return out.astype(np.float32)


def sequence(h, w, seed, count=FRAMES):
    big = canvas(h + STEP[0] * count + 8, w + STEP[1] * count + 8, seed)
    pairs = []
    for t in range(count):
        src = big[4 + STEP[0] * t:4 + STEP[0] * t + h, 4 + STEP[1] * t:4 + STEP[1] * t + w]
        f8 = np.rint(src * 255).astype(np.uint8)
        a8 = np.rint(nr_like(f8.astype(np.float32) / 255) * 255).astype(np.uint8)
        pairs.append((f8, a8))
    return pairs


def write_inputs(tmp, pairs):
    h, w = pairs[0][0].shape[:2]
    alpha = np.arange(h, dtype=np.uint8)[:, None] + np.arange(w, dtype=np.uint8)
    for k, (f8, a8) in enumerate(pairs):
        for name, img in (('giris', f8), ('nr', a8)):
            np.dstack([img, alpha]).tofile(tmp / f'{name}-{k:03d}.rgba')


def run_one(exe, tmp, w, h, mode, strength, count, hud):
    for k in range(count):
        (tmp / f'cikis-{k:03d}.f16').unlink(missing_ok=True)
    p = subprocess.run([str(exe), str(tmp), str(w), str(h), str(count), '0', '0', str(hud), '0', str(mode), str(strength)],
                       cwd=tmp, check=True, timeout=900, stdout=subprocess.PIPE)
    for line in p.stdout.decode('ascii', 'replace').splitlines():
        if line.startswith('WARP submit') and w >= 2560:
            print(exe.stem, f'{w}x{h}', strength, line, flush=True)
    events = [line for line in p.stdout.decode('ascii', 'replace').splitlines() if line.startswith('match-')]
    if mode & 131072:
        assert events == [f'match-gap {i} {gap}' for i, gap in enumerate((0, 0, 1, 0, 0, 8, 9, 0))], events
    if mode & 32:
        assert events == [f'match-extent {i} {w-5 if i == 6 else w} {h-3 if i == 6 else h}' for i in range(8)], events
    # The copy at phase 6 writes only the active rectangle. Never check stale padding as if it were an output pixel.
    results = []
    for k in range(count):
        o = np.fromfile(tmp / f'cikis-{k:03d}.f16', '<f2').reshape(h, w, 4)
        if mode & 32 and k == 6:
            o = o[:-3, :-5]
        assert np.isfinite(o).all()
        alpha = np.arange(o.shape[0], dtype=np.uint8)[:, None] + np.arange(o.shape[1], dtype=np.uint8)
        assert np.array_equal(np.rint(o[..., 3].astype(np.float32) * 255), alpha), (w, h, k)
        results.append(o)
    return results


def run(exes, tmp, w, h, mode, strength, count, hud=0):
    # Run the same MSVC harness and inputs against both product headers. Never compare stale row padding.
    before, after = (run_one(exe, tmp, w, h, mode, strength, count, hud) for exe in exes)
    for k, (a, b) in enumerate(zip(before, after, strict=True)):
        assert a.shape == b.shape and np.array_equal(a.view('uint16'), b.view('uint16')), (
            w, h, mode, strength, k, 'FP16 RGBA differs from reference')
    print(f'PASS bitwise RGBA {w}x{h} x{count} mode={mode} match={strength} hud={hud}', flush=True)
    return after


def stripes(f, a, cells, strength):
    # Keep only a strip's worth of per-pixel trilinear indices and temporaries. The global grid was built
    # once for the full frame. A tile of overlap on either side preserves the original sampling coordinates.
    tile = gpu_ref.TILE
    for y in range(0, len(f), 8 * tile):
        end = min(y + 8 * tile, len(f))
        lo, hi = max(0, y - tile), min(len(f), end + tile)
        part = gpu_ref.apply(f[lo:hi], a[lo:hi], cells[lo // tile:(hi + tile - 1) // tile], strength)
        yield slice(y, end), part[y-lo:end-lo]


def exact(pair, output, strength):
    h, w = output.shape[:2]
    f, a = (v[:h, :w] for v in pair)
    actual = np.rint(output[..., :3].astype(np.float32) * 255).astype(np.int32)
    expected = gpu_ref.integer_match(f, a, strength)
    assert np.array_equal(actual, expected), (w, h, strength, np.max(np.abs(actual-expected)))
    step = actual[0, 0] - a[0, 0]
    assert np.all(actual - a == step)
    assert np.all(np.abs(actual-f) <= np.abs(a.astype(np.int32)-f))
    return tuple(int(v) for v in step)


def controlled(w, h, seed, count):
    # Every pixel matters, including a single contrary pixel at the last row and column.
    rng = np.random.default_rng(seed)
    pairs = []
    for i in range(count):
        a = rng.integers(28, 223, (h, w, 3), dtype=np.uint8)
        d = np.array([11, -7, 2], np.int16) * (-1 if i % 2 else 1)
        f = (a+d).astype(np.uint8)
        if i % 4 == 1:
            f[-1,-1,0] = a[-1,-1,0]
        if i % 4 == 2:
            f[-1,-1,1] = a[-1,-1,1] + 1
        if i % 4 == 3:
            f[:] = a
        pairs.append((f, a))
    return pairs


def exercise(exes, tmp, w, h, seed, count):
    pairs = sequence(h, w, seed, count)
    write_inputs(tmp, pairs)
    for strength in (1.0, .5):
        outputs = run(exes, tmp, w, h, 0, strength, count)
        changes = [exact(pair, o, strength) for pair, o in zip(pairs, outputs, strict=True)]
        print(f'PASS mixed {w}x{h}, signed offsets {changes}', flush=True)
        if strength == 1.0:
            alone = outputs
    if h < 2160:
        replaced = run(exes, tmp, w, h, 65536, 1.0, count)
        assert all(a.tobytes() == b.tobytes() for a, b in zip(alone, replaced, strict=True))
        run(exes, tmp, w, h, 8, 1.0, count)
    cases = controlled(w, h, seed, count)
    write_inputs(tmp, cases)
    outputs = run(exes, tmp, w, h, 0, 1., count)
    changes = [exact(pair, o, 1.) for pair, o in zip(cases, outputs, strict=True)]
    assert changes[:2] == [(11, -7, 2), (0, 7, -2)]
    print(f'PASS coherent bias and single-pixel veto {w}x{h} {changes}', flush=True)


def transitions(exes, tmp):
    w, h = 643, 367
    seq = controlled(w, h, 93, 8)
    write_inputs(tmp, seq)
    for mode in (131072 | 16, 32 | 2):
        for k, out in enumerate(run(exes, tmp, w, h, mode, 1., len(seq))):
            # In mode 32 a still neighbourhood could be combined with earlier history. Check
            # the active extent, RGBA equivalence and all unfiltered frames independently.
            if mode != (32 | 2) or k != 1:
                exact(seq[k], out, 1.)
    print('PASS cut, idle, invalidation, resize, 1/8/9 frame gaps and temporal guard')


def main():
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        group_addresses()
        exe = compile_harness(tmp)
        exes = (compile_harness(tmp, uncached=True), exe)
        prior = compile_harness(tmp, prior=True)
        for w, h in ((1, 1), (7, 9), (15, 17), (16, 16), (17, 15), (31, 33), (32, 32), (33, 31), (49, 65)):
            pairs = controlled(w, h, w+h, 4)
            write_inputs(tmp, pairs)
            for pair, out in zip(pairs, run(exes, tmp, w, h, 0, .75, 4), strict=True):
                exact(pair, out, .75)
        write_inputs(tmp, sequence(193, 323, 91, 12))
        run((prior, exe), tmp, 323, 193, 2 | 8 | 16, 0., 12, hud=1)
        run(exes, tmp, 323, 193, 2 | 8 | 16, 1., 12, hud=1)
        transitions(exes, tmp)
        for w, h, seed, count in ((643, 367, 5, FRAMES), (2560, 1440, 7, FRAMES), (3840, 2160, 9, 2)):
            exercise(exes, tmp, w, h, seed, count)
    print('PASS strict tone and colour matching: WARP equals CPU in every displayed code')


if __name__ == '__main__':
    main()
