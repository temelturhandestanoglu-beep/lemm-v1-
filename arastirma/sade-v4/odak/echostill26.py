"""26. seri Echo için yerleşmiş, gruplu v4_picture ve yazılımsal Vulkan tanısı."""
import argparse
import json
import os
from pathlib import Path
import tempfile
from types import FunctionType
import witnessstill25 as w
from witnessstill25 import s, vk, np, read, sha

D = Path(__file__).resolve().parent
OUT = D/'evidence/echostill26.json'
PINS = {**w.PINS,
        'evidence/witnessstill25.json': '19624b3552981dbd5a7d5d95667b8070955dcf901a0180a919664592960f49d8',
        'evidence/local26stats.json': '0efe953f50765cbf7f00636ae68d0e6555711144185788496c962b48d77d479c'}
SHADERS = {'echo': 'f31dc53cc30dec8c40269897ca9ca0b2cf19e3bb385436bb3a6c20c6312aa3a8',
           'plum': w.SHADERS['plum']}
EXTRA = ('echostill26.py', '../koruma/model.py', 'supportmodel.py', 'supportplan.py', 'nullplan.py',
         'bandbasis.py', 'echomodel.py', 'evidence/regiontail.json', 'evidence/supportfit.json',
         'evidence/sensitivity.json', 'evidence/gradweights.json', 'evidence/weights.json')
CURRENT = {'local26.py': 'e3fd7d8282fa049e084f5f7c8a55705a840d1e2ab84d7477b93be034c7244f81',
           'test_local26.py': 'c47f4b11aa075b1b95530b9ca58c429fea3f4feae68de56e3161914d6d5a2755'}
RETIRED = {k: 'evidence/retired26/'+k+'.txt' for k in CURRENT}
FULL = ('v.comp', 'renodx_il_sade.spv', 'renodx_il_sade_ga.spv')
GENERATORS = ('LOCAL26-PLAN.md', 'postmerge25.py', 'reach25.py', 'relay25.py', 'transport25.py')
TRANSFER = 'pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0. && !v4_valid'
HISTORY = 'in_group() && v4_valid && gap<1.'
# Aynı giriş yerleşimi, iki yuva, değişmeyen tamponlar ve sürücü denetimi.
apply = FunctionType(w.apply.__code__, dict(vars(w), SHADERS=SHADERS))


def generations(original, fixed):
    """Eski metinler yürütülmez. Güncel üretimi ve iki tam ikiliyi eski kayda bağla."""
    capture = read('evidence/local26stats.json')['capture']
    historical = {k: sha((D/v).read_bytes()) for k, v in RETIRED.items()}
    current = {k: sha((D/k).read_bytes()) for k in CURRENT}
    assert all(historical[k] == capture['sources'][k] for k in CURRENT)
    assert current == CURRENT and original.resolve() != fixed.resolve()
    for k in ('plum', 'echo'):
        assert sha((original/k/'v.comp').read_bytes()) == sha((fixed/k/'v.comp').read_bytes()) == SHADERS[k]
    expected = {k: capture['generated']['echo/'+k] for k in FULL}
    versions = {key: {k: sha((path/'echo'/k).read_bytes()) for k in FULL}
                for key, path in (('original', original), ('fixed', fixed))}
    assert versions['original'] == versions['fixed'] == expected
    import local26
    generated = local26.laws((fixed/'plum/v.comp').read_text())['echo']
    assert generated.encode() == (fixed/'echo/v.comp').read_bytes()
    return dict(previous=historical, current=current, regenerated=sha(generated.encode()), **versions)


def sources(data, shaders):
    pins = {k: sha((D/k).read_bytes()) for k in (*PINS, *EXTRA)}
    assert all(pins[k] == v for k, v in PINS.items())
    previous = read('evidence/witnessstill25.json')
    current = read('evidence/local26stats.json')
    for k, expected in previous['sources'].items():
        if not k.endswith('/v.comp'):
            pins[k] = sha(((data if k.endswith('.jpg') else D)/k).read_bytes())
            assert pins[k] == expected, k
    assert len([k for k in pins if k.endswith('.jpg')]) == 9
    for k in GENERATORS:
        pins[k] = sha((D/k).read_bytes())
        assert pins[k] == current['sources'][k], k
    for k, key in RETIRED.items():
        pins[key] = sha((D/key).read_bytes())
        assert pins[key] == current['sources'][k] == current['capture']['sources'][k]
        pins[k] = sha((D/k).read_bytes())
        assert pins[k] == CURRENT[k]
    for label, expected in SHADERS.items():
        key = label+'/v.comp'
        pins[key] = sha((shaders/key).read_bytes())
        assert pins[key] == expected == current['capture']['generated'][key]
    return pins


def trace_kernel(source, kernel):
    """Asıl çıktıya dokunmadan ikinci çekirdekte dalı ve katkıyı işaretle."""
    assert source.count('if('+TRANSFER+'){') == 1 and source.count('bool goT=false;') == 1
    assert source.count('if(v4_abs(predicted26-obsT)<=.5/255.)') == 1
    gate = 'if('+HISTORY+'){'
    add = 'd+=vec3((1.-gap)*(((deltaF.r+deltaF.g)+deltaF.b)/3.));'
    done = 'return base+clamp(y,-reach,reach);'
    assert all(kernel.count(k) == 1 for k in (gate, add, done))
    assert 'predicted26' not in kernel and 'if(gap>0.)' in kernel
    # Yalnız dış kapının ön koşulu. Komşu görüntülerini taklit etmiyoruz.
    expr = 'vec3 mark26=vec3(('+TRANSFER+')?2.:0.,0.,0.);\n    '
    mark = 'mark26+=vec3(1.,v4_abs(u),v4_abs(deltaF));\n        '
    return kernel.replace(gate, expr+gate).replace(add, mark+add).replace(done, 'return mark26;')


def build(tmp, shaders):
    exe = tmp/'parity'
    inc = os.environ.get('LEMMYLEVNI_VULKAN_HEADERS', '/usr/include')
    vk.command(['g++', '-std=c++20', '-I', inc, D/'parity.cpp', '-l:libvulkan.so.1', '-o', exe])

    def compile_one(label, kernel):
        src, spv = tmp/(label+'.comp'), tmp/(label+'.spv')
        src.write_text(kernel)
        vk.command(['glslangValidator', '-V', '--target-env', 'vulkan1.3', src, '-o', spv])
        vk.command(['spirv-val', '--target-env', 'vulkan1.3', spv])
        return dict(kernel=sha(src.read_bytes()), spirv=sha(spv.read_bytes()))

    kernels = {}
    for label, pin in SHADERS.items():
        text = (shaders/label/'v.comp').read_text()
        assert sha(text.encode()) == pin
        kernel = vk.orchard.band.joint.extract(text)
        kernels[label] = dict(clean=pin, **compile_one(label, kernel))
        if label == 'echo':
            kernels['trace'] = compile_one('trace', trace_kernel(text, kernel))
    prior = read('evidence/parity_orchard.json')['results']['plum']
    assert all(prior[k] == v for k, v in kernels['plum'].items())
    return exe, kernels


def observe(tmp, exe, inputs):
    result, checks = apply(tmp, exe, inputs)
    rows = w.samples(*inputs)
    assert sha(rows) == checks['input_sha256'] == sha((tmp/'input.bin').read_bytes())
    marks = vk.evaluate(tmp, exe, 'trace', rows)
    flags = marks[..., 0]
    assert np.isin(flags, (0., 1., 2., 3.)).all()
    slot_counts = []
    for flag, stamp in zip(flags, marks, strict=True):
        slot_counts.append(dict(samples=int(flag.size), history=int((flag % 2 == 1).sum()),
                                transfer=int((flag >= 2).sum()), unequal=int((stamp[:, 1] != 0).sum()),
                                nonzero=int((stamp[:, 2] != 0).sum()), sha256=sha(stamp)))
    checks['trace'] = slot_counts
    return result, checks


def run(data, original, shaders):
    if not __debug__:
        raise RuntimeError('Denetimler açık olmalı')
    pins = sources(data, shaders)
    versions = generations(original, shaders)
    prior = read('evidence/stills_orchard.json')
    groups = []
    with tempfile.TemporaryDirectory(prefix='echostill26-') as folder:
        tmp = Path(folder)
        exe, kernels = build(tmp, shaders)
        for style in s.STYLES:
            x, p, q, n1, n3 = s.st.read(data, style)
            v3 = q + s.st.boost(x, p, q)
            near = .25*sum(s.st.model.star(x))
            for phase in w.PHASES:
                ids = np.arange(128)
                ids = ids[(ids % 16+2*(ids//16)) % 4 == phase]
                old = prior['groups'][style][str(phase)]
                assert old['ids'] == ids.tolist()
                a, b, c, one, three, ref, neighbourhood = [
                    s.sub(z, phase) for z in (x, p, q, n1, n3, v3, near)]
                raw, checks = observe(tmp, exe, (a, b, c))
                cpu = w.orchardmodel.pic(a, b, c)['plum']
                checks['echo_vs_cpu'] = w.compare(raw['echo'], cpu)
                checks['echo_vs_plum'] = w.compare(raw['echo'], raw['plum'])
                values = dict(V3=ref, cpu_plum=cpu, **{k: y.astype(float) for k, y in raw.items()})
                dark = a @ np.array([.25, .50, .25]) <= .105
                edge = np.max(abs(a-neighbourhood), -1) >= 5/255.
                full = w.group_metrics(values, one, three, ids, dark, edge)
                for label, control in (('V3', 'V3'), ('cpu_plum', 'plum')):
                    assert all(full[label][k] == v for k, v in old['rows'][control].items())
                stored = w.group_metrics({k: w.byte(y)/255. for k, y in values.items()}, one, three, ids, dark, edge)
                groups.append(dict(style=style, phase=phase, ids=ids.tolist(), checks=checks, raw=full, stored=stored))
                print(style, phase, full['echo']['N3'], checks['echo_vs_cpu'], flush=True)
    assert pins == sources(data, shaders)
    assert versions == generations(original, shaders)
    return dict(sources=pins, generations=versions, shader=kernels, driver=vk.orchard.DEVICE, grouped=True, strength=3.,
                gap=0., age=0., change=0., valid=True, slots=2, network_calls=0, groups=groups,
                test={k: w.aggregate(groups, k) for k in ('raw', 'stored')})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('original', type=Path)
    parser.add_argument('--fixed', type=Path, help='Güncel üretim dizini, varsayılan eski dizinin yanında fix26')
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    doc = run(args.data, args.original, args.fixed or args.original.parent/'fix26')
    raw = (json.dumps(doc, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if args.record:
        with OUT.open('xb') as fp:
            fp.write(raw)
    else:
        assert raw == OUT.read_bytes()
    print('OK', sha(raw))


if __name__ == '__main__':
    main()
