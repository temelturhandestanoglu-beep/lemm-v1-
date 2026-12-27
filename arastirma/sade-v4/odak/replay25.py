"""On iki RGB8 dosyasından 25. seri ölçümlerini çevrimdışı doğrula."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

CASES = {'flat/walk30': 11172, 'dark/rise': 77044, 'flat/walk60': 4746, 'dark/walk30': 11172}
NETS = ('base', 'alt')
JOBS = {
    'orchard': ('surface_orchard', ('V3', 'aspen', 'olive', 'cherry', 'plum', 'quince', 'flag')),
    'weight24': ('weightstats', ('plum', 'constant', 'residual', 'variance')),
    'transfer25': ('transportstats', ('plum', 'odds', 'curve', 'bridge')),
    'relay25': ('relay25stats', ('plum', 'link', 'chord', 'relay')),
    'shear25': ('shear25stats', ('plum', 'shear', 'gain', 'ridge')),
    'reach25': ('reach25stats', ('plum', 'cadence', 'reach', 'witness')),
}
PINS = {
    'surface_orchard': '3b10b2b959e3ed33f773cce8198dd10b5e0b4a0d4ab3d18e48913f6e90e6ab9c',
    'weightstats': '975764538f3e89bee04993193f229eef961f69bdfc94749f42fc38efadf533f2',
    'transportstats': '199f2e64711547642745cec7b3402c9e6eefd4a4f46cc65b90b4738e1f836d27',
    'relay25stats': 'c5626984782ee16cb872704978a8c62b9b7c0d21e6be6be42bba2779fefc467a',
    'shear25stats': 'c8b995bbc2219f0f39adc2ae526cf3242a8acc45129074001a55c41bbc696012',
    'reach25stats': 'eca0bae04134ccccfba40094c37c5a15442a49831762fdcbdc0ef00cafc1c6b6',
}
CONTROLS = ('V3', 'aspen', 'plum', 'variance')
ENTRANTS = tuple(k for folder, (_, keys) in JOBS.items() if folder.endswith('25') for k in keys[1:])
METHODS = CONTROLS + ENTRANTS
LOCAL = {'absolute': 'worst', 'movement': 'worst_step', 'chroma': 'worst_chroma'}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected):
    raw = path.read_bytes()
    require(digest(raw) == expected, 'SHA-256 uyuşmuyor ' + str(path))
    return raw


def blocks(data, names):
    require(len(data) == 36 * len(names) * sum(CASES.values()), 'Ham kaydın uzunluğu hatalı')
    pos = 0
    for case, count in CASES.items():
        size = 36 * count * len(names)
        pixels = np.frombuffer(data, np.uint8, size, pos).reshape(len(names), 2, 6, count, 3)
        yield case, dict(zip(names, pixels, strict=True))
        pos += size


def coordinates(case):
    """Açılma zamanı ve y, x sıralı örnek konumları. İlk ışık karesi 6."""
    y, x = np.mgrid[5:211, 5:379]
    if case == 'dark/rise':
        start = np.full(x.shape, 6)
    else:
        speed = 18 if case.endswith('30') else 9

        def covered(t, a, b):
            return ((x - 66 - speed * t) * b) ** 2 + ((y - 108) * a) ** 2 < (a * b) ** 2

        start = np.zeros(x.shape, np.int32)
        for t in range(12):
            start[covered(t, 39, 60)] = t + 1
        keep = (start > 0) & (start <= 6) & ~covered(start, 41, 62)
        x, y, start = x[keep], y[keep], start[keep]
    require(x.size == CASES[case], 'Merkez sayısı farklı ' + case)
    return np.column_stack((x.ravel(), y.ravel(), start.ravel()))


def windows(xyz):
    """Tam 5×5 pencerelerin 25 örnek indeksini açılma zamanına göre ayır."""
    x, y, t = xyz.T
    grid = np.full((y.max() + 3, x.max() + 3), -1, np.int32)
    grid[y, x] = np.arange(len(x))
    require((grid >= 0).sum() == len(x), 'Merkez tekrarı')
    dy, dx = np.mgrid[-2:3, -2:3]
    w = grid[y[:, None] + dy.ravel(), x[:, None] + dx.ravel()]
    valid = (w >= 0).all(axis=1) & (t[w] == t[:, None]).all(axis=1)
    return [w[valid & (t == frame)] for frame in np.unique(t[valid])]


def fields(y):
    # En büyük fark adımı ±510. Piksel çarpımlarından önce int32'ye geç.
    e = y[0].astype(np.int32) - y[1]
    change = np.diff(e, axis=0)
    chroma = e[..., (0, 2)] - e[..., 1:2]
    away = np.where(e[:-1] * e[1:] < 0, abs(e[1:]), np.maximum(0, np.diff(abs(e), axis=0)))
    cross = np.where(e[:-1] * e[1:] < 0, np.minimum(abs(e[1:]), abs(e[:-1])), 0)
    return dict(absolute=abs(e).sum(2), squared=(e * e).sum(2), chroma=(chroma * chroma).sum(2),
                movement=(change * change).sum(2), common3=change.sum(2)**2, away=away.sum(2),
                toward=(abs(change) - away).sum(2), cross=cross.sum(2), tv=abs(change).sum(2))


def totals(f):
    return {key: arr.sum(axis=1, dtype=np.int64).tolist() for key, arr in f.items()}


def summary(s, n):
    return dict(centres=n, trail=sum(s['absolute']) / (18*n), temporal=(sum(s['movement']) / (15*n))**.5,
                chroma=(sum(s['chroma']) / (12*n))**.5, rms=(sum(s['squared']) / (18*n))**.5,
                absolute=sum(s['absolute']), movement=sum(s['movement']),
                ages=[a / (3*n) for a in s['absolute']])


def extremes(base, method, xyz, groups):
    """Pencere toplamında en büyük artış. Eşitlikte ilk açılma, yaş, y ve x."""
    delta = method - base
    shift = 6 - len(delta)

    def point(age, idx, selection):
        x, y, frame = map(int, xyz[idx])
        a = int(base[age, selection].sum())
        b = int(method[age, selection].sum())
        return dict(x=x, y=y, frame=frame + age + shift, age=age + shift + 1,
                    delta=b-a, v3=a, value=b)

    j, i = map(int, np.unravel_index(delta.argmax(), delta.shape))
    pixel = point(j, i, i)
    patch = None
    # En çok 25 × 3 × 510², int32 toplamına sığar.
    for windows_at_t in groups:
        for j, row in enumerate(delta):
            values = row[windows_at_t].sum(1, dtype=np.int32)
            i = int(values.argmax())
            if patch is None or int(values[i]) > patch['delta']:
                ids = windows_at_t[i]
                patch = point(j, ids[12], ids)
    require(patch is not None, 'Tam pencere yok')
    return dict(pixel=pixel, patch=patch)


def verify_local(hits, stored, name):
    for size, actual in hits.items():
        ref = stored[size]
        require(all(ref[k] == actual[k] for k in ('x', 'y', 'frame', 'age', 'delta')),
                'En kötü konum farklı ' + name + ' ' + size)
        require((actual['v3'], actual['value']) == (ref['scores']['V3'], ref['scores'][name]),
                'Yerel toplam farklı ' + name)


def changes(pair, variance, flag, xyz):
    bits = flag[0, ..., 0]
    early = (bits & 14) == 6  # n>0, gap=0, valid=false
    slot = (bits & 32) != 0
    require(np.array_equal(slot, (np.arange(6)[:, None] + xyz[:, 2]) % 2), 'Yuva hatası')
    changed = np.any(pair != variance, axis=-1)
    require(not changed[1].any(), 'Olaysız eş değişti')
    require(not (changed[0] & ~early).any(), 'Erken maske dışında fark')
    moved = np.column_stack([(changed[0] & (slot == j)).sum(1) for j in (0, 1)])
    return dict(bare=0, outside=0, moved=moved.tolist(), control=digest(variance))


def read_docs(root):
    docs = {}
    for folder, (label, _) in JOBS.items():
        doc = json.loads(checked(root / 'evidence' / (label + '.json'), PINS[label]))
        require(doc['strength'] == 3. and set(doc['records']) == {n+'/'+c for n in NETS for c in CASES},
                'Eksik koşul veya farklı güç ' + folder)
        docs[folder] = doc
    return docs


def raw_net(root, docs, net):
    result = {}
    for folder, (_, methods) in JOBS.items():
        doc = docs[folder]
        pins = doc['capture']['files'][net]
        path = root / 'samples' / folder
        raw = checked(path / (net + '.bin'), pins['trace'])
        log = checked(path / (net + '.txt'), pins['log']).decode('utf8').splitlines()
        require(log[0] == doc['capture']['device'] and log[-1] == f"ADONE {doc['frames']//2} frames 4 scenes 0 locked",
                'Cihaz veya kare sayısı farklı ' + folder)
        require([s for s in log if s.startswith(('AROW ', 'RROW ', 'AAGE '))] == doc['log'][net],
                'Ölçüm satırları farklı ' + folder)
        result[folder] = dict(blocks(raw, methods))
    return result


def collect(root):
    docs = read_docs(root)
    rows = {}
    for net in NETS:
        raw = raw_net(root, docs, net)
        for case, count in CASES.items():
            tag = net + '/' + case
            xyz = coordinates(case)
            groups = windows(xyz)
            orchard = raw['orchard'][case]
            variance = raw['weight24'][case]['variance']
            base = fields(orchard['V3'])
            for folder, doc in docs.items():
                record = doc['records'][tag]
                batch = raw[folder][case]
                require(np.array_equal(orchard['plum'], batch['plum']), 'Plum tekrarı farklı ' + tag)
                if folder != 'orchard':
                    require(digest(orchard['flag']) == record['marker'], 'Etiket özeti farklı')
                    batch = dict(V3=orchard['V3'], aspen=orchard['aspen'], **batch)
                for name in record['sha']:
                    key = (net, case, name)
                    y = batch[name]
                    require(digest(y) == record['sha'][name], 'Yöntem özeti farklı ' + str(key))
                    if key in rows:
                        sums = rows[key]['sums']
                    else:
                        f = base if name == 'V3' else fields(y)
                        sums = totals(f)
                    stored = record['scores'][name]['all']
                    require(all(sums[k] == val for k, val in stored.items()), 'Yaş toplamları farklı ' + str(key))
                    if name not in METHODS or key in rows:
                        continue
                    result = summary(sums, count)
                    result['sums'] = sums
                    if name in ENTRANTS:
                        diff = changes(y, variance, orchard['flag'], xyz)
                        require(diff == doc['differences'][tag][name], 'Etki alanı farklı ' + str(key))
                        result['moved'] = sum(map(sum, diff['moved']))
                    if name != 'V3':
                        result['local'] = {}
                        for metric, ref in LOCAL.items():
                            hits = extremes(base[metric], f[metric], xyz, groups)
                            if name != 'aspen':
                                # Orchard'ın kendi yerel şeması farklı. Plum'ı Weight kaydından doğrula.
                                proof = docs['weight24']['records'][tag] if name == 'plum' else record
                                verify_local(hits, proof['contrasts']['V3/'+name][ref], name)
                            result['local'][metric] = hits
                    rows[key] = result
        del raw
    require(set(rows) == {(n, c, k) for n in NETS for c in CASES for k in METHODS}, 'Eksik yöntem')
    return rows


def write_csv(rows, target):
    out = csv.writer(target, lineterminator='\n')
    fields_csv = ('centres', 'trail', 'temporal', 'chroma', 'rms', 'absolute', 'movement')
    keys = ('delta', 'x', 'y', 'frame', 'age', 'v3', 'value')
    out.writerow(['network', 'scene', 'method', *fields_csv, *[f'age{i}' for i in range(1, 7)],
                  'moved_vs_variance', *[m+'_'+k for m in LOCAL for k in keys]])
    for index, r in rows.items():
        out.writerow([*index, *[r[k] for k in fields_csv], *r['ages'], r.get('moved', ''),
                      *[r.get('local', {}).get(m, {}).get('patch', {}).get(k, '') for m in LOCAL for k in keys]])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, nargs='?', default=Path(__file__).resolve().parent,
                        help='evidence ve samples dizinlerini içeren paket kökü')
    write_csv(collect(parser.parse_args().root), sys.stdout)
