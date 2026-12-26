"""Validate denge markers. Run python3 -B score.py [dc] [edge] or import combine()."""
import math
import runpy
import sys
import tempfile
from pathlib import Path
from statistics import mean

if not __debug__:
    raise RuntimeError('Validation requires Python assertions. Remove -O or PYTHONOPTIMIZE.')

D = Path(__file__).resolve().parent
EV = D / 'evidence'
# Reuse the earlier parsers without leaving their search paths on sys.path.
_paths = sys.path[:]
try:
    texture = runpy.run_path(str(D.parent / 'isik' / 'report.py'))
finally:
    sys.path[:] = _paths
old = texture['old']  # bkontrol/measure.py
controls = ('V3', 'weave')
nets = ('base', 'alt')
variants = {'dc': ('split', 'band', 'leanfix'), 'edge': ('clip2', 'clip1', 'clipsoft'), 'center': ('calm','bound','balance')}
walk = ('walk30', 'walk60')
light = ('rise', 'fall', 'flash5', 'flash6')
scenes = [(s, e) for s in ('dark', 'mid', 'colour') for e in walk + light]
scenes += [(s, e) for s in ('flat', 'tint') for e in walk]
A = ('delta_scene delta_control pixels first first3 first6 last3 rms6 peak p99 area2 temporal '
     'wall_dt quiet quiet_n chroma scene_mae control_mae residual_mae worst_age').split()
R = ('paths first last fade grow cross away tv back monotone turned flipped reborn late reborn2 '
     'away2 away3 away4 away5 away6').split()
AGES = [f'age{i}' for i in range(1, 7)]
EPS = 1e-10


def _core(lines, methods, net):
    """The earlier parser reads a 255-line file named mix-{net}.txt."""
    with tempfile.TemporaryDirectory() as tmp:
        saved = old.ev, old.second
        try:
            old.ev, old.second = Path(tmp), methods
            (old.ev / f'mix-{net}.txt').write_text('\n'.join(lines) + '\n')
            inj, pan, wall = old.parse('mix', net)
        finally:
            old.ev, old.second = saved
    inj = {m: {(net, g): val for g, val in rows.items()} for m, rows in inj.items()}
    return inj, pan, wall


def _validate(key, a, age, r):
    _, _, event, method = key
    assert a['pixels'] == {'walk30': 11172, 'walk60': 4746}.get(event, 77044), key
    assert a['quiet_n'] == (333102 if event in walk else 0), key
    assert a['area2'] <= 1 and a['p99'] <= a['peak'] <= 255, key
    if method == 'V3':
        assert all(a[c] == 0 for c in ('delta_scene', 'delta_control', 'scene_mae',
                                       'control_mae', 'residual_mae')), key
    # These endpoints have identical integer sums and denominators in both collectors.
    assert r['paths'] == 3 * a['pixels'], key
    assert a['first'] == r['first'] == age[0] and r['last'] == age[-1], key

    def close(x, y):
        assert abs(x - y) < EPS, (key, x, y)

    close(a['first3'], mean(age[:3]))
    close(a['last3'], mean(age[3:]))
    close(a['first6'], mean(age))
    close(a['worst_age'], max(age))
    close(r['fade'] - r['grow'], (r['first'] - r['last']) / 5)
    close(r['away'], r['grow'] + r['cross'])
    close(r['tv'], r['fade'] + r['grow'] + 2 * r['cross'])
    close(r['away'], mean(r[f'away{i}'] for i in range(2, 7)))
    assert r['back'] <= r['away'] + EPS and r['tv'] <= a['temporal'] + EPS, key
    for i in range(5):
        assert r[f'away{i + 2}'] >= age[i + 1] - age[i] - EPS, key
    for col in ('monotone', 'turned', 'flipped', 'reborn', 'late', 'reborn2'):
        assert r[col] <= 1, (key, col)
        close(round(r[col] * r['paths']) / r['paths'], r[col])
        if col != 'monotone':
            assert r['monotone'] + r[col] <= 1 + EPS, (key, col)
    for col in ('reborn', 'reborn2'):
        assert r[col] <= r['turned'] + r['flipped'] + EPS, (key, col)


def _after(lines, methods, net):
    assert lines[:2] == [f'ASTART {net}', 'AFIELDS surface event method ' + ' '.join(A)]
    assert lines[-3:] == ['ALOCK 1 colour walk30 4 0', 'ALOCK 2 dark flash6 4 0',
                          'ADONE 2880 frames 22 scenes 2 locked']
    schema = {'AROW': A, 'AAGE': AGES, 'RROW': R}
    tables = {tag: {} for tag in schema}
    expected = {(net, s, e, m) for s, e in scenes for m in methods}
    for line in lines[2:-3]:
        tag, s, e, m, *values = line.split()
        key = (net, s, e, m)
        assert tag in tables and key in expected and key not in tables[tag], (tag, key)
        row = dict(zip(schema[tag], map(float, values), strict=True))
        assert all(math.isfinite(x) and x >= 0 for x in row.values()), (tag, key)
        tables[tag][key] = row
    for tag, rows in tables.items():
        assert rows.keys() == expected, (tag, expected - rows.keys())
    out = {m: {} for m in methods}
    for key, a in tables['AROW'].items():
        age, r = tables['AAGE'][key], tables['RROW'][key]
        _validate(key, a, list(age.values()), r)
        out[key[-1]][key[:3]] = {**a, **r, **age}
    return out


def _extra_controls(lines):
    # Not exposed in isik/report.read(). Also retain raw PROW for empty masks.
    rows = []
    for line in lines:
        f = line.split()
        if f[0] in ('IACTIVE', 'KACTIVE', 'PROW', 'AAGE') and any(c in f for c in controls):
            if f[0] != 'AAGE' or f[1] not in ('flat', 'tint'):
                rows.append(line)
    return sorted(rows)


def read(phase, net, folder=None):
    """Validate one file and return four method-indexed dictionaries."""
    assert net in nets and phase in variants, (phase, net)
    methods = controls + variants[phase]
    path = (EV if folder is None else Path(folder)) / f'{phase}-{net}.txt'
    lines = path.read_text().splitlines()
    assert len(lines) == 255 + 2 + 3 * 110 + 3, (path, len(lines))
    data = (*_core(lines[:255], methods, net), _after(lines[255:], methods, net))
    prior = texture['read']('texture', net)
    for name, before, now in zip(('inj', 'pan', 'wall', 'after'), prior, data, strict=True):
        for m in controls:
            for key, row in before[m].items():
                for col, val in row.items():
                    assert now[m][key][col] == val, ('texture drift', path, name, m, key, col)
    raw = (texture['EV'] / f'texture-{net}.txt').read_text().splitlines()
    assert _extra_controls(raw) == _extra_controls(lines), ('texture marker drift', path)
    return data


def combine(phases=('dc', 'edge', 'center'), folder=None):
    """Merge both networks. Shared controls are checked before deduplication."""
    phases = (phases,) if isinstance(phases, str) else tuple(phases)
    assert phases and len(set(phases)) == len(phases), phases
    out = ({}, {}, {}, {})
    repeated = 0
    for phase in phases:
        for net in nets:
            for group, data in zip(out, read(phase, net, folder), strict=True):
                for m, rows in data.items():
                    dest = group.setdefault(m, {})
                    for key, row in rows.items():
                        if key in dest:
                            assert m in controls and dest[key] == row, ('run drift', phase, m, key)
                            repeated += 1
                        else:
                            dest[key] = row
    assert repeated == (len(phases) - 1) * len(controls) * len(nets) * (7 + 8 + 26 + 22)
    return out


if __name__ == '__main__':
    phases = sys.argv[1:] or list(variants)
    inj, pan, wall, after = combine(phases)
    print('texture controls matched', len(phases) * 2 * 2 * (7 + 8 + 26 + 18),
          'rows plus AAGE, activity markers and raw PROW')
    print('between-run controls matched', (len(phases) - 1) * 252, 'rows')
    print('unique rows', *(sum(map(len, g.values())) for g in (inj, pan, wall, after)))
    print('scope metric', *after)
    for name, surfaces, events in [('dark_walk', ('dark',), walk), ('flat_walk', ('flat',), walk),
                                    ('tint_walk', ('tint',), walk), ('light', ('dark','mid','colour'), light)]:
        keys = [k for k in after['V3'] if k[1] in surfaces and k[2] in events]
        for col in ('first6', 'temporal', 'away', 'back', 'reborn'):
            print(name, col, *(f'{mean(rows[k][col] for k in keys):.7f}' for rows in after.values()))
