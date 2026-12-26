"""Offline paired crossover screen. Never approves a candidate or changes settings."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
import statistics
import sys
from pathlib import Path

timing = Path(__file__).resolve().parents[2] / 'timing'
if (timing / 'paired.py').is_file():
    sys.path.insert(0, str(timing))
import paired

FORWARD = paired.LEGS
REVERSE = ('v4a', 'v3', 'v4b')
HEADER = [*paired.HEADER, 'capture_sha256', 'variant_sha256', 'lost_events']
FIELDS = ('kind adapter candidate game game_build machine queue vsync latency_mode '
          'input_method meter v3_sha256 v4_sha256 trace_sha256').split()
BOUNDS = ('frame_error_ms', 'input_error_ms')
need = paired.need


def digest(s):
    return isinstance(s, str) and bool(re.fullmatch(r'[a-f0-9]{64}', s))


def named(v):
    return isinstance(v, str) and v.strip().lower() not in ('', '?', 'none', 'n/a', 'unknown', '-')


def validate(plan, raw):
    need(isinstance(plan, dict) and set(plan) == {*FIELDS, *BOUNDS, 'settings'}, 'manifest keys')
    need(all(named(plan[k]) for k in FIELDS), 'missing identity or method')
    settings = plan['settings']
    need(isinstance(settings, dict) and set(settings) == set(paired.KEYS)
         and all(map(named, settings.values())), 'planned settings')
    need((plan['kind'], plan['adapter'], plan['input_method']) in (
        ('physical_game', 'hardware', 'physical_input_to_light'),
        ('synthetic_control', 'synthetic', 'synthetic')), 'capture or latency method')
    if plan['kind'] == 'physical_game':
        need(re.fullmatch(r'(?:AMD )?(?:Radeon )?RX 9070 XT', settings['gpu'], re.I),
             'physical RX 9070 XT only')
    need(all(digest(plan[k]) for k in ('v3_sha256', 'v4_sha256'))
         and plan['v3_sha256'] != plan['v4_sha256'], 'variant identity')
    need(hashlib.sha256(raw).hexdigest() == plan['trace_sha256'], 'trace hash')
    for k in BOUNDS:
        v = plan[k]
        need(type(v) in (int, float) and math.isfinite(v) and v > 0, k)


def split(raw, plan):
    """Keep the existing validator for both triplets, including ragged streams."""
    rows = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
    need(next(rows, []) == HEADER, 'trace header')
    streams = [io.StringIO(newline='') for _ in range(2)]
    writers = [csv.writer(s) for s in streams]
    for w in writers:
        w.writerow(paired.HEADER)
    extra, seen = {}, set()
    current = None
    for row in rows:
        need(len(row) == len(HEADER), 'trace width')
        r, leg, capture = int(row[0]), row[1], row[-3]
        key = (r, leg)
        if key != current:
            index = len(seen)
            order = FORWARD + REVERSE if (index // 6) % 2 == 0 else REVERSE + FORWARD
            need(key == (1 + index // 6, order[index % 6]), 'capture order')
            need(digest(capture) and capture not in seen, 'reused or missing capture')
            seen.add(capture)
            current = key
            expected = capture, plan[leg[:2] + '_sha256'], '0'
            reverse = leg in REVERSE
            alias = FORWARD[REVERSE.index(leg)] if reverse else leg
            previous = [None, None]
            maxima = extra[key] = {}
        need(tuple(row[-3:]) == expected, 'capture or variant mismatch, or lost events')
        writers[reverse].writerow([row[0], alias, *row[2:-3]])
        for i, (name, cell) in enumerate(zip(('render', 'present', 'latency'), row[-6:-3])):
            if not cell:
                continue
            value = float(cell)
            maxima[name + '_max'] = max(maxima.get(name + '_max', 0), value)
            if i < 2:
                if previous[i] is not None:
                    jump = abs(value - previous[i])
                    maxima[name + '_jump'] = max(maxima.get(name + '_jump', 0), jump)
                previous[i] = value
    need(seen and len(seen) % 6 == 0, 'missing triplet')
    rounds = []
    for stream, legs in zip(streams, (FORWARD, REVERSE)):
        stream.seek(0)
        summary = paired.analyze(stream)
        need(summary['metadata'] == plan['settings'], 'plan or direction mismatch')
        for item in summary['comparisons']:
            r = item['round']
            if legs == FORWARD:
                rounds.append(dict(round=r, legs={}, samples={}))
            block = rounds[r-1]
            for alias, leg in zip(FORWARD, legs):
                block['legs'][leg] = {**item[alias], **extra[r, leg]}
                block['samples'][leg] = summary['samples'][f'{r}-{alias}']
    return rounds


def rank(n, metrics):
    """Smallest order statistic with Bin(n, .5) upper tail <= .05 / metrics."""
    tail = 0
    for k in range(n, 0, -1):
        tail += math.comb(n, k)
        if 20 * metrics * tail > (1 << n):
            return None if k == n else k + 1
    return 1


def screen(plan, raw):
    validate(plan, raw)
    blocks = split(raw, plan)
    metrics = list(blocks[0]['legs']['v3a'])
    k = rank(len(blocks), len(metrics))
    results = {}
    for m in metrics:
        fps = '_fps' in m or '_low_' in m
        error = plan['input_error_ms' if m.startswith('latency') else 'frame_error_ms']
        radius = (4 if m.endswith('_jump') else 2) * error
        worst = []
        for block in blocks:
            times = {leg: (1000 / data[m] if fps else data[m])
                     for leg, data in block['legs'].items()}
            diff = [times['v4'] - times['v3a'], times['v4'] - times['v3b'],
                    times['v4a'] - times['v3'], times['v4b'] - times['v3']]
            need(all(map(math.isfinite, diff)), 'invalid contrast')
            block.setdefault('differences_ms', {})[m] = diff
            worst.append(max(diff))
        upper = sorted(worst)[k-1] + radius if k else None
        results[m] = dict(max_ms=max(worst), median_ms=statistics.median(worst),
                          error_ms=radius, median_upper_ms=upper)
    signal = 'no_loss_observed_in_sample'
    if any(k is None or x['median_upper_ms'] > 0 for x in results.values()):
        signal = 'inconclusive'
    if any(x['max_ms'] > 0 for x in results.values()):
        signal = 'adverse_sample'
    return dict(candidate=plan['candidate'], kind=plan['kind'], verified=False,
                signal=signal, rank=k, metrics=results, blocks=blocks, manifest=plan)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('manifest', type=Path)
    cli.add_argument('trace', type=Path)
    args = cli.parse_args()
    try:
        plan = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
        report = screen(plan, args.trace.read_bytes())
        print(json.dumps(report, indent=2, allow_nan=False, ensure_ascii=False))
    except (OSError, csv.Error, ValueError, ArithmeticError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    main()
