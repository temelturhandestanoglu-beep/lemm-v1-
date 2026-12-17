#!/usr/bin/env python3
"""Lemmylevni 2.1.15 · local A/B reader for 2.1.14 vs candidate runs (development branch only; not packaged).

Reads raw source-frame records (CSV) and, optionally, OptiScaler.log's LemmyFrame213 summaries. It writes nothing on
the user's system, needs no network and never touches an INI.

CSV columns (header row): `time_ms` (a source frame's timestamp, monotonic) or `interval_ms`; optional `id` (a sample
id: a repeated id is counted once), `gpu_ms`, and the conditions `width`, `height`, `format`, `model`, `multiplier`,
`api`. A run whose conditions change part-way is split into segments that are never merged.

  python tools/ab215.py --a A1.csv [A2.csv ...] --b B1.csv [B2.csv ...] [--aa A1.csv A2.csv] [--budget-ms 33.33]
                        [--log-a OptiScaler.log] [--log-b OptiScaler.log]
  python tools/ab215.py --self-test

Per run: valid intervals, elapsed seconds, average FPS = valid intervals / elapsed seconds, median, p95, p99, p99.9
(nearest rank over the raw intervals), gaps over 50 ms per minute, intervals over the budget, 1% low (1000 / the
mean of the slowest 1% of intervals, in ms) and the GPU median when present. A speed difference is printed only
for runs whose conditions match, pair by pair (A1/B1, A2/B2 ...), and called a gain only when every pair agrees in
sign and the mean difference exceeds the A/A spread. LemmyFrame213 windows are listed one by one: their p99/p999 are
upper bounds of one window and are never averaged across windows; only their counts are summed.
"""
import argparse
import csv
import math
import os
import re
import statistics
import sys
import tempfile

CONDITIONS = ('width', 'height', 'format', 'model', 'multiplier', 'api')


def rank(sorted_values, q):
    if not sorted_values:
        return None
    k = max(1, math.ceil(q * len(sorted_values)))
    return sorted_values[k - 1]


class Segment:
    def __init__(self, conditions):
        self.conditions = conditions
        self.times, self.intervals, self.gpu = [], [], []
        self.repeated = 0


def read_csv(path):
    """The run's segments, split where a condition changes; repeated ids are dropped and counted."""
    segments, seen, cur = [], set(), None
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            cond = tuple((row.get(c) or '').strip() for c in CONDITIONS)
            if cur is None or cond != cur.conditions:
                cur = Segment(cond)
                segments.append(cur)
            sid = (row.get('id') or '').strip()
            if sid:
                if sid in seen:
                    cur.repeated += 1
                    continue
                seen.add(sid)
            if (row.get('interval_ms') or '').strip():
                cur.intervals.append(float(row['interval_ms']))
            elif (row.get('time_ms') or '').strip():
                t = float(row['time_ms'])
                if cur.times:
                    cur.intervals.append(t - cur.times[-1])
                cur.times.append(t)
            if (row.get('gpu_ms') or '').strip():
                cur.gpu.append(float(row['gpu_ms']))
    return segments


def metrics(seg, budget):
    iv = [x for x in seg.intervals if x > 0]
    s = sorted(iv)
    elapsed = sum(iv) / 1000.0
    slow = s[-max(1, len(s) // 100):] if s else []
    return {
        'intervals': len(iv),
        'elapsed_s': elapsed,
        'fps': len(iv) / elapsed if elapsed > 0 else None,
        'median_ms': rank(s, .5), 'p95_ms': rank(s, .95), 'p99_ms': rank(s, .99), 'p999_ms': rank(s, .999),
        'over50_per_min': (sum(1 for x in iv if x > 50) / (elapsed / 60.0)) if elapsed > 0 else None,
        'over_budget': sum(1 for x in iv if budget and x > budget) if budget else None,
        'low1_fps': 1000.0 / statistics.mean(slow) if slow else None,
        'gpu_median_ms': statistics.median(seg.gpu) if seg.gpu else None,
        'repeated_ids': seg.repeated,
    }


def describe(name, path, segs, budget, out):
    out.append(f'{name} {os.path.basename(path)}: {len(segs)} segment(s)')
    for i, seg in enumerate(segs):
        m = metrics(seg, budget)
        missing = [c for c, v in zip(CONDITIONS, seg.conditions) if not v]
        if m['gpu_median_ms'] is None:
            missing.append('gpu_ms')
        fmt = lambda v, f='{:.2f}': 'empty' if v is None else f.format(v)  # noqa: E731
        out.append(f'  segment {i + 1} conditions {dict(zip(CONDITIONS, seg.conditions))}')
        out.append(f'    intervals {m["intervals"]}, {fmt(m["elapsed_s"])} s, FPS {fmt(m["fps"])}, median '
                   f'{fmt(m["median_ms"])} ms, p95 {fmt(m["p95_ms"])}, p99 {fmt(m["p99_ms"])}, p99.9 '
                   f'{fmt(m["p999_ms"])}, >50 ms/min {fmt(m["over50_per_min"])}, over budget '
                   f'{fmt(m["over_budget"], "{}")}, 1% low {fmt(m["low1_fps"])} FPS, GPU median '
                   f'{fmt(m["gpu_median_ms"])} ms, repeated ids dropped {m["repeated_ids"]}')
        out.append(f'    missing fields: {", ".join(missing) if missing else "none"}')
    return segs


def compare(pairs, aa, budget, out):
    """Per pair, the FPS difference when the conditions match; a gain only when consistent and above A/A."""
    diffs = []
    for i, (a, b) in enumerate(pairs):
        if len(a) != 1 or len(b) != 1:
            out.append(f'pair {i + 1}: a run changes conditions part-way: no speed figure')
            return None
        if a[0].conditions != b[0].conditions or any(not v for v in a[0].conditions):
            out.append(f'pair {i + 1}: conditions differ or are unknown ({a[0].conditions} vs {b[0].conditions}): no '
                       'speed figure')
            return None
        fa, fb = metrics(a[0], budget)['fps'], metrics(b[0], budget)['fps']
        if not fa or not fb:
            out.append(f'pair {i + 1}: not enough intervals: no speed figure')
            return None
        diffs.append(100.0 * (fb - fa) / fa)
        out.append(f'pair {i + 1}: FPS {fa:.2f} -> {fb:.2f} ({diffs[-1]:+.2f}%)')
    spread = None
    if aa and len(aa) >= 2:
        f = [metrics(s[0], budget)['fps'] for s in aa if len(s) == 1]
        if len(f) >= 2 and all(f):
            spread = 100.0 * (max(f) - min(f)) / min(f)
            out.append(f'A/A spread: {spread:.2f}%')
    mean = statistics.mean(diffs)
    same_sign = all(d > 0 for d in diffs) or all(d < 0 for d in diffs)
    if len(diffs) >= 5 and same_sign and spread is not None and abs(mean) > spread:
        out.append(f'result: {mean:+.2f}% in all {len(diffs)} pairs, beyond the A/A spread')
    else:
        out.append(f'result: mean {mean:+.2f}% over {len(diffs)} pair(s), within natural variation or not enough pairs '
                   '(at least 5 pairs, one sign and an A/A run are needed): not a gain')
    return diffs


LINE = re.compile(r'LemmyFrame213 (.*)$')


def read_log(path, out):
    windows = []
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            m = LINE.search(line)
            if m:
                windows.append(dict(kv.split('=', 1) for kv in m.group(1).split() if '=' in kv))
    out.append(f'log {os.path.basename(path)}: {len(windows)} LemmyFrame213 window(s), each line its own window')
    by = {}
    for w in windows:
        by.setdefault(w.get('series', '?'), []).append(w)
    for series, ws in by.items():
        n = sum(int(w.get('n', 0)) for w in ws)
        over = sum(int(w.get('over50ms', 0)) for w in ws)
        out.append(f'  {series}: {len(ws)} windows, n {n}, over50ms {over}; per window p99_upper_us '
                   f'{[w.get("p99_upper_us") for w in ws]} (upper bounds, not averaged)')
        for w in ws:
            out.append(f'    joined {w.get("joined")} gpu_samples {w.get("gpu_samples")} dropped_total '
                       f'{w.get("dropped_total")} gap_us {w.get("gap_us")} gpu_slot_us {w.get("gpu_slot_us")} '
                       '(the longest gap\'s single sample)')
    return windows


def self_test():
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        def write(name, rows, header):
            p = os.path.join(tmp, name)
            with open(p, 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                w.writerow(header)
                w.writerows(rows)
            return p
        head = ['id', 'time_ms', 'gpu_ms'] + list(CONDITIONS)
        cond = ['2560', '1440', '28', 'small', '2', 'dx11']
        # A: 30 FPS with every 100th interval 60 ms, one sample repeated; B: 32 FPS, same conditions.
        a_rows, t = [], 0.0
        for i in range(600):
            t += 60.0 if i % 100 == 99 else 1000.0 / 30
            a_rows.append([i, f'{t:.3f}', '4.0'] + cond)
        a_rows.insert(300, a_rows[299])
        b_rows, t = [], 0.0
        for i in range(600):
            t += 1000.0 / 32
            b_rows.append([i, f'{t:.3f}', '3.9'] + cond)
        # C: no GPU data, another resolution.
        c_rows, t = [], 0.0
        for i in range(300):
            t += 1000.0 / 40
            c_rows.append([i, f'{t:.3f}', ''] + ['1920', '1080', '28', 'small', '2', 'dx11'])
        pa, pb, pc = write('a.csv', a_rows, head), write('b.csv', b_rows, head), write('c.csv', c_rows, head)
        log = os.path.join(tmp, 'OptiScaler.log')
        with open(log, 'w', encoding='utf-8') as f:
            f.write('[12:00:00] LemmyFrame213 series=XeFG-input n=899 p99_upper_us=34000 p999_upper_us=61000 '
                    'over50ms=2 joined=880 gpu_samples=870 dropped_total=0 gap_us=61200 gpu_slot_us=4100\n')
            f.write('[12:00:30] LemmyFrame213 series=NR-present-call n=900 p99_upper_us=5250 p999_upper_us=6000 '
                    'over50ms=0 joined=0 gpu_samples=880 dropped_total=0 gap_us=6100 gpu_slot_us=3900\n')
        A, B, C = read_csv(pa), read_csv(pb), read_csv(pc)
        describe('A', pa, A, 33.34, out)
        describe('C', pc, C, 33.34, out)
        ma = metrics(A[0], 33.34)
        assert A[0].repeated == 1 and ma['intervals'] == 599, 'the repeated id must count once'
        assert abs(ma['median_ms'] - 1000 / 30) < 1e-3 and abs(ma['p999_ms'] - 60) < 1e-3, ma
        assert ma['over_budget'] == 6 and ma['over50_per_min'] > 0
        assert metrics(C[0], None)['gpu_median_ms'] is None
        assert compare([(A, B)], None, 33.34, out) is not None and 'not a gain' in out[-1]
        assert compare([(A, C)], None, 33.34, out) is None and 'no speed figure' in out[-1], out[-1]
        windows = read_log(log, out)
        assert len(windows) == 2 and windows[0]['series'] == 'XeFG-input'
    print('\n'.join(out))
    print('PASS ab215 self-test: known intervals and a repeated sample read correctly; a run without GPU data at '
          'another resolution gives no speed figure; LemmyFrame213 windows listed, not averaged')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--a', nargs='*', default=[])
    ap.add_argument('--b', nargs='*', default=[])
    ap.add_argument('--aa', nargs='*', default=[])
    ap.add_argument('--budget-ms', type=float)
    ap.add_argument('--log-a')
    ap.add_argument('--log-b')
    ap.add_argument('--self-test', action='store_true')
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    out = []
    runs_a = [describe('A', p, read_csv(p), args.budget_ms, out) for p in args.a]
    runs_b = [describe('B', p, read_csv(p), args.budget_ms, out) for p in args.b]
    aa = [read_csv(p) for p in args.aa]
    if runs_a and len(runs_a) == len(runs_b):
        compare(list(zip(runs_a, runs_b)), aa, args.budget_ms, out)
    elif runs_a or runs_b:
        out.append('A and B need the same number of runs, paired in order: no speed figure')
    for p in (args.log_a, args.log_b):
        if p:
            read_log(p, out)
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
