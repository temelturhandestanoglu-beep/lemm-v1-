"""Cross-check stored score JSON against exported fields and paired scene inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def verify(folder, scores, engines, scenes):
    total = 0
    count = 0
    for name in scenes:
        reference = None
        for mode in engines:
            key = mode + '-' + name
            path = folder / (key + '.npz')
            data = json.loads((scores / (key + '.json')).read_text(encoding='utf8'))
            assert data['scene'] == name and data['engine'] == mode
            assert hashlib.sha256(path.read_bytes()).hexdigest() == data['npz_sha256']
            rows = data['frames']
            with np.load(path, allow_pickle=False) as a:
                assert a['sha256'].item() == data['input_sha256']
                raw, models, cuts = a['flow'], a['models'], a['cuts']
                frames, h, w, channels = raw.shape
                assert channels == 2 and frames == len(rows) + 1
                assert np.isfinite(raw).all() and np.isfinite(models).all()
                idx, repl = a['index'], a['replacement']
                assert np.isfinite(repl).all() and repl.shape == (len(idx), 2)
                assert len(np.unique(idx)) == len(idx)
                t, y, x = np.unravel_index(idx, (frames, h, w))
                assert np.all(t > 0) and np.all(models[t, 10] >= .55) and not cuts[t].any()
                assert np.array_equal(np.bincount(t, minlength=frames), [0]+[r['changed'] for r in rows])
                for vectors, expected in [(raw[t,y,x], False), (repl, True)]:
                    u, v = (vectors + np.stack([x,y], axis=1)).T
                    inside = (u >= 0) & (v >= 0) & (u <= w-1) & (v <= h-1)
                    assert np.all(inside == expected)
            summary = data['summary']
            for method, regions in summary.items():
                for region, g in regions.items():
                    base = summary['raw'][region]
                    assert g['n'] == base['n'] and g['tracked'] == base['tracked']
                    assert g['over4'] == base['over4'] + g['new4'] - g['removed4']
                    assert g['jumps'] == base['jumps'] + g['new'] - g['removed']
                for i, field in enumerate(data['keys']):
                    total_field = sum(r['fields'][method][i] for r in rows)
                    assert abs(total_field - regions['all'][field]) < 1e-5
            for field in ('new4','removed4'):
                assert summary['gpu']['all'][field] == summary['gpu']['outside'][field]
            # N3 is independent of the engine. Event deltas use different baselines.
            pair = (data['input_sha256'], len(rows),
                    tuple(summary['n3']['all'][k] for k in ('n','error','over4','tracked','jumps')))
            if reference is None:
                reference = pair
                total += summary['raw']['all']['n']
                count += len(rows)
            assert reference == pair
    return len(scenes), count, total


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('scores', type=Path)
    parser.add_argument('--engines', nargs='+', choices=['ffx','ffx64','f5'], default=['f5','ffx64'])
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Run without -O to enable validation')
    names = sorted(p.stem[len(args.engines[0])+1:] for p in args.scores.glob(args.engines[0]+'-*.json'))
    if len(names) != 16:
        raise ValueError('The full study requires 16 scenes')
    print('Verified scenes, transitions, visible correspondences per engine:',
          verify(args.data, args.scores, args.engines, names))
