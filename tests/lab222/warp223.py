"""Development-only D3D12 WARP playback. Run under x64 MSVC with Python and numpy.

python -X utf8 -IB tests/lab222/warp223.py OUTPUT
python -X utf8 -IB tests/lab222/warp223.py OUTPUT --quality
Default tests playback integrity. --quality checks the recorded development scores.
Use the same --warp and --agility options for both commands. A signed run expects
tools/warp222-replay.ps1 and --agility expects tools/warp214-agility.ps1 in CI.
Each original and unrolled program has two independent starts in each mode.
No Silver inference, bundled DXBC, physical GPU or game frames. Experimental
sources live in the temporary build directory and never enter an installer.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from halo223 import BASE, controls, program, score, sha, source, synthetic, ydiff

HERE = Path(__file__).resolve().parent
LAB = BASE / 'tests/lab222'
AMD = BASE / 'OptiScaler/dlssnr/amd'
GUARD = AMD / 'GoruntuKoruma.h'
FIXTURE = BASE / 'tests/goruntu_koruma_warp.cpp'
SEED = 22301
SIGNED_SHA = '8b8b327d7c8afad4b0af38a0720b218194947e861d3bf2853bfb79c45d40377d'
LABELS = ('product', 'A', 'B', 'C', 'D') + tuple(x + '-unroll' for x in 'ABCD')
MODES = ('Surface', 'Apply')


def require(ok, text):
    if not ok:
        raise ValueError(text)


def replace(text, prior, after, n=1):
    require(text.count(prior) == n, 'fixture changed: ' + prior)
    return text.replace(prior, after)


def harness():
    text = FIXTURE.read_text(encoding='utf-8-sig')
    text = replace(text, '#include "../OptiScaler/dlssnr/amd/GoruntuKoruma.h"', '''#include "warp223_diagnostics.h"
#define D3DCompile Replay223::Compile
#include "trial.h"
#undef D3DCompile''')
    # Reuse the W3 debug queue and the established test device. Leave the
    # original pitched uploads, render paths, readback and off check intact.
    begin = text.index('struct Gpu\n{')
    text = text[:begin] + text[text.index('static void Barrier(', begin):]
    begin = text.index('    Gpu g;')
    text = text[:begin] + '    Replay223::Device g;\n    g.Start();\n' + text[text.index('    auto frame = g.Texture', begin):]
    text = replace(text, '        g.queue->ExecuteCommandLists(1, lists);',
                   '        g.Before(i);\n        g.queue->ExecuteCommandLists(1, lists);')
    text = replace(text, 'Check(g.cmd->Close(), "Close");',
                   'const auto closed = g.cmd->Close(); g.Messages(); Check(closed, "Close");', 2)
    text = replace(text, '    std::printf("tamam:', '    g.Finish(frames);\n    std::printf("tamam:')
    text = replace(text, '    double elapsed = 0;', '''    if (argc != 13 || mode != 262152 || !s.sade || !s.halo)
        return 51;
    const bool sr = std::atoi(argv[11]) != 0;
    const bool ten = std::atoi(argv[12]) != 0;
    const auto fmt = ten ? DXGI_FORMAT_R10G10B10A2_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM;
    double elapsed = 0;''')
    text = replace(text, 'g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM)', 'g.Texture(w, h, fmt, D3D12_RESOURCE_FLAG_NONE, D3D12_RESOURCE_STATE_COPY_DEST)', 2)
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
            g.Messages();
            if (!result || result->GetDesc().Format != DXGI_FORMAT_R16G16B16A16_FLOAT ||
                result->GetDesc().Width != w || result->GetDesc().Height != h) return 55;''')
    return replace(text, 'const auto resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;',
                   'const auto resultState = sr ? readState : (readState | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);')


def trial(label):
    text = GUARD.read_text(encoding='utf-8-sig')
    hlsl = source()
    if label == 'product':
        return text, hlsl
    label, _, variant = label.partition('-')
    if label == 'D':
        code = (LAB / 'depth223.hlsli').read_text(encoding='utf-8')
        hlsl = replace(hlsl, 'float3 EdgeLine(', code + '\nfloat3 LegacyEdgeLine(')
    else:
        hlsl = program(label)
    if variant:
        require(variant == 'unroll', 'unknown code generation variant')
        start = hlsl.index('float3 EdgeLine(')
        stop = hlsl.index('\n}', start)
        # Only the active candidate loop changes, never other product programs.
        hlsl = hlsl[:start] + replace(hlsl[start:stop], '[loop] for', '[unroll] for') + hlsl[stop:]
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


def prepare(folder, bits, *, clean=False):
    rows = []
    for i, (key, f, c, u, mask, d) in enumerate(cases(bits)):
        # D alone reads F.a as a synthetic registered guide. Only the product control receives C in place of U.
        foreground = d < 0 if mask.any() else f[..., 0] < .4
        f[..., 3] = np.where(foreground, .25, .75)
        game, _ = pack(f, bits)
        answer, unguarded = pack(c if clean else u, bits)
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


def invoke(cmd, folder, env, log):
    try:
        proc = subprocess.run(cmd, cwd=folder, env=env, timeout=180, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        rc, raw = proc.returncode, proc.stdout
    except subprocess.TimeoutExpired as exc:
        rc, raw = 'timeout', exc.stdout or b''
    output = raw.decode('utf-8', 'replace')
    for path in (folder, BASE, Path.home()):
        output = output.replace(str(path), '<dir>')
    log.update(exit=rc, log=output.splitlines())
    if rc:
        print(output, flush=True)
        raise RuntimeError(f'process exit {rc}')
    return output


def replay(exe, folder, entry, rows, bits, env, log):
    for meta, *_ in rows:
        for name, key in [('giris', 'frame'), ('nr', 'answer')]:
            path = folder / f"{name}-{meta['index']:03d}.rgba"
            require(sha(path.read_bytes()) == meta[key], 'replay input mismatch')
    paths = [folder / f'cikis-{i:03d}.f16' for i in range(len(rows))]
    for path in paths:
        path.unlink(missing_ok=True)
    cmd = [exe, '.', '97', '65', str(len(rows)), '0', '0', '0', '0', '262152', '0',
           str(int(entry == 'Surface')), str(int(bits == 10))]
    dxbc = folder / 'current.dxbc'
    dxbc.unlink(missing_ok=True)
    try:
        output = invoke(cmd, folder, env, log)
    finally:
        log['readbacks'] = sum(p.exists() for p in paths)
        if dxbc.exists():
            log['dxbc'] = sha(dxbc.read_bytes())
    require('dxbc' in log and 'DXBC ' + entry + ' bytes=' in output, 'unexpected program')
    require('WARP verified=' in output and 'checked_frames=29 warnings=0 errors=0' in output, 'missing checks')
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


def drivers(folder, warp, agility):
    env = dict(os.environ)
    dll = (Path(env['GHOST_WARP']) if warp == 'signed' else
           Path(env['WINDIR']) / 'System32/d3d10warp.dll').resolve(strict=True)
    digest = sha(dll.read_bytes())
    require(warp != 'signed' or digest == SIGNED_SHA, 'wrong signed WARP digest')
    env.update(WARP223_EXPECTED=str(dll), WARP223_SIGNED=str(int(warp == 'signed')))
    files = {'d3d10warp.dll': digest}
    if agility:
        library = Path(env['WARP214_AGILITY_DIR']).resolve(strict=True)
        require(env.get('WARP214_REQUIRE_DEBUG') == '1', 'missing required Agility debug setting')
        target = folder / 'D3D12'
        target.mkdir()
        for name in ('D3D12Core.dll', 'd3d12SDKLayers.dll'):
            path = Path(shutil.copyfile(library / name, target / name))
            files[name] = sha(path.read_bytes())
        require(files['D3D12Core.dll'] == sha((BASE / 'external/directx_agility_sdk/lib/D3D12Core.dll').read_bytes()),
                'Agility core mismatch')
    return env, files


def files():
    return {p.name: sha(p.read_bytes()) for p in (
        Path(__file__), GUARD, FIXTURE, LAB / 'halo223.py', LAB / 'edge_vk223.py', LAB / 'side223.hlsli',
        LAB / 'depth223.hlsli', HERE / 'warp223_diagnostics.h', BASE / 'tests/warp214.h')}


def revision():
    return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=BASE, text=True).strip()


def check_quality(report):
    failed = []
    incomplete = []
    for label in LABELS:
        for entry in MODES:
            for bits in (8, 10):
                key = f'{label}-{entry}-{bits}'
                run = report['runs'].get(key, {})
                rows = run.get('cases', [])
                if (run.get('playback') != 'PASS' or len(rows) != 29 or len({x['scene'] for x in rows}) != 29
                        or run['first'] != run['repeat'] or not run['peak'] > .01):
                    incomplete.append(key)
                elif label != 'product' and not all(x['accepted'] == 1 for x in rows):
                    failed.append(key)
    print('Missing or failed playback', incomplete, flush=True)
    print('Development quality failures', failed, flush=True)
    require(len(report['runs']) == len(LABELS) * len(MODES) * 2, 'unexpected WARP matrix')
    return int(bool(incomplete or failed or report['playback'] != 'PASS'))


def differences(a, b, mask):
    # Compare all FP16 bits. Positive and negative zero are distinguishable.
    bits = a.view('<u2') != b.view('<u2')
    rgb, alpha = bits[..., :3].any(axis=-1), bits[..., 3]
    return dict(rgb=int(rgb.sum()), alpha=int(alpha.sum()), outside_rgb=int(rgb[~mask].sum()),
                outside_rgba=int((rgb | alpha)[~mask].sum()))


def round_modes(cpu, bits):
    # For UNORM inputs, reconstitute the exact unsigned code and the two
    # FP16 conversion hypotheses. Neither replaces the existing clean target.
    scale = np.array([(1 << bits)-1]*3 + [255 if bits == 8 else 3], dtype='f')
    unorm = np.rint(cpu.astype('f') * scale) / scale
    nearest = unorm.astype('<f2')
    require(nearest.tobytes() == cpu.tobytes(), 'failed to round-trip UNORM')
    return np.where(nearest > unorm, np.nextafter(nearest, np.float16(0)), nearest)


def clean_rows(work, bits, rows):
    # A different directory for the second input pair. Never replace the
    # raw F/U files used for product and all eight experimental programs.
    work.mkdir()
    clean = prepare(work, bits, clean=True)
    for (meta, u, c, mask, _), (other, answer, target, _, _) in zip(rows, clean, strict=True):
        for key in ('scene', 'index', 'frame', 'target', 'mask'):
            require(meta[key] == other[key], 'mismatched clean pair ' + key)
        require(c.tobytes() == target.tobytes() == answer.tobytes(), 'wrong clean C')
        require(c[..., 3].tobytes() == u[..., 3].tobytes(), 'alpha changed in clean input')
        require(pack(c, bits)[0] == (work / f"nr-{meta['index']:03d}.rgba").read_bytes(), 'clean input code')
        require((other['answer'] != meta['answer']) == bool(mask.any()), 'empty or modified control')
    return clean


def clean_observations(rows, frames, bits):
    result = []
    for (meta, _, cpu, mask, _), clean in zip(rows, frames, strict=True):
        trunc = round_modes(cpu, bits)
        result.append(dict(**meta, output=sha(clean.tobytes()), truncated=sha(trunc.tobytes()),
                           nearest_vs_truncation=differences(cpu, trunc, mask),
                           clean_vs_nearest=differences(clean, cpu, mask),
                           clean_vs_truncation=differences(clean, trunc, mask)))
    return result


def paired_observations(rows, clean, baseline, trial_frames):
    # The product can alter even a clean image. This comparison isolates
    # differences on the same driver. It has no acceptance field or tolerance.
    result = []
    for (meta, _, _, mask, _), cc, b, k in zip(rows, clean, baseline, trial_frames, strict=True):
        if not mask.any():
            require(cc.tobytes() == b.tobytes(), 'identical clean and injected inputs diverged')
        eb, ek = ydiff(b, cc), ydiff(k, cc)
        result.append(dict(index=meta['index'], scene=meta['scene'], clean_output=sha(cc.tobytes()),
                           product_output=sha(b.tobytes()), output=sha(k.tobytes()),
                           B_vs_clean=differences(b, cc, mask), K_vs_clean=differences(k, cc, mask),
                           B_vs_K=differences(b, k, mask),
                           BH=float(np.maximum(0, eb).sum()), BD=float(np.maximum(0, -eb).sum()),
                           KH=float(np.maximum(0, ek).sum()), KD=float(np.maximum(0, -ek).sum()),
                           new_dark=int((ek < np.minimum(0, eb)).sum())))
    return result


def two_starts(item, key, exe, folder, entry, bits, rows, env):
    collected = []
    for start in (1, 2):
        # Each invocation gets its own D3D12 device. A failure never erases the
        # first process's error or prevents the next cold start.
        attempt = dict(start=start)
        item['attempts'].append(attempt)
        try:
            frames = replay(exe, folder, entry, rows, bits, env, attempt)
            attempt['output'] = sha(frames.tobytes())
            collected.append(frames)
        except Exception as error:
            attempt['failure'] = type(error).__name__ + ': ' + str(error)
            print(key, start, attempt['failure'], flush=True)
    require(len(collected) == 2, 'missing or invalid cold start')
    first, second = collected
    require(first.tobytes() == second.tobytes(), 'non-repeatable ' + key)
    a, b = item['attempts']
    require(a['dxbc'] == b['dxbc'], 'different program between cold starts')
    item.update(first=a['output'], repeat=b['output'], off_or_unsupported='identity')
    return first


def run_cell(item, key, exe, folder, entry, bits, rows, env, outputs, label):
    first = two_starts(item, key, exe, folder, entry, bits, rows, env)
    baseline = first if label == 'product' else outputs.get(('product', entry, bits))
    require(baseline is not None, 'missing product comparison')
    result = measure(rows, baseline, first)
    peak = max(r['peak_vs_input' if label == 'product' else 'peak_vs_product']
               for r in result if r['injected_pixels'])
    rejected = [r['scene'] for r in result if r['accepted'] != 1] if label != 'product' else []
    item.update(cases=result, peak=peak, rejected=rejected)
    require(peak > .01, 'no meaningful response ' + key)
    item.update(playback='PASS', quality='REFERENCE' if label == 'product' else 'FAIL' if rejected else 'PASS')
    if label.endswith('-unroll'):
        original = outputs.get((label[0], entry, bits))
        item['pixels_different_from_loop'] = (None if original is None else
            int(np.any(first.view('<u2') != original.view('<u2'), axis=-1).sum()))
    else:
        outputs[label, entry, bits] = first
    print(key, 'peak', peak, 'quality', item['quality'], flush=True)
    return first


def execute(folder, report, record, env, generation=False):
    outputs, data, reference, clean_data = {}, {}, {}, {}
    diag = report['rounding'] = dict(
        note='Diagnostic only. Clean F/C goes through the same product guard as F/U. No acceptance change.',
        controls={}, comparisons={})
    for bits in (8, 10):
        work = folder / str(bits)
        work.mkdir()
        rows = data[bits] = prepare(work, bits)
        clean_data[bits] = clean_rows(folder / f'clean-{bits}', bits, rows)
        if generation:
            inputs = np.stack([x[1] for x in rows])
            require(len(measure(rows, inputs, inputs)) == 29, 'scorer')
            targets = np.stack([x[1] for x in clean_data[bits]])
            require(len(clean_observations(clean_data[bits], targets, bits)) == 29, 'control fixture')
            require(len(paired_observations(rows, targets, inputs, inputs)) == 29, 'paired fixture')
    for label in LABELS:
        exe = folder / f'{label}.exe'
        info = report['builds'][label] = {}
        try:
            text, hlsl = trial(label)
            header = folder / 'trial.h'
            header.write_bytes(text.encode())
            info.update(header=sha(header.read_bytes()), hlsl=sha(hlsl.encode()))
            if generation:
                continue
            cmd = ['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX',
                   '/I'+str(HERE), '/I'+str(AMD), 'warp.cpp', '/Fe:'+exe.name]
            if not report['agility']:
                cmd.insert(1, '/DWARP214_NO_AGILITY')
            invoke(cmd, folder, env, info)
            info['exe'] = sha(exe.read_bytes())
        except Exception as error:
            if generation:
                raise
            info['failure'] = type(error).__name__ + ': ' + str(error)
            print(label, 'build failure', info['failure'], flush=True)
        record()
        # Freeze all four clean controls before the original F/U runs start.
        # The same executable, DXBC, mode, dimensions, F and alpha are required.
        if label == 'product':
            for bits in (8, 10):
                for entry in MODES:
                    key = f'product-{entry}-{bits}'
                    control = diag['controls'][key] = dict(playback='FAIL', attempts=[])
                    try:
                        require('exe' in info and sha(exe.read_bytes()) == info['exe'], 'product build unavailable')
                        control['exe'] = info['exe']
                        clean = two_starts(control, 'clean-' + key, exe, folder / f'clean-{bits}', entry,
                                           bits, clean_data[bits], env)
                        control.update(cases=clean_observations(clean_data[bits], clean, bits), playback='PASS')
                        reference[entry, bits] = clean
                    except Exception as error:
                        control['failure'] = type(error).__name__ + ': ' + str(error)
                        print('clean-' + key, control['failure'], flush=True)
                    record()
        for bits in (8, 10):
            for entry in MODES:
                key = f'{label}-{entry}-{bits}'
                item = report['runs'][key] = dict(playback='FAIL', quality='UNMEASURED', attempts=[])
                try:
                    require('exe' in info, 'build failed')
                    first = run_cell(item, key, exe, folder / str(bits), entry, bits, data[bits], env, outputs, label)
                except Exception as error:
                    item.update(failure=type(error).__name__ + ': ' + str(error), playback='FAIL')
                    print(key, item['failure'], flush=True)
                else:
                    # Keep primary playback, every raw case and all quality verdicts separate.
                    product = f'product-{entry}-{bits}'
                    pair = diag['comparisons'][key] = dict(control=product)
                    try:
                        ctrl = diag['controls'][product]
                        require(ctrl['playback'] == 'PASS', 'clean product unavailable')
                        require(ctrl['exe'] == sha((folder / 'product.exe').read_bytes()), 'different product executable')
                        dxbc = report['runs'][product]['attempts'][0]['dxbc']
                        require(ctrl['attempts'][0]['dxbc'] == dxbc, 'clean and injected product DXBC mismatch')
                        pair['cases'] = paired_observations(data[bits], reference[entry, bits],
                                                            outputs['product', entry, bits], first)
                    except Exception as error:
                        pair['failure'] = type(error).__name__ + ': ' + str(error)
                        print('diagnostic', key, pair['failure'], flush=True)
                record()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--warp', choices=['system', 'signed'], default='system')
    parser.add_argument('--agility', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--quality', action='store_true')
    mode.add_argument('--check-generation', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = args.output / 'warp223.json'
    if args.quality:
        report = json.loads(summary.read_text(encoding='utf-8'))
        require(report['source'] == revision() and report['files'] == files(), 'stale WARP record')
        require(report['driver'] == args.warp and report['agility'] == args.agility, 'wrong WARP runtime')
        return check_quality(report)
    if not args.check_generation:
        require(os.name == 'nt', 'MSVC on Windows required')
    cpp = harness()
    report = dict(seed=SEED, playback='UNMEASURED', driver=args.warp, agility=args.agility,
                  shader='D3DCompile cs_5_0', source=revision(), host=platform.platform(),
                  python=platform.python_version(), numpy=np.__version__, cl=os.environ.get('VCToolsVersion'),
                  harness=sha(cpp.encode()), mode=262152, development_quality='UNMEASURED',
                  inputs='97x65 SDR RGBA8, RGB10A2, synthetic F.a depth for D, FP16 readback',
                  files=files(), builds={}, runs={})
    dest = args.output / 'generation.json' if args.check_generation else summary

    def record():
        pending = dest.with_suffix('.tmp')
        pending.write_text(json.dumps(report, indent=2, default=lambda x: x.item(), allow_nan=False) + '\n',
                           encoding='utf-8')
        pending.replace(dest)

    record()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'warp.cpp').write_bytes(cpp.encode())
        env = dict(os.environ)
        if not args.check_generation:
            env, report['runtime_dlls'] = drivers(folder, args.warp, args.agility)
            record()
        execute(folder, report, record, env, args.check_generation)
    if args.check_generation:
        print('Generated fixture, nine shader variants, two input layouts and scoring verified. WARP not run.')
        record()
        return 0
    failed = [key for key, item in report['runs'].items() if item['playback'] != 'PASS']
    report['playback'] = 'FAIL' if failed else 'PASS'
    report['development_quality'] = 'FAIL' if check_quality(report) else 'PASS'
    diag = report['rounding']
    incomplete = (any(c['playback'] != 'PASS' for c in diag['controls'].values())
                  or any('cases' not in pair for pair in diag['comparisons'].values()))
    diag['complete'] = not (incomplete or failed)
    record()
    return int(bool(failed or incomplete))


if __name__ == '__main__':
    sys.exit(main())
