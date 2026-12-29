"""Development-only D3D12 WARP playback. Run under x64 MSVC with Python and numpy.

python -X utf8 -IB tests/lab222/warp223.py OUTPUT
python -X utf8 -IB tests/lab222/warp223.py OUTPUT --quality
Default tests playback integrity. --quality checks the recorded development scores.
No Silver inference, bundled DXBC, physical GPU or game frames. Experimental
sources live in the temporary build directory and never enter an installer.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from halo223 import BASE, controls, program, score, sha, source, synthetic

LAB = BASE / 'tests/lab222'
AMD = BASE / 'OptiScaler/dlssnr/amd'
GUARD = AMD / 'GoruntuKoruma.h'
FIXTURE = BASE / 'tests/goruntu_koruma_warp.cpp'
SEED = 22301
LABELS = ('product', 'A', 'B', 'C', 'D')
MODES = ('Surface', 'Apply')


def require(ok, text):
    if not ok:
        raise ValueError(text)


def replace(text, prior, after, n=1):
    require(text.count(prior) == n, 'fixture changed: ' + prior)
    return text.replace(prior, after)


def harness():
    text = FIXTURE.read_text(encoding='utf-8-sig')
    text = replace(text, '../OptiScaler/dlssnr/amd/GoruntuKoruma.h', 'trial.h')
    text = replace(text, '    double elapsed = 0;', '''    if (argc != 13 || mode != 262152 || !s.sade || !s.halo)
        return 51;
    const bool sr = std::atoi(argv[11]) != 0;
    const bool ten = std::atoi(argv[12]) != 0;
    const auto fmt = ten ? DXGI_FORMAT_R10G10B10A2_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM;
    double elapsed = 0;''')
    text = replace(text, 'g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM)', 'g.Texture(w, h, fmt)', 2)
    text = replace(text, '''            result = guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), activeW, activeH, s,
                                  i == 0 || ((mode & 16) && i == 3), false);''', '''            if (sr) {
                AmdPreSr::Frame input{};
                input.width = activeW;
                input.height = activeH;
                input.colour = frame.Get();
                input.colourState = readState;
                // Unknown encoding, and RGB10 without explicit SDR, must bypass the guard.
                if (guard.RecordSurface(g.cmd.Get(), input, answer.Get(), 3u, true) != answer.Get())
                    return 52;
                if (ten && guard.RecordSurface(g.cmd.Get(), input, answer.Get(), 0u, true) != answer.Get())
                    return 53;
                result = guard.RecordSurface(g.cmd.Get(), input, answer.Get(), 1u, s.sade);
            } else {
                AmdPreSr::GoruntuKoruma::Settings disabled{};
                if (guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), activeW, activeH, disabled, false, ten)
                    != answer.Get()) return 54;
                result = guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), activeW, activeH, s, i == 0, ten);
            }
            if (!result || result->GetDesc().Format != DXGI_FORMAT_R16G16B16A16_FLOAT ||
                result->GetDesc().Width != w || result->GetDesc().Height != h) return 55;''')
    return replace(text, 'const auto resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;',
                   'const auto resultState = sr ? readState : (readState | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);')


def trial(label):
    text = GUARD.read_text(encoding='utf-8-sig')
    hlsl = source()
    if label == 'product':
        return text, hlsl
    if label == 'D':
        code = (LAB / 'depth223.hlsli').read_text(encoding='utf-8')
        hlsl = replace(hlsl, 'float3 EdgeLine(', code + '\nfloat3 LegacyEdgeLine(')
    else:
        hlsl = program(label)
    # Preserve the exact shader text in adjacent short MSVC raw literals.
    require(')"' not in hlsl and hlsl.isascii(), 'raw HLSL delimiter or encoding')
    chunks = [hlsl[i:i+8000] for i in range(0, len(hlsl), 8000)]
    raw = '\n    '.join('R"(' + chunk + ')"' for chunk in chunks)
    require(''.join(re.findall(r'R"\((.*?)\)"', raw, re.S)) == hlsl, 'shader reconstruction')
    start = text.index('R"(', text.index('inline constexpr char GoruntuKorumaShader[] ='))
    end = text.index(')";', start) + 2
    return text[:start] + raw + text[end:], hlsl


def pack(a, bits):
    high = (1 << bits) - 1
    scale = np.array([high]*3 + [255 if bits == 8 else 3], dtype='f')
    raw = np.rint(a * scale).astype('<u4')
    require((raw <= scale).all(), 'invalid SDR')
    decoded = (raw.astype('f') / scale).astype('<f2')
    if bits == 8:
        pixels = raw.astype('u1')
    else:
        pixels = np.bitwise_or.reduce(raw << np.array([0, 10, 20, 30], '<u4'), axis=-1).astype('<u4')
    return pixels.tobytes(), decoded


def cases(bits):
    for shape in ('straight', 'slope', 'curve'):
        for width in (1, 4, 8, 16):
            for side in (0, 1):
                yield f'{shape}-{width}-{side}', *synthetic(SEED, f'sdr{bits}', shape, width, side, 0,
                                                            int(width != 1), 0, int(width != 1))
    for sample in controls(SEED):
        if sample[0] in ('rim', 'neon', 'wire', 'menu', 'emissive-edit'):
            yield sample


def prepare(folder, bits):
    rows = []
    for i, (key, f, c, u, mask, d) in enumerate(cases(bits)):
        # D alone reads F.a as a synthetic registered guide. No mask or target sent to WARP.
        foreground = d < 0 if mask.any() else f[..., 0] < .4
        f[..., 3] = np.where(foreground, .25, .75)
        game, _ = pack(f, bits)
        answer, unguarded = pack(u, bits)
        target = pack(c, bits)[1]
        require(np.array_equal(unguarded[~mask], target[~mask]), 'inconsistent fixture')
        for name, data in [('giris', game), ('nr', answer)]:
            require(len(data) == 97 * 65 * 4, 'input size')
            (folder / f'{name}-{i:03d}.rgba').write_bytes(data)
        info = dict(scene=key, index=i, frame=sha(game), answer=sha(answer), target=sha(target.tobytes()),
                    mask=sha(mask.tobytes()), injected_pixels=int(mask.sum()))
        rows.append((info, unguarded, target, mask, d))
    require(len(rows) == 29, 'missing cases')
    return rows


def replay(exe, folder, entry, rows, bits):
    paths = [folder / f'cikis-{i:03d}.f16' for i in range(len(rows))]
    for path in paths:
        path.unlink(missing_ok=True)
    cmd = [exe, '.', '97', '65', str(len(rows)), '0', '0', '0', '0', '262152', '0',
           str(int(entry == 'Surface')), str(int(bits == 10))]
    subprocess.run(cmd, cwd=folder, check=True, timeout=180)
    frames = np.stack([np.fromfile(p, '<f2').reshape(65, 97, 4) for p in paths])
    require(np.isfinite(frames).all(), 'non-finite output')
    expected = np.stack([row[1] for row in rows])
    scale = 255 if bits == 8 else 3
    # UNORM source code equality and bit equality to the product FP16 alpha are both required.
    require(np.array_equal(np.rint(frames[..., 3].astype('f') * scale),
                           np.rint(expected[..., 3].astype('f') * scale)), 'UNORM alpha changed')
    return frames


def measure(rows, baseline, frames):
    require(np.array_equal(frames[..., 3].view('<u2'), baseline[..., 3].view('<u2')), 'FP16 alpha changed')
    metrics = []
    for (meta, u, c, mask, d), b, k in zip(rows, baseline, frames, strict=True):
        # Production development scoring, including spill and every control. Compare at output precision.
        r = score(c.astype('f'), u.astype('f'), b.astype('f'), k.astype('f'), mask, d)
        r.update(meta, output=sha(k.tobytes()), changed=int(np.any(b != k, axis=-1).sum()),
                 peak_vs_product=float(np.max(np.abs(k.astype('f') - b.astype('f')))),
                 peak_vs_input=float(np.max(np.abs(k.astype('f') - u.astype('f')))))
        metrics.append(r)
    return metrics


def check_quality(report):
    expected = {f'{label}-{entry}-{bits}' for label in LABELS for entry in MODES for bits in (8, 10)}
    require(report['playback'] == 'PASS' and set(report['runs']) == expected, 'incomplete WARP run')
    failed = []
    for key in sorted(expected):
        rows = report['runs'][key]['cases']
        require(len(rows) == len({x['scene'] for x in rows}) == 29, 'missing frames')
        if not key.startswith('product') and not all(x['accepted'] for x in rows):
            failed.append(key)
    print('Development quality failures', failed, flush=True)
    return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--quality', action='store_true')
    mode.add_argument('--check-generation', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = args.output / 'warp223.json'
    if args.quality:
        return check_quality(json.loads(summary.read_text(encoding='utf-8')))
    if not args.check_generation:
        require(os.name == 'nt', 'MSVC on Windows required')
    cpp = harness()
    report = dict(seed=SEED, playback='UNMEASURED', driver='D3D12 system WARP', shader='D3DCompile cs_5_0',
                  source=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=BASE, text=True).strip(),
                  host=platform.platform(), python=platform.python_version(), numpy=np.__version__,
                  cl=os.environ.get('VCToolsVersion'), harness=sha(cpp.encode()), mode=262152,
                  inputs='97x65 SDR RGBA8, RGB10A2, synthetic F.a depth for D, FP16 readback',
                  files={p.name: sha(p.read_bytes()) for p in (Path(__file__), GUARD, FIXTURE, LAB / 'halo223.py',
                         LAB / 'edge_vk223.py', LAB / 'side223.hlsli', LAB / 'depth223.hlsli')},
                  builds={}, runs={})
    dest = args.output / 'generation.json' if args.check_generation else summary
    def record():
        dest.write_text(json.dumps(report, indent=2, default=lambda x: x.item(), allow_nan=False) + '\n',
                        encoding='utf-8')
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'warp.cpp').write_bytes(cpp.encode())
        baseline = {}
        for label in LABELS:
            text, hlsl = trial(label)
            header = folder / 'trial.h'
            header.write_bytes(text.encode())
            info = dict(header=sha(header.read_bytes()), hlsl=sha(hlsl.encode()))
            report['builds'][label] = info
            record()
            if not args.check_generation:
                exe = folder / f'{label}.exe'
                subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX',
                                '/I'+str(AMD), 'warp.cpp', '/Fe:'+exe.name], cwd=folder, check=True, timeout=180)
                info['exe'] = sha(exe.read_bytes())
            for bits in (8, 10):
                rows = prepare(folder, bits)
                if args.check_generation:
                    inputs = np.stack([x[1] for x in rows])
                    require(len(measure(rows, inputs, inputs)) == 29, 'scorer')
                    continue
                for entry in MODES:
                    key = f'{label}-{entry}-{bits}'
                    first = replay(exe, folder, entry, rows, bits)
                    second = replay(exe, folder, entry, rows, bits)
                    require(first.tobytes() == second.tobytes(), 'non-repeatable ' + key)
                    if label == 'product':
                        baseline[entry, bits] = first
                    result = measure(rows, baseline[entry, bits], first)
                    peak = max(r['peak_vs_input' if label == 'product' else 'peak_vs_product']
                               for r in result if r['injected_pixels'])
                    bad = [r['scene'] for r in result if not r['accepted']]
                    report['runs'][key] = dict(cases=result, first=sha(first.tobytes()), repeat=sha(second.tobytes()),
                                               off_or_unsupported='identity', peak=peak,
                                               quality='REFERENCE' if label == 'product' else 'FAIL' if bad else 'PASS',
                                               rejected=bad if label != 'product' else [])
                    record()
                    print(key, 'peak', peak, 'quality', report['runs'][key]['quality'], flush=True)
                    require(peak > .01, 'no meaningful response ' + key)
    if args.check_generation:
        print('Generated fixture, five shaders, two input layouts and scoring verified. WARP not run.')
        return 0
    report['playback'] = 'PASS'
    report['development_quality'] = 'FAIL' if check_quality(report) else 'PASS'
    record()
    return 0


if __name__ == '__main__':
    sys.exit(main())
