#!/usr/bin/env python3
"""Strict SDR match. CPU model of Grid/Cells/Apply and a cost comparison with cf584ad.

Run python -I -B arastirma/renk/seviye-esleme/cost216.py. NumPy only. No shader or
hardware timings. The counts compare match-only paths at identical extents. With
other guards enabled the final pass uses a separate FP16 target and its own resources.
"""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import gpu_ref as ref  # noqa: E402


def check(ok, label):
    if not ok:
        raise AssertionError(label)


def check_source():
    shader = (ROOT / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h').read_text(encoding='utf-8-sig')
    src = ''.join(shader.split())
    for part in (
        'floatCodes(){return(flags&32)?1023.:255.;}',
        'for(uintn=128;n>0;n>>=1)',
        'gmLo[t]=min(gmLo[t],gmLo[t+n]);gmHi[t]=max(gmHi[t],gmHi[t+n]);',
        'uint2p=g.xy*32+gt.xy+uint2(i,j)*16;',
        'if(all(p<uint2(w,h)))',
        'int3d=int3(round(saturate(f.rgb)*Codes()))-int3(round(saturate(a)*Codes()));',
        'if((flags&8192)&&f.a<.5)d=0;',
        'matchGrid[uint2(g.x*6+k,g.y)]=gmLo[0][k];',
        'matchGrid[uint2(g.x*6+3+k,g.y)]=gmHi[0][k];',
        'for(uinttile=t;tile<nx*ny;tile+=256)',
        'intdelta=max(0,gmLo[0][t])+min(0,gmHi[0][t]);',
        'matchGrid[uint2(t,ny)]=round(float(delta)*(pad1/1024.));',
        'c->SetPipelineState(matchCells.Get());c->Dispatch(1,1,1);',
        'float3fixedCodes=(round(saturate(src.rgb)*Codes())+shift)/Codes();',
        'output[id.xy]=float4(shift==0?src.rgb:fixedCodes,src.a);',
    ):
        check(part in src, 'review changed guard: ' + part)
    apply = src.split('[numthreads(8,8,1)]voidMatchApply(', 1)[1]
    stage = 'if(lane<3)matchCache[lane]=matchGrid[uint2(lane,(h+31)/32)];'
    check(apply.index(stage) < apply.index('GroupMemoryBarrierWithGroupSync()') < apply.index('return;'),
          'partial Apply groups must provide three values before returning')


def merge(lo, hi):
    """MergeRanges, in place. Each row holds 256 lanes of int3."""
    for n in (128, 64, 32, 16, 8, 4, 2, 1):
        np.minimum(lo[:, :n], lo[:, n:2*n], out=lo[:, :n])
        np.maximum(hi[:, :n], hi[:, n:2*n], out=hi[:, :n])
    return lo[:, 0], hi[:, 0]


def extrema(delta):
    """Model quadrant loading, the R32 tile packing and one strided reduction group."""
    h, w, _ = delta.shape
    nx, ny = (w+31)//32, (h+31)//32
    # Each lane reads offsets (0,0), (16,0), (0,16) and (16,16).
    padded = np.pad(delta, ((0, -h % 32), (0, -w % 32), (0, 0)), constant_values=1024)
    lanes = padded.reshape(ny, 2, 16, nx, 2, 16, 3).transpose(0, 3, 1, 4, 2, 5, 6)
    lanes = lanes.reshape(nx*ny, 4, 256, 3)
    lo = lanes.min(1)
    lanes[lanes == 1024] = -1024
    hi = lanes.max(1)
    lower, upper = merge(lo, hi)
    grid = np.full((ny+1, nx*6), np.nan, dtype=np.float32)
    grid[:ny].reshape(-1, 6)[:, :3] = lower
    grid[:ny].reshape(-1, 6)[:, 3:] = upper
    # Each lane accumulates tile indices t, t+256, ... without reading the output row.
    lo = np.full((1, 256, 3), 1024, dtype=np.int16)
    hi = -lo
    for start in range(0, nx*ny, 256):
        tile = np.arange(start, min(start+256, nx*ny))
        values = grid[(tile//nx)[:, None], (tile % nx)[:, None]*6 + np.arange(6)].astype(np.int16)
        lo[0, :len(tile)] = np.minimum(lo[0, :len(tile)], values[:, :3])
        hi[0, :len(tile)] = np.maximum(hi[0, :len(tile)], values[:, 3:])
    lower, upper = merge(lo, hi)
    return lower[0], upper[0]


def translation(lo, hi, power):
    amount = np.maximum(lo, 0) + np.minimum(hi, 0)
    return np.rint(amount.astype(np.float32) * (np.float32(power) / 1024)).astype(np.int16)


def apply(src, shift, limit):
    fixed = (np.rint(np.clip(src, 0, 1)*limit) + shift) / limit
    return np.where(shift == 0, src, fixed).astype(np.float16)


def check_levels(limit):
    # Independent exact integer oracle for HLSL round-to-nearest-even, including negative ties.
    delta = np.arange(-limit, limit + 1, dtype=np.int32)[:, None]
    power = np.arange(1025, dtype=np.int32)[None, :]
    whole, remainder = np.divmod(np.abs(delta) * power, 1024)
    up = (remainder > 512) | ((remainder == 512) & ((whole & 1) == 1))
    step = translation(delta, delta, power)
    check(np.array_equal(step, np.sign(delta) * (whole + up)), 'rounding, including midpoints')
    check(np.all((step >= np.minimum(delta, 0)) & (step <= np.maximum(delta, 0))), 'direction/overshoot')
    # Every normalized code must survive the FP16 intermediate, including truncation toward zero.
    codes = np.arange(limit+1, dtype=np.int16)
    normalized = codes.astype(np.float32) / limit
    nearest = normalized.astype(np.float16)
    trunc = np.where(nearest.astype(np.float32) > normalized, np.nextafter(nearest, np.float16(0)), nearest)
    for stored in (nearest, trunc):
        check(np.array_equal(np.rint(stored.astype(np.float32) * limit), codes), 'FP16 code round-trip')
    # All non-negative FP16 values through one. A zero shift must preserve fractional
    # source codes, including the exact midpoint. Test both nonzero directions too.
    raw = np.arange(0x3c01, dtype=np.uint16)
    src = raw.view(np.float16).astype(np.float32)
    check(np.array_equal(apply(src, 0, limit).view(np.uint16), raw), 'zero shift changed FP16 bits')
    original = np.rint(src * limit).astype(np.int16)
    for shift in (-1, 1):
        valid = (original + shift >= 0) & (original + shift <= limit)
        rendered = apply(src[valid], shift, limit).astype(np.float32)
        check(np.array_equal(np.rint(rendered * limit), original[valid] + shift), 'fractional input')
    print(f'PASS {limit.bit_length()} bit: {step.size} signed offset/strength pairs, '
          f'{np.count_nonzero(remainder == 512)} ties, {limit+1} FP16 codes')


def check_reduction():
    rng = np.random.default_rng(216)
    for h in range(1, 33):
        for w in range(1, 33):
            d = rng.integers(1, 1024, (h, w, 3), dtype=np.int16)
            d[..., 1] *= -1
            d[0, 0, 2], d[-1, -1, 2] = -1023, 1023
            lo, hi = extrema(d)
            check(np.array_equal(lo, d.min((0, 1))) and np.array_equal(hi, d.max((0, 1))), (w, h))
    print('PASS all 1024 active shapes of a partial or full Grid tile')


def check_frame(h, w, limit, power):
    # Put the tightest bound at the final pixel, even in partial tiles and after the 256th tile.
    rng = np.random.default_rng(h*w + limit)
    a = rng.integers(16, limit-15, (h, w, 3), dtype=np.int16)
    a[0, :2] = [[80, 81, 82], [81, 80, 83]]
    d = rng.integers(6, 16, a.shape, dtype=np.int16)
    d[..., 1] *= -1
    d[-1, -1] = [5, -3, 1]
    f = a + d
    lo, hi = extrema(d)
    check(np.array_equal(lo, d.min((0, 1))) and np.array_equal(hi, d.max((0, 1))), 'frame extrema')
    step = translation(lo, hi, power)
    expected = ref.integer_match(f, a, power/1024)
    out = np.empty_like(a)
    for y in range(0, h, 128):
        rows = slice(y, y+128)
        src = a[rows].astype(np.float32) / limit
        stored = apply(src, step, limit)
        out[rows] = np.rint(stored.astype(np.float32) * limit)
    check(np.array_equal(out, expected), 'full-frame reference')
    check(out.min() >= 0 and out.max() <= limit, 'code range')
    check(np.all((np.minimum(f, a) <= out) & (out <= np.maximum(f, a))), 'between answer and source')
    # A constant offset proves equality of every pairwise signed code difference.
    check(np.all(out - a == step) and np.array_equal(out[0, 1]-out[0, 0], [1, -1, 1]), 'one-code detail')
    if power == 512:
        check(np.array_equal(step, [2, -2, 0]), 'round the offset once, not each pixel')
    if h < 1000:
        d[-1, -1] = [0, 3, 1]
        check(np.array_equal(translation(*extrema(d), 1024), [0, 0, 1]), 'exact and opposite veto')
        # Forced invalid alpha on the late reference inserts zero residual for all components.
        d[-1, -1] = 0
        check(not translation(*extrema(d), 1024).any(), 'invalid late reference')
    print(f'PASS {w}x{h} RGB{limit.bit_length()} {power}/1024: shift={step.tolist()}')


def costs(w, h):
    """Source-level operations for match only. Tiled texture alignment and hardware caches excluded."""
    pixels = w*h
    nx, ny = (w+31)//32, (h+31)//32
    tiles, groups = nx*ny, ((w+7)//8)*((h+7)//8)
    print(f'{w}x{h} match only: cf584ad -> strict (one dispatch per stage in each)')
    # cf584ad Grid reads a 20x20 half-resolution tile. Each entry reads four pixels from both images.
    # Apply used four R32 values per lane. The new three values are shared by the entire 8x8 group.
    for label, before, after in (
        ('Grid image loads', 400*8*tiles, 2*pixels),
        ('Grid shared integer atomics', 8*((w+1)//2)*((h+1)//2), 0),
        ('Cells workgroups', tiles, 1),
        ('Cells R32 reads excluding optional history', 9*64*tiles, 6*tiles),
        ('Apply R32 reads', 256*groups, 3*groups),
        ('Apply image loads', 2*pixels, pixels),
        ('Grid + Apply image loads', 400*8*tiles + 2*pixels, 3*pixels),
        ('Grid + Cells R32 writes', 128*tiles, 6*tiles + 3),
        ('R32 logical texture bytes', 64*nx*2*ny*4, 6*nx*(ny+1)*4),
    ):
        print(f'  {label}: {before} -> {after} ({(after/before-1):.3%})')
    print(f'  Cells max tiles/lane: {(tiles+255)//256}. Grid synchronization points/group: 2 -> 9.')
    print(f'  When stacked after other guards, additional FP16 output alone: {8*pixels} bytes.')


def main():
    check_source()
    check_reduction()
    for limit in (255, 1023):
        check_levels(limit)
        for h, w in ((31, 33), (32, 32), (33, 31), (512, 512), (513, 513)):
            check_frame(h, w, limit, 512)
    for h, w in ((1440, 2560), (2160, 3840)):
        check_frame(h, w, 255, 1024)
        check_frame(h, w, 1023, 512)
        costs(w, h)


if __name__ == '__main__':
    main()
