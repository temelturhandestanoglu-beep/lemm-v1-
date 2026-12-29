"""Validate Vulkan lifetime samples from a capture, or recheck the compact evidence bundle."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import linear_regression

REFERENCE = '63312fbb6eed0e4ce8f803119dc171c88f5ac9be'
COUNTS = ('memory_handles', 'bytes', 'sets', 'tickets', 'images', 'views', 'buffers', 'pools',
          'set_layouts', 'pipelines', 'pipeline_layouts', 'modules', 'command_pools', 'fences')
FIELDS = COUNTS + ('rss_kib', 'threads', 'fds')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as src:
        for block in iter(lambda: src.read(1 << 20), b''):
            value.update(block)
    return value.hexdigest()


def identities(manifest):
    values = {}
    for line in manifest.read_text().splitlines():
        hash_, name = line.split('  ', 1)
        check(name not in values and re.fullmatch('[a-f0-9]{64}', hash_), 'invalid manifest')
        values[name] = hash_
    return values


def span(records):
    def stats(values):
        return dict(start=values[0], min=min(values), max=max(values), end=values[-1],
                    slope_per_sample=round(linear_regression(range(len(values)), values).slope, 6))
    return {k: stats([r[k] for r in records]) for k in FIELDS}


def validate(records):
    # phase, index, frames, network calls, resets
    expected = [(phase, 0, 0, 0, 0) for phase in ('start', 'device', 'stage')]
    for i in range(1, 121):
        expected.append(('warm' if i <= 20 else 'cycle', i if i <= 20 else i-20, 12*i, 15*i, 4*i))
    for i in range(32, 8193, 32):
        expected.append(('steady', i, 1440+i, 1801+i, 481))
    for phase in ('stage_released', 'network_released', 'released', 'exit'):
        expected.append((phase, 0, 9632, 9993, 481))
    check(len(records) == len(expected), 'missing or repeated sample')
    for i, (row, want) in enumerate(zip(records, expected)):
        check(tuple(row[k] for k in ('phase', 'index', 'frames', 'calls', 'resets')) == want, 'sample order/count')
        check(all(math.isfinite(v) and v >= 0 for k, v in row.items() if k != 'phase'), 'invalid numeric sample')
        if i:
            check(row['elapsed_ms'] > records[i-1]['elapsed_ms'], 'invalid clock')
            check(all(row[k] >= records[i-1][k] for k in ('peak_bytes', 'allocations', 'frees')), 'counter reversal')
        check(row['frames'] == row['submits'] == row['completed'] and not row['tickets'], 'unretired work')
        check(row['allocations'] - row['frees'] == row['memory_handles'], 'allocation imbalance')
        check(row['peak_bytes'] >= row['bytes'] and bool(row['memory_handles']) == bool(row['bytes']), 'memory bytes')
    phases = {r['phase']: r for r in records}
    cycles = [r for r in records if r['phase'] == 'cycle']
    steady = [r for r in records if r['phase'] == 'steady']
    for phase in ('start', 'released', 'exit'):
        check(not any(phases[phase][k] for k in COUNTS), 'unexpected live object at ' + phase)
    for group in (cycles, steady[8:]):
        check(all(group[0][k] for k in COUNTS if k != 'tickets'), 'missing active object')
        for k in COUNTS:
            check(len({r[k] for r in group}) == 1, 'unstable ' + k)
    return dict(start=records[0], warmup_ms=phases['warm']['elapsed_ms'], cycles=span(cycles),
                peak_rss_kib=max(max(r['rss_kib'], r['hwm_kib']) for r in records),
                cycles_ms=round(cycles[-1]['elapsed_ms'] - phases['warm']['elapsed_ms'], 3),
                fixed_per_32_frames=span(steady), fixed_after_256_per_32_frames=span(steady[8:]),
                fixed_ms=round(steady[-1]['elapsed_ms'] - cycles[-1]['elapsed_ms'], 3),
                released_stage=phases['stage_released'], before_trim=phases['released'], after_trim=phases['exit'])


def reject_bad(records):
    # In-memory changes deliberately bypass file hashing to exercise the counters.
    bad = {'short sample set': records[:-1]}
    for name, i, key, value in (
            ('missing completion', 45, 'completed', 0), ('repeated index', 46, 'index', 23),
            ('nonfinite sample', 67, 'elapsed_ms', float('nan')), ('live ticket', 23, 'tickets', 1),
            ('cycle allocation growth', 100, 'bytes', records[100]['bytes'] + 1),
            ('fixed descriptor growth', 155, 'sets', records[155]['sets'] + 1),
            ('missing call', 340, 'calls', 0), ('live fence before trim', -2, 'fences', 1),
            ('unreleased image', -1, 'images', 1)):
        bad[name] = records.copy()
        bad[name][i] = dict(records[i], **{key: value})
    for name, changed in bad.items():
        try:
            validate(changed)
        except ValueError:
            continue
        raise RuntimeError('bad control accepted: ' + name)
    return list(bad)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--capture', action='store_true', help='check full binaries and create summary in fresh capture')
    args = parser.parse_args()
    tools = identities(args.root / 'tools.sha256')
    for suffix in ('sh', 'cpp', 'py'):
        path = Path(__file__).with_suffix('.' + suffix)
        check(tools[path.name] == digest(path), 'tool differs from capture')
    result = {}
    for arm in ('reference', 'candidate'):
        root = args.root / arm
        sha = (args.root / (arm + '.sha')).read_text().strip()
        check(sha == REFERENCE if arm == 'reference' else sha != REFERENCE and re.fullmatch('[a-f0-9]{40}', sha),
              'source identity')
        files = identities(root / 'identities.sha256')
        for name in ('runtime.txt', 'measured.csv'):
            check(digest(root / name) == files[name], 'evidence hash mismatch')
        if args.capture:
            check((root / 'frames.rgb').stat().st_size == 9632*128*72*3, 'RGB length')
            for name in ('frames.rgb', 'net.spv', 'life'):
                check(digest(root / name) == files[name], 'capture hash mismatch')
        runtime = (root / 'runtime.txt').read_text()
        check('validation library mapped, VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT'
              in runtime and 'PASS 20 warm + 100 measured cycles' in runtime and
              not re.search(r'Validation Error|Validation Warning|SYNC-HAZARD|VUID-|\sERROR\s', runtime), 'runtime')
        with (root / 'measured.csv').open() as src:
            records = [{k: v if k == 'phase' else float(v) if k == 'elapsed_ms' else int(v)
                        for k, v in row.items()} for row in csv.DictReader(src)]
        result[arm] = dict(sha=sha, rgb_sha256=files['frames.rgb'], **validate(records),
                           rejected_controls=reject_bad(records))
    check(result['reference']['rgb_sha256'] == result['candidate']['rgb_sha256'], 'RGB hash mismatch')
    summary = args.root / 'summary.json'
    if args.capture:
        with summary.open('x') as dst:
            json.dump(result, dst, indent=2)
            dst.write('\n')
    else:
        check(json.loads(summary.read_text()) == result, 'summary differs from samples')
    print('PASS two arms, 383 samples and 10 rejected mutations per arm')


if __name__ == '__main__':
    main()
