"""A/B comparison of two RenoDX SPIR-V sets using a shared C++ stage."""
import argparse
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scenes import F, H, W, cuts, fixed_names, stress_names, generate

HERE = Path(__file__).resolve().parent
TESTS = HERE.parent
CORE = TESTS.parent / 'third_party/mochizuki/windows/src/core'
FILTERS = ('sharp', 'soft')


def build(path, fp16=False, *, dimensions=(W, H, F, 2*len(cuts)),
          shader=HERE/'edit.comp', filters=FILTERS):
    width, height, length, clips = dimensions
    # Compile a temporary fixture, preserving the uploader, Vulkan operations,
    # stage, path assertions and readback of fast217. The original file is untouched.
    src = (TESTS / 'fast217.cpp').read_text()
    wrapper = (HERE / 'fixture.in').read_text().split('// ---- run() from fast217.cpp ----')
    body = src[src.index('nr::ColourFrame upload('):src.index('// Do not bless')]
    for old, new in [('target=2.f;', 'target=(mode.method==1 ? mode.strength : 2.f);'),
                     ('facts.fast_passes==2.f', 'facts.fast_passes==(mode.method==1 ? mode.strength : 2.f)')]:
        if body.count(old) != 1:
            raise RuntimeError('Unexpected fast217 fixture at ' + old)
        body = body.replace(old, new)
    if fp16:
        # Only the temporary test program changes colour format and readback.
        body = body.replace('c.bufferRowLength=f.pitch/4;', 'c.bufferRowLength=f.pitch/f.texel;')
        body = body.replace('c.bufferRowLength=colour.pitch/4;', 'c.bufferRowLength=colour.pitch/colour.texel;')
        body = body.replace('init(colour,VK_FORMAT_R8G8B8A8_UNORM);',
                            'init(colour,VK_FORMAT_R16G16B16A16_SFLOAT);cfg.settings.linear_unit_nits=80.f;')
        body = body.replace('rgb.reserve(W*H*3);', 'rgb.reserve(W*H*6);')
        start = body.index('const auto* p=colour.mapped+colour.plane+y*colour.pitch+x*4;')
        end = body.index('rgb.insert(rgb.end(),p,p+3);', start) + len('rgb.insert(rgb.end(),p,p+3);')
        body = body[:start]+"""const auto* p=colour.mapped+colour.plane+y*colour.pitch+x*8;
                _Float16 vals[4];
                std::memcpy(vals,p,8);
                for (auto v:vals) require(std::isfinite(float(v)),"Nonfinite output");
                require(vals[3]==_Float16(1.f),"Alpha changed");
                rgb.insert(rgb.end(),p,p+6);"""+body[end:]
    cpp = (src[:src.index('constexpr unsigned W =')] +
           f'constexpr unsigned W={width}, H={height}, Length={length}, N={2*clips*length};\n' +
           src[src.index('using Image ='):src.index('int left(')] + body.join(wrapper))
    (path / 'fixture.cpp').write_text(('#define HALF_TEST 1\n' if fp16 else '')+cpp)
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++20', '-O2', '-pthread',
                    '-I'+os.getenv('LEMMYLEVNI_VULKAN_HEADERS', '/usr/include'),
                    '-I'+str(TESTS), '-I'+str(CORE), 'fixture.cpp', CORE/'nr_renodx.cpp',
                    '-l:libvulkan.so.1', '-o', 'fixture'], cwd=path, check=True)
    for filt, defines in zip(filters, ([], ['-DSOFT']), strict=True):
        subprocess.run(['glslangValidator', '-V', '--target-env', 'vulkan1.3',
                        *defines, shader, '-o', filt+'.spv'],
                       cwd=path, check=True)


def simulate(path, args, static=False, *, filters=FILTERS, references=('real', 'ext')):
    def run(job):
        tag, filt, mode = job
        directory = args.candidate if tag == 'candidate' else args.previous
        result = subprocess.run([path/'fixture', filt+'.spv', directory.resolve(), mode,
                                 f'{tag}-{filt}-{mode}'], cwd=path, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        if result.returncode or any(x in result.stdout for x in ('VUID-', 'SYNC-HAZARD', 'Validation Error')):
            raise RuntimeError(f'{job}: {result.stdout}')

    groups = {'ref': references, 'baseline': args.paths, 'candidate': args.paths}
    if static:
        groups = {'baseline': ('fast',), 'candidate': ('fast',)}
    jobs = [(tag, f, m+str(n)) for tag, modes in groups.items()
            for m in modes for n in (2, 3) for f in filters]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(run, jobs))
    return groups


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('previous', type=Path)
    p.add_argument('candidate', type=Path)
    p.add_argument('--paths', nargs='+', choices=['fast', 'depth', 'nomv'], default=['fast'])
    p.add_argument('--fp16', action='store_true', help='Use linear RGBA16F input and output')
    p.add_argument('--jobs', type=int, default=2)
    p.add_argument('--strict', action='store_true', help='Require exact candidate equality in revealed areas')
    p.add_argument('--require-quality', action='store_true',
                   help='Reject an increase in mean error against real passes in either suite')
    p.add_argument('--check-static', action='store_true',
                   help='Check that stationary images stay byte-identical to baseline')
    p.add_argument('--strict-frame', action='store_true',
                   help='Require equal outputs on the entire frame after inputs become identical')
    if not __debug__:
        p.error('The fixture requires Python assertions')
    for key in list(os.environ):
        if key.startswith('NR_IL_'):
            del os.environ[key]
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        masks = generate(path/'frames.bin')
        build(path, args.fp16)
        groups = simulate(path, args)
        failures = report(path, groups, masks, args)
        if args.check_static:
            failures.extend(check_static(path, args))
        if failures:
            raise SystemExit('\n'.join(failures))


def check_static(path, args):
    from scenes import X, Y, fixed
    with (path/'frames.bin').open('wb') as file:
        for textures in (False, True):
            for i in range(len(cuts)):
                gradient = np.stack([X//(i+1)+84, Y//(i+1)+87, (X+Y)//(i+1)+55], axis=-1)
                rgb = fixed(i, 6)[0] if textures else gradient
                rgba = np.dstack([rgb, np.full_like(X, 255)]).astype('u1').tobytes()
                motion = np.zeros((H,W,2), '<f2').tobytes()
                depth = np.full((H,W), .7, '<f4').tobytes()
                file.write((rgba+rgba+motion+depth)*F)
    simulate(path, args, static=True)
    failures = []
    for filt in FILTERS:
        for n in ('2','3'):
            def load(tag):
                return np.memmap(path/f'{tag}-{filt}-fast{n}', mode='r', dtype='<f2' if args.fp16 else 'u1',
                                 shape=(2, 2, len(cuts), F, H, W, 3))
            a, b = load('baseline'), load('candidate')
            for i, name in enumerate(('gradient','texture')):
                changed = np.count_nonzero(a[0,i] != b[0,i])
                print('static', name, filt, n, changed)
                if changed or not np.array_equal(a[1,i], b[1,i]):
                    failures.append(f'{name} {filt} {n}: stationary image changed')
    return failures


def report(path, groups, masks, args):
    def read(tag, filt, mode, suite):
        data = np.memmap(path/f'{tag}-{filt}-{mode}', mode='r', dtype='<f2' if args.fp16 else 'u1',
                         shape=(2, 2, len(cuts), F, H, W, 3))
        if args.fp16:
            return data[:, suite].astype(np.float64) * (255./2.5375)
        return data[:, suite].astype(np.int16)

    failures = []
    post = (np.arange(F)[None, :] >= cuts[:, None])
    post[0] = False
    for j, (label, names) in enumerate([('fixed', fixed_names), ('stress', stress_names)]):
        baseline = {}
        mask = masks[j]
        print(f'{label} revealed={mask.sum()*6} post={post.sum()*H*W*6}')
        print('variant mode mean balanced peak changed postPeak postChanged postMean realMAE')
        for tag, modes in groups.items():
            for prefix in modes:
                for n in ('2', '3'):
                    mode = prefix+n
                    errors, quality = [], []
                    for filt in FILTERS:
                        a, b = read(tag, filt, mode, j)
                        assert np.array_equal(a[0], b[0]), 'Identical control changed'
                        assert all(np.any(a[i,t-1] != b[i,t-1]) for i,t in enumerate(cuts) if i)
                        errors.append(np.abs(a-b))
                        ref = read('ref', filt, 'real'+n, j)[0]
                        quality.append(np.abs(a[1:]-ref[1:]).mean())
                    delta = np.concatenate(errors, axis=-1)
                    values = delta[mask]
                    scene = [delta[i][mask[i]].mean() for i in range(1,len(names))]
                    changed = np.count_nonzero(values)
                    print(tag, mode, f'{values.mean():.6f}', f'{np.mean(scene):.6f}', f'{values.max():.5f}',
                          changed, f'{delta[post].max():.5f}', np.count_nonzero(delta[post]),
                          f'{delta[post].mean():.6f}', f'{np.mean(quality):.6f}')
                    if tag == 'ref':
                        assert not delta[post].any(), 'Reference retained earlier colours'
                    if tag == 'candidate' and changed:
                        print('  ' + ' '.join(f'{name}={v:.6f}' for name,v in zip(names[1:],scene) if v))
                        if args.strict:
                            failures.append(f'{label} {mode}: previous colour on exposed surfaces')
                    if tag == 'baseline':
                        baseline[mode] = np.mean(quality)
                    if tag == 'candidate':
                        if args.strict_frame and delta[post].any():
                            failures.append(f'{label} {mode}: previous colour in full frame')
                        if args.require_quality and np.mean(quality) > baseline[mode]:
                            failures.append(f'{label} {mode}: error against real passes increased')
    return failures


if __name__ == '__main__':
    main()
