"""İki sayısal izden Echo'nun 16 koşulunu çevrimdışı tekrar hesapla."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

D = Path(__file__).resolve().parent
LIB = D/'engine'/'odak' if (D/'engine'/'odak').is_dir() else D
NAMES = ('V3', 'aspen', 'plum', 'variance', 'bridge', 'witness', 'echo')
NETS = ('base', 'alt')
PINS = {
    'scoreblind26': '794a51338821ac3faad5c30d4621c64d3fa0520cb9a475e516ea4c4a0c9e158e',
    'blind26_capture': '886a106c6409e3dbd30c5f4b4559300ea39a1f240b7385447372e08278718b48',
    'blind26_scene': 'fff8cf98351773dc9f1961510a38cff98df114a1af3718117dded3dab8acaeb0',
    'blind26_method': 'b9baf236c1c36afa062e877d81bd48afe112b91d259bc05c5b4110319120cad4',
}
HEADER = ('case', 'method', 'centres', 'trail', 'temporal_rms', 'chroma_rms', 'rgb_rms',
          'new_rgb_gt1', 'new_colour_gt1', 'new_rgb_any', 'new_colour_any', 'halo_proxy',
          'worst5_colour_delta', 'x', 'y', 'frame', 'age')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, expected):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, 'SHA-256 uyuşmuyor '+str(path))
    return data


def inputs():
    docs = {k: json.loads(checked(D/'evidence'/(k+'.json'), pin)) for k, pin in PINS.items()}
    score, cap, scene, methods = docs.values()
    require(score['record_sha256'] == PINS['blind26_capture'], 'Yakalama özeti')
    require(score['manifest_sha256'] == cap['manifest_sha256'] == PINS['blind26_method'], 'Yöntem özeti')
    require(score['methods'] == cap['methods'] == methods, 'Yöntemler')
    require(tuple(m['name'] for m in methods) == tuple(score['names']) == NAMES, 'Yöntem sırası')
    require(score['files'] == cap['files'] and tuple(cap['files']) == NETS, 'Ham dosya kimlikleri')
    require(score['prepared_sha256'] == cap['prepared_sha256'] and score['host'] == cap['host'], 'Program kimliği')
    require(score['strength'] == 3. and score['frames'] == len(NETS)*len(NAMES)*scene['frames_per_method'] == 2688,
            'Güç veya kare sayısı')
    for m in methods:
        files = {**m['spv_sha256'], 'v.comp': m['source_sha256']}
        for leaf, pin in files.items():
            require(cap['generated']['methods/'+m['name']+'/'+leaf] == pin, 'Yöntem kimliği')
    for name in ('phaseveil.py', 'phaseveilrun.py', 'phaseveilscore.py', 'blind26.py', 'blind26run.py'):
        checked(LIB/name, score['sources'][name])
    s, h = (SimpleNamespace(**runpy.run_path(str(LIB/name))) for name in ('phaseveilscore.py', 'blind26run.py'))
    b = h.B
    require(tuple(scene['order']) == b.CASES and scene['unique_centers'] == 8486, 'Sahne sırası')
    require(tuple(score['records']) == tuple(n+'/'+c for n in NETS for c in b.CASES), 'Ölçüm sırası')
    require(tuple(score['twins']) == NETS, 'İkiz sırası')
    return score, cap, scene, s, h


def small_steps(pixels, jumps):
    """Önce RGB ve iki karşıt rengi oluştur, sonra zaman farkını al."""
    out = {}
    for name, pair in pixels.items():
        colour = pair[0].astype(np.int32)
        paths = {'step': colour, 'colour': colour[..., [0, 2]] - colour[..., 1:2]}
        if name == 'V3':
            reference = {k: (v[1:] == v[:-1]).all(-1) for k, v in paths.items()}
        counts = out[name] = {}
        for key, values in paths.items():
            d = abs(values[1:] - values[:-1]).max(-1)
            stable = reference[key]
            large = (stable & (d > 1)).sum(1).tolist()
            require(large == jumps[name]['scene'][key]['new'], 'Büyük adım sayısı farklı')
            counts[key+'_any'] = (stable & (d > 0)).sum(1).tolist()
    return out


def stats(delta):
    def sums(v):
        return v.sum((1, 2), dtype=np.int64).tolist()
    require(delta.dtype.kind == 'i' and delta.dtype.itemsize >= 4, 'İşaretli fark gerekli')
    return dict(mae_units=sums(abs(delta)), squared=sums(delta**2), moving=sums((delta[1:]-delta[:-1])**2),
                changed=np.any(delta != 0, axis=2).sum(1).tolist(), peak=int(abs(delta).max()),
                opponent_peak=int(abs(delta[..., [0, 2]]-delta[..., 1:2]).max()))


def effect(left, right, split=None):
    require(left.dtype == right.dtype == np.uint8 and left.shape == right.shape
            and left.ndim == 4 and left.shape[:2] == (2, 6) and left.shape[3] == 3, 'İkiz biçimi')
    a, b = left.astype(np.int32), right.astype(np.int32)
    event = b[0]-a[0]
    result = dict(event=stats(event), bare=stats(b[1]-a[1]), residual=stats((b[0]-b[1])-(a[0]-a[1])))
    if split is not None:
        result['crossed'] = stats(event[:, split])
        result['internal'] = stats(event[:, ~split])
    return result


def twins(blocks, geometry, h):
    b = h.B
    out = {}
    for bit, kind in ((1, 'translation'), (2, 'motion'), (4, 'color')):
        pairs = [(c, b.CASES[i+bit]) for i, c in enumerate(b.CASES) if not i & bit]
        require(tuple(pairs) == h.TWINS[kind], 'İkiz sırası')
        out[kind] = []
        for first, second in pairs:
            x, mx = geometry[first]
            y, my = geometry[second]
            shift = [*b.SHIFT, 0] if bit == 1 else [0, 0, 0]
            require(np.array_equal(x+shift, y) and list(mx) == list(my)
                    and all(np.array_equal(mx[k], my[k]) for k in mx), 'İkiz merkezleri')
            mask = mx['group_change']
            if bit == 1:
                require(np.array_equal(mask, np.any((x[:, :2]//16) != (y[:, :2]//16), 1)), 'Grup sınırı')
            scores = {k: effect(blocks[first][k], blocks[second][k], mask if bit == 1 else None)
                      for k in NAMES}
            out[kind].append(dict(left=first, right=second, n=len(x), switched=int(mask.sum()), scores=scores))
    return out


def logged_rows(root, net, cap, scene, h):
    path = root/(net+'.txt')
    text = checked(path, cap['files'][net]['log']).decode()
    h.validate_log(text, cap['device'], NAMES, scene)
    rows = {}
    for line in text.splitlines():
        if line.startswith(h.B.TAGS):
            tag, surface, event, name, *fields = line.split()
            rows.setdefault(surface+'/'+event, {}).setdefault(name, {})[tag] = list(map(float, fields))
    return rows


def csv_row(tag, key, rec):
    means = rec['means'][key]
    new = rec['regressions'][key]['new']
    any_step = rec['small_steps'][key]
    patch = ['']*5
    if key != 'V3':
        hit = rec['contrasts']['V3/'+key]['worst_chroma']['patch']
        patch = [hit[k] for k in ('delta', 'x', 'y', 'frame', 'age')]
    return [tag, key, rec['n'], *(means[k] for k in ('mae', 'temporal', 'chroma', 'rms')),
            new['scene_step'], new['scene_colour'], sum(any_step['step_any']), sum(any_step['colour_any']),
            new['halo'], *patch]


def replay(root):
    score, cap, scene, s, h = inputs()
    root = Path(root)
    align = h.B.bind(s.alignment, P=h.B)
    geometry = {case: align(case, scene['cases'][case]) for case in h.B.CASES}
    rows = []
    for net in NETS:
        raw = root/(net+'.bin')
        pins = cap['files'][net]
        checked(raw, pins['trace'])
        blocks = {case: dict(zip(NAMES, pair, strict=True)) for case, pair in h.B.blocks(raw, NAMES)}
        require(tuple(blocks) == tuple(pins['cases']) == h.B.CASES, 'Ham koşul sırası')
        logs = logged_rows(root, net, cap, scene, h)
        for case, pixels in blocks.items():
            tag = net+'/'+case
            old = score['records'][tag]
            xyz, masks = geometry[case]
            rec = s.analyse(xyz, pixels, masks)
            require(rec['sha'] == pins['cases'][case] and rec['patches'] > 0, 'Yöntem özeti '+tag)
            rec['small_steps'] = small_steps(pixels, rec['jumps'])
            rec['host_rows'] = logs[case]
            values = {(name, label): arr for name, row in logs[case].items() for label, arr in row.items()}
            s.check_rows(values, rec, pixels)
            require(set(old) == set(rec), 'Alan kümesi '+tag)
            for k, v in rec.items():
                require(json.loads(json.dumps(v, allow_nan=False)) == old[k], tag+'/'+k)
            rows.extend(csv_row(tag, k, rec) for k in NAMES)
        require(twins(blocks, geometry, h) == score['twins'][net], 'İkiz sonuçları '+net)
        checked(raw, pins['trace'])
    require(len(rows) == 112, 'Eksik satır')
    return rows


def export(rows, target):
    out = csv.writer(target, lineterminator='\n')
    out.writerow(HEADER)
    out.writerows(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('samples', nargs='?', type=Path, default=D/'samples')
    export(replay(parser.parse_args().samples), sys.stdout)
