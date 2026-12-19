"""2.1.16 tone and colour match on D3D12 WARP against its CPU reference (gpu_ref.py). Windows, MSVC, numpy only.

tests/goruntu_koruma_warp.cpp runs GoruntuKoruma.h (the product header) frame by frame on synthetic moving scenes
with an NR-like answer (crushed black floor, darker mid tones and highlights, faded colour, sharpened detail):

- strength 100 % and 50 %, four panning frames at 643x367 and 1440p, two at native 3840x2160: every
  output channel within one FP16 step of gpu_ref.level_match_sequence (the guard writes FP16; WARP's conversion
  truncates, so up to one step is expected, ~0.12/255 near white) and never more than 1/255;
- bitwise identical FP16 RGBA vs 0ec00597 on every active pixel, including partial 8x8 groups;
- the match asked for together with both retired scene steps gives the same bytes as the match alone;
- match-only interruptions of 1, 8 and 9 frames, a cut and invalidation must restart from current statistics;
- eight phases with temporal protection, idle, invalidation and a smaller active extent; finite RGBA, alpha kept.

The time printed is WARP's (software on the CPU), not a GPU measurement.

  python -X utf8 -I -B arastirma/renk/seviye-esleme/warp216.py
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
    # For each D3D12 coordinate, both neighbours (and hence their clamped addresses)
    # are the same across the group. Check x and y independently and all 64 lanes.
    p = np.arange(16384, dtype=np.int32)
    exact = np.floor((p.astype(np.float32) + .5) / 32 - .5).astype(np.int32)
    group = ((p // 8) * 8 - 16) // 32
    assert np.array_equal(exact, group)
    for extent in [*range(1, 66), 367, 643, 1440, 2160, 2560, 3840, 16383, 16384]:
        last = (extent - 1) // 32
        for offset in (0, 1):
            assert np.array_equal(np.clip(exact[:extent] + offset, 0, last),
                                  np.clip(group[:extent] + offset, 0, last))
    assert {(t // 32, (t // 16) % 2, t % 16) for t in range(64)} == {
        (j, i, k) for j in range(2) for i in range(2) for k in range(16)}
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
    apply = shader.split('[numthreads(8,8,1)]void Apply(', 1)[1]
    assert 'groupshared float4 matchCache[64]' in shader
    assert apply.index('StageMatch(') < apply.index('GroupMemoryBarrierWithGroupSync()') < apply.index('return;')
    print('PASS 256 block shapes with complete and partial HUD pixel counts')
    print('PASS 16384 coordinates, edge clamps, 64 unique tile/level pairs and barrier before early return')


def compile_harness(tmp, prior=False):
    header = AMD / 'GoruntuKoruma.h'
    if prior:
        old = subprocess.check_output(['git', 'show', BASE + ':OptiScaler/dlssnr/amd/GoruntuKoruma.h'], cwd=ROOT)
        assert b'groupshared float4 matchCache' not in old and b'float3 MatchCorrection(' in old
        header = tmp / 'scalar.h'
        header.write_bytes(old)
    src = (ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    src = src.replace('../OptiScaler/dlssnr/amd/GoruntuKoruma.h', header.as_posix())
    (tmp / 'run.cpp').write_text(src, encoding='utf-8')
    exe = tmp / ('scalar.exe' if prior else 'match.exe')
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
            w, h, mode, strength, k, 'FP16 RGBA differs from ' + BASE)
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


def compare(pair, output, strength, k, previous):
    h, w = output.shape[:2]
    f, a = (x[:h, :w].astype(np.float32) / 255 for x in pair)
    cells = gpu_ref.cells(gpu_ref.grid(f, a), previous)
    peak, total, worst, movement = 0., 0., 0., 0.
    for region, ref in stripes(f, a, cells, strength):
        d = np.abs(output[region, :, :3].astype(np.float32) - ref)
        # One FP16 step at the reference's magnitude (normal range; 2^-24 below it), plus float slack.
        mag = np.maximum(np.abs(ref), 2.0 ** -14)
        step = 2.0 ** (np.floor(np.log2(mag)) - 10)
        steps = d / (step * 1.01 + 1e-5)
        assert steps.max() <= 1 and d.max() * 255 <= 1.0, (w, h, strength, k, region, steps.max(), d.max())
        peak, worst = max(peak, d.max()), max(worst, steps.max())
        total += d.sum(dtype=np.float64)
        movement += np.abs(ref - a[region]).sum(dtype=np.float64)
    moved = movement * 255 / (h * w * 3)
    print(f'MATCH {w}x{h} strength {strength:.2f} frame {k}: max {peak * 255:.4f} mean '
          f'{total * 255 / (h * w * 3):.5f} codes, at most {worst:.3f} FP16 steps; '
          f'the match moved NR by {moved:.3f} codes on average', flush=True)
    assert moved > .5 * strength, moved
    return cells


def transitions(exe, tmp, pairs):
    # Opposite NR shifts on adjacent frames expose stale statistics after a reset. Continuous frames
    # must still blend their statistics. Input is the same allocation throughout, even during a resize.
    seq = [(f, np.clip(a.astype(np.int16) + (12 if i % 2 else 0), 0, 255).astype(np.uint8))
           for i, (f, a) in enumerate(pairs * 2)]
    h, w = seq[0][0].shape[:2]
    write_inputs(tmp, seq)
    previous = None
    for k, out in enumerate(run(exe, tmp, w, h, 131072 | 16, 1., len(seq))):
        # 2/5/6: 1/8/9 frames with all guards off. 3: scene cut. 7: explicit Invalidate().
        previous = compare(seq[k], out, 1., k, previous if k in (1, 4) else None)
    for k, out in enumerate(run(exe, tmp, w, h, 32 | 2, 1., len(seq))):
        # First frame, invalidations, idle, resize and return from nine idle calls all discard
        # temporal history. Phase 5 turns temporal off but keeps the preceding frame's match cells.
        if k != 1:
            previous = compare(seq[k], out, 1., k, previous if k == 5 else None)
    print('PASS: uninterrupted history, match off for 1/8/9 frames, cut, invalidation, temporal, resize and return')


def exercise(exe, tmp, w, h, seed, count):
    pairs = sequence(h, w, seed, count)
    write_inputs(tmp, pairs)
    for strength in (1.0, .5):
        outputs = run(exe, tmp, w, h, 0, strength, count)
        previous = None
        for k, out in enumerate(outputs):
            previous = compare(pairs[k], out, strength, k, previous)
        if strength == 1.0:
            alone = outputs
    if h < 2160:
        replaced = run(exe, tmp, w, h, 65536, 1.0, count)
        assert all(a.tobytes() == b.tobytes() for a, b in zip(alone, replaced, strict=True))
        run(exe, tmp, w, h, 8, 1.0, count)
        print(f'PASS {w}x{h}: retired scene steps have no effect; finite halo output, alpha kept', flush=True)
    if w == 643:
        transitions(exe, tmp, pairs)


def main():
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        group_addresses()
        exe = (compile_harness(tmp, True), compile_harness(tmp))
        for w, h in ((1, 1), (7, 9), (15, 17), (16, 16), (17, 15), (31, 33), (32, 32), (33, 31), (49, 65)):
            write_inputs(tmp, sequence(h, w, w + h, 2))
            run(exe, tmp, w, h, 0, .75, 2)
        write_inputs(tmp, sequence(193, 323, 91, 12))
        run(exe, tmp, 323, 193, 2 | 8 | 16, 1., 12, hud=1)
        for w, h, seed, count in ((643, 367, 5, FRAMES), (2560, 1440, 7, FRAMES), (3840, 2160, 9, 2)):
            exercise(exe, tmp, w, h, seed, count)
    print('PASS 2.1.16 tone and colour match: WARP equals the CPU reference')


if __name__ == '__main__':
    main()
