"""Seçilmiş tek yöntemi sabit JPEG panellerinde, iki yuvada yeniden çalıştır."""
import argparse
import importlib
import json
from pathlib import Path
import tempfile
from types import FunctionType

import echostill26 as e
from echostill26 import D, w, vk, s, np, sha, read


OUT = D/'evidence/still27.json'
METHOD = 'evidence/lantern27_method.json'
SELECTION = 'evidence/selection27.json'
ECHO = 'evidence/echostill26.json'
PINS = {SELECTION: 'b8838edba9490bdf2e90be9b4dee3063a082389e2feba373ce0b8ff803689c2f',
        ECHO: '7c6229751240ee53bcdc3e13b8a2da9c64f9988934931cd1e1afcf739c991ea7',
        'evidence/blind26_method.json': 'b9baf236c1c36afa062e877d81bd48afe112b91d259bc05c5b4110319120cad4',
        'test_echostill26.py': '8cb24c1b16d1173730d9d6a33fca2f4a22684da7a001d533347886f8d349f0ac'}
FAMILIES = {
    'crest26': (('pike', 'crest', 'filament'), '61d3e4e3837840cf8c3bbce90b8fb0c12b560376b14a312f0c3d5ae309dda051'),
    'ridge26': (('keel', 'ridge', 'spoke'), 'bedd365913cfdcc5d9d7de000b09c55200c68727fb6d0ce3f8236be13d9a404a'),
    'finite26': (('slope', 'secant', 'tangent'), '7ed0c9268f2231eb260042bf0db4f2863e65d1f99f3d0755bc63a27b86b57865'),
    'structure26': (('origin', 'contour', 'orbit'), '979699d3348c4edc4a7efd0f37213d1f94a941c5580d59737e52c3ae0f97a900'),
}
FAMILY = {name: key for key, (names, _) in FAMILIES.items() for name in names}
N = 32*108**2
STATE = dict(grouped=True, strength=3., gap=0., age=0., change=0., valid=True, slots=2, network_calls=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def file_sha(key):
    return sha((D/key).read_bytes())


def choice(selection, methods):
    name = selection['name']
    ranks = selection['rank']
    require(set(ranks) == set(FAMILY) and all(len(t) == 4 for t in ranks.values()), 'Eksik seçim dizisi')
    require(name == min(ranks, key=ranks.get), 'Sıralama ve yöntem farklı')
    require(methods[:-1] == read('evidence/blind26_method.json') and methods[-1]['name'] == name,
            'Kontroller veya son yöntem değişti')
    return name, FAMILY[name]


def identity():
    """Kayıt denetiminde özgün çalışma dizinleri veya sürücü gerekmez."""
    if not __debug__:
        raise RuntimeError('Denetimler açık olmalı')
    for path, pin in PINS.items():
        require(file_sha(path) == pin, path)
    selection, methods = read(SELECTION), read(METHOD)
    require(selection['manifest'] == file_sha(METHOD), 'Yöntem listesi özeti')
    name, family = choice(selection, methods)
    key = 'evidence/'+family+'stats.json'
    require(file_sha(key) == FAMILIES[family][1], key)
    stats = read(key)
    prior = read(ECHO)
    pins = dict(PINS)
    for source in (prior['sources'], stats['sources'], stats['capture']['sources'], selection['sources']):
        for k, v in source.items():
            require(pins.setdefault(k, v) == v, 'Çakışan özet '+k)
    for k in (SELECTION, METHOD, key, 'still27.py', 'test_still27.py', 'lanternrun27.py'):
        pins[k] = file_sha(k)
    jpg = {k: v for k, v in read('../koruma/pins.json').items() if k.endswith('.jpg')}
    require(len(jpg) == 9 and all(pins[k] == v for k, v in jpg.items()), 'JPEG kimliği')
    for k, v in pins.items():
        if k not in jpg and not k.endswith('/v.comp'):
            require(file_sha(k) == v, k)
    generated = stats['capture']['generated']
    row = methods[-1]
    expect = {k: generated[name+'/'+k] for k in e.FULL}
    require(expect == {'v.comp': row['source_sha256'], **row['spv_sha256']}, 'Derleme kimliği')
    require(generated['plum/v.comp'] == pins['plum/v.comp'] == e.SHADERS['plum'], 'Plum kaynağı')
    require(pins['echo/v.comp'] == e.SHADERS['echo'], 'Echo kaynağı')
    pins[name+'/v.comp'] = expect['v.comp']
    return dict(name=name, family=family, method=row, sources=pins, binaries=expect,
                controls=prior['generations'], manifest=selection['manifest'])


def inputs(data):
    """Canlı girdileri üreticiden arşivlenmiş SPV çiftine kadar yeniden bağla."""
    info = identity()
    name, family = info['name'], info['family']
    import lanternrun27 as host
    methods = host.checked_manifest(D/METHOD, info['manifest'])
    original = Path(methods[-2]['directory']).parent
    fixed = original.parent/'fix26'
    require(e.generations(original, fixed) == info['controls'], 'Önceki Echo üretimi')
    require(e.sources(data, fixed) == read(ECHO)['sources'], 'JPEG veya denetim kaynakları')
    row = methods[-1]
    folder = Path(row['directory'])
    require(Path(row['source']).resolve() == (folder/'v.comp').resolve(), 'Kaynak dizini')
    require({k: sha((folder/k).read_bytes()) for k in e.FULL} == info['binaries'], 'Yöntem dosyaları')
    module = importlib.import_module(family)
    capture = read('evidence/'+family+'stats.json')['capture']
    require(tuple(module.NAMES) == ('plum', *FAMILIES[family][0]) and module.sources() == capture['sources'],
            'Üretim girdileri değişti')
    texts = {name: (folder/'v.comp').read_text(), 'plum': Path(methods[2]['source']).read_text()}
    require(sha(texts['plum'].encode()) == e.SHADERS['plum'], 'Plum kontrolü')
    require(module.laws(texts['plum'])[name] == texts[name], 'Seçilen kaynak yeniden üretilemedi')
    trace_source(family, texts[name])
    return info, texts


def trace_source(family, source):
    """Dış kapıları tam metinde denetle. Ayrı işaretleyici aynı önkoşulu sınar."""
    declarations = {'structure26': 'bool goT=false,chart26=false;', 'finite26': 'bool goT=false;',
                    'ridge26': 'bool goT=false,flatR26=false;', 'crest26': 'bool goT=false,flatR26=false;'}
    first = declarations[family]
    extra = family == 'structure26'
    transfer = 'if('+e.TRANSFER+'){'
    wall = 'if (pc.n == 2u && g_new > 0.0) {'
    chart = 'if(!goT && pc.strength_delta==1. && in_group() && v4_gap==0. && !v4_valid){'
    fallback = 'if(!goT && '+('!chart26 && ' if extra else '')+'pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0. &&'
    ordered = (first, transfer, wall, *((chart,) if extra else ()), 'if(goT){', fallback,
               'if (pc.strength_delta > 0.0) { o = v4_picture(b.rgb,first,o); }')
    require(all(source.count(k) == 1 for k in ordered) and source.count(chart) == int(extra) and
            list(map(source.index, ordered)) == sorted(map(source.index, ordered)), 'Aktarım kapıları')
    kernel = vk.orchard.band.joint.extract(source)
    require(sha(kernel.encode()) == read(ECHO)['shader']['plum']['kernel'], 'Gösterim çekirdeği değişti')
    # Sadece eski tanı metin denetimi için bildirimdeki ek yerel bayrakları dışarıda bırak.
    # Çıktı ve işaretleyici çekirdeklerinin girdisi özgün, değiştirilmemiş v4_picture.
    result = e.trace_kernel(source.replace(first, 'bool goT=false;'), kernel)
    require(sha(result.encode()) == read(ECHO)['shader']['trace']['kernel'], 'Tanı çekirdeği değişti')
    return result


def build(tmp, info, texts):
    name = info['name']
    pins = {k: info['sources'][k+'/v.comp'] for k in texts}
    for key, text in texts.items():
        (tmp/key).mkdir()
        (tmp/key/'v.comp').write_text(text)
    compile_pair = FunctionType(w.build.__code__, dict(vars(w), SHADERS=pins))
    exe, kernels = compile_pair(tmp, tmp)
    src, spv = tmp/'trace.comp', tmp/'trace.spv'
    src.write_text(trace_source(info['family'], texts[name]))
    vk.command(['glslangValidator', '-V', '--target-env', 'vulkan1.3', src, '-o', spv])
    vk.command(['spirv-val', '--target-env', 'vulkan1.3', spv])
    kernels['trace'] = dict(kernel=sha(src.read_bytes()), spirv=sha(spv.read_bytes()))
    check_kernels(info, kernels)
    apply = FunctionType(w.apply.__code__, dict(vars(w), SHADERS=pins))
    observe = FunctionType(e.observe.__code__, dict(vars(e), apply=apply))
    return exe, kernels, observe


def check_kernels(info, kernels):
    old = read(ECHO)['shader']
    require(kernels == {'plum': old['plum'], 'trace': old['trace'],
                        info['name']: dict(old['plum'], clean=info['binaries']['v.comp'])},
            'Derlenmiş gösterim veya tanı çekirdeği farklı')


def run(data):
    info, texts = inputs(data)
    name = info['name']
    prior = read('evidence/stills_orchard.json')
    groups = []
    with tempfile.TemporaryDirectory(prefix='still27-') as folder:
        tmp = Path(folder)
        exe, kernels, observe = build(tmp, info, texts)
        for style in s.STYLES:
            x, p, q, n1, n3 = s.st.read(data, style)
            v3 = q+s.st.boost(x, p, q)
            near = .25*sum(s.st.model.star(x))
            for phase in w.PHASES:
                ids = np.arange(128)
                ids = ids[(ids % 16+2*(ids//16)) % 4 == phase]
                old = prior['groups'][style][str(phase)]
                require(old['ids'] == ids.tolist(), 'Bölge sırası')
                a, b, c, one, three, ref, neighbour = [s.sub(z, phase) for z in (x,p,q,n1,n3,v3,near)]
                raw, checks = observe(tmp, exe, (a, b, c))
                cpu = w.orchardmodel.pic(a, b, c)['plum']
                checks[name+'_vs_cpu'] = w.compare(raw[name], cpu)
                checks[name+'_vs_plum'] = w.compare(raw[name], raw['plum'])
                values = dict(V3=ref, cpu_plum=cpu, **{k: y.astype(float) for k, y in raw.items()})
                dark = a @ np.array([.25, .50, .25]) <= .105
                edge = np.max(abs(a-neighbour), -1) >= 5/255.
                full = w.group_metrics(values, one, three, ids, dark, edge)
                for key, ctl in (('V3', 'V3'), ('cpu_plum', 'plum')):
                    require(all(full[key][k] == v for k, v in old['rows'][ctl].items()), 'Denetim ölçüsü')
                stored = w.group_metrics({k: w.byte(v)/255. for k, v in values.items()}, one, three, ids, dark, edge)
                groups.append(dict(style=style, phase=phase, ids=ids.tolist(), checks=checks, raw=full, stored=stored))
                print(name, style, phase, full[name]['N3'], full[name]['N1'], flush=True)
    require((info, texts) == inputs(data), 'Çalıştırma sırasında girdi değişti')
    doc = dict(**info, **STATE, driver=vk.orchard.DEVICE, shader=kernels, groups=groups,
               test={mode: w.aggregate(groups, mode) for mode in ('raw', 'stored')})
    verify(doc)
    return doc


def verify(doc):
    """Gerçek çalıştırmadan bağımsız kayıt ve tüm grup denetimleri."""
    info = identity()
    name = info['name']
    for k, expected in {**info, **STATE, 'driver': vk.orchard.DEVICE}.items():
        require(doc[k] == expected, 'Kimlik veya sabit farklı '+k)
    check_kernels(info, doc['shader'])
    prior = read(ECHO)
    flags = np.zeros((N, 3), dtype='<f4')
    flags[:, 0] = 1.
    expected_slot = dict(samples=N, history=N, transfer=0, unequal=0, nonzero=0, sha256=sha(flags))
    samples = []
    for group, old in zip(doc['groups'], prior['groups'], strict=True):
        tag = group['style']+'/'+str(group['phase'])
        require(all(group[k] == old[k] for k in ('style', 'phase', 'ids')) and len(group['ids']) == 32,
                'Grup kimliği '+tag)
        checks = group['checks']
        require(checks['trace'] == [expected_slot]*2, 'Geçmiş veya aktarım '+tag)
        require(checks['input_sha256'] == old['checks']['input_sha256'] and checks['slots_identical'] and
                checks['slots'] == {k: old['checks']['slots']['plum'] for k in ('plum', name)},
                'İki yuva veya giriş özeti '+tag)
        samples.append(checks[name+'_vs_cpu'])
        require(samples[-1] == old['checks']['echo_vs_cpu'] and checks[name+'_vs_plum'] ==
                dict(channels=N*3, peak=0., over=0, half=0, byte=0), 'Aritmetik '+tag)
        for mode in ('raw', 'stored'):
            values = group[mode]
            require(set(values) == {'V3', 'cpu_plum', 'plum', name}, 'Beklenmeyen yöntem')
            for key, row in values.items():
                require(row == old[mode]['plum' if key == name else key] and row['count'] == N,
                        'Kırpım veya ölçü farklı '+tag+'/'+mode+'/'+key)
                for label, field in (('N1', 'worse_N1'), ('N3', 'worse_ids')):
                    vals = np.array(row['tile_'+label])
                    base = np.array(values['V3']['tile_'+label])
                    require(vals.shape == (32,) and abs(np.sqrt(np.mean(vals**2))-row[label]) < 1.e-10 and
                            np.array(group['ids'])[vals**2 > base**2 + 1.e-9].tolist() == row[field],
                            'Bölge kaybı '+tag)
    require([sum(v[k] for v in samples) for k in ('channels','over','half','byte')] == [10077696,0,938,19] and
            max(v['peak'] for v in samples) == 2.8313078446751128e-05, 'FP32 veya saklama eşliği değişti')
    for mode in ('raw', 'stored'):
        require(w.aggregate(doc['groups'], mode) == doc['test'][mode] and
                doc['test'][mode][name] == prior['test'][mode]['plum'] and
                doc['test'][mode]['V3'] == prior['test'][mode]['V3'], 'Toplu ölçüler '+mode)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--record', action='store_true')
    mode.add_argument('--check-input', action='store_true')
    args = parser.parse_args()
    if args.check_input:
        info, _ = inputs(args.data)
        print('OK', info['name'], info['family'], info['manifest'])
        return
    doc = run(args.data)
    raw = (json.dumps(doc, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if args.record:
        with OUT.open('xb') as f:
            f.write(raw)
    else:
        require(raw == OUT.read_bytes(), 'Sabit kayıtla eşleşmedi')
    print('OK', doc['name'], sha(raw))


if __name__ == '__main__':
    main()
