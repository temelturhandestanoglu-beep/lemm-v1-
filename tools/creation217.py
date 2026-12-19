#!/usr/bin/env python3
"""Compare process-scoped Direct3D12 creation intervals with 2.1.17 hitch windows locally."""
import argparse
from bisect import bisect_left, bisect_right
from collections import defaultdict
import json
from pathlib import Path
import re
import sys


def fields(row):
    return dict(re.findall(r'\b([a-z0-9_]+)=(\S+)', row))


def integers(row, *names):
    result = []
    for key in names:
        s = row.get(key, '')
        if not re.fullmatch(r'[0-9]{1,20}', s):
            raise ValueError(key)
        result.append(int(s))
    return result


def duration_stats(count, total, peak, frequency):
    return {'calls': count, 'avg_us': round(total * 1000000 / (frequency * count), 3),
            'max_us': round(peak * 1000000 / frequency, 3)}


def read_etw(lines, identity):
    """Reject lost/incomplete captures. Never time a create/destroy lifetime."""
    it = iter(lines)
    first = next(it, '').strip()
    result = {'etw_status': 'not_recorded' if not first else 'invalid',
              'pso_pairs': 0, 'pso_over_2ms': 0, 'etw_heap_events': 0, 'etw_resource_events': 0,
              'etw_lost': 0, 'etw_unmatched': 0, 'etw_intervals': {}}
    if not first.startswith('D3D12Trace217 '):
        return result, {}
    try:
        pid, hz, lost = integers(fields(first), 'pid', 'qpc_freq', 'lost')
        result['etw_lost'] = lost
        if lost:
            result['etw_status'] = 'trace_loss'
            return result, {}
        if not pid or not hz or (pid, hz) != identity:
            result['etw_status'] = 'identity_not_verified'
            return result, {}
        spans = defaultdict(list)
        pending = {}
        count = unmatched = 0
        for row in it:
            if row.startswith('D3D12End217 '):
                if integers(fields(row), 'count')[0] != count or any(line.strip() for line in it):
                    return result, {}
                break
            if not re.fullmatch(r'[0-9]{2,3} [0-9]{1,10} [0-9]{1,20} [0-9a-f]{1,32}', row.strip()):
                return result, {}
            code, thread, stamp, activity = row.split()
            code, now = int(code), int(stamp)
            if not now or not int(thread):
                return result, {}
            count += 1
            if code in (72, 91):
                # These are instants, unlike the Begin*/End* pairs below.
                spans['heap' if code == 72 else 'resource'].append((now, now + 1))
                continue
            if not 155 <= code <= 160:
                return result, {}
            kind = ('pso', 'state', 'add_state')[(code - 155) // 2]
            key = (kind, thread, activity)
            if code % 2:
                # Repeated begin without an end cannot be safely disambiguated.
                start, depth = pending.get(key, (now, 0))
                pending[key] = (start if not depth else None, depth + 1)
                continue
            start, depth = pending.pop(key, (None, 0))
            if depth > 1:
                pending[key] = (None, depth - 1)
            if start is None or start > now:
                unmatched += 1 + bool(depth)
            else:
                spans[kind].append((start, now))
        else:
            return result, {}
    except ValueError:
        return result, {}
    result['etw_status'] = 'complete' if count else 'no_supported_events'
    result['etw_unmatched'] = unmatched + sum(depth for _, depth in pending.values())
    for kind, pairs in spans.items():
        if kind in ('resource', 'heap'):
            result['etw_' + kind + '_events'] = len(pairs)
        else:
            durations = [end - start for start, end in pairs]
            stats = duration_stats(len(pairs), sum(durations), max(durations), hz)
            stats['over_2ms'] = sum(d * 500 > hz for d in durations)
            result['etw_intervals'][kind] = stats
            if kind == 'pso':
                result['pso_pairs'] = len(pairs)
                result['pso_over_2ms'] = stats['over_2ms']
    return result, spans


def window(r):
    start, end, gap, us, qpc, hz, error = integers(
        r, 'start_us', 'end_us', 'gap_us', 'sync_us', 'sync_qpc', 'qpc_freq', 'sync_error_us')
    if not min(qpc, hz, us, gap) or end - start != gap or error > 100:
        raise ValueError('clock')
    # The smaller interval excludes clock read uncertainty and truncation to integer microseconds.
    left = qpc - (us - start - error - 1) * hz // 1000000
    right = qpc + (end - us - error - 1) * hz // 1000000
    if left <= 0 or left >= right:
        raise ValueError('interval')
    return hz, left, right


def analyze(opti_lines, etw_lines=()):
    summary = {'resource_calls': 0, 'resource_over_2ms': 0, 'resource_drops': 0,
               'resources': {}, 'rejected': 0, 'correlated_hitches': 0, 'overlap': []}
    clocks = set()
    scopes = set()
    values = defaultdict(lambda: [0] * 5)
    peaks = defaultdict(list)
    hitches = []
    sessions = 0
    for row in opti_lines:
        if 'OptiScaler v' in row and ' loaded' in row:
            sessions += 1
        try:
            if 'LemmyHitch217 ' in row:
                r = fields(row.split('LemmyHitch217 ', 1)[1])
                series = r['series']
                if series not in ('XeFG-input', 'NR-SR-call', 'NR-present-call', 'NR-dispatch-call'):
                    raise ValueError('series')
                hz, start, end = window(r)
                if 'pid' in r:
                    scopes.add((integers(r, 'pid')[0], hz))
                hitches.append((series, hz, start, end))
            elif 'LemmyCreate217 ' in row:
                r = fields(row.split('LemmyCreate217 ', 1)[1])
                pid, n, failed, over, ticks, start, end, hz, drops = integers(
                    r, 'pid', 'n', 'failed', 'over2ms', 'ticks', 'peak_start', 'peak_end', 'qpc_freq', 'dropped_total')
                if (not min(n, hz, pid, start) or failed > n or over > n or not 0 <= end-start <= ticks or
                        r['origin'] not in ('exe', 'mod', 'other') or r['api'] not in ('committed', 'placed')):
                    raise ValueError('counter')
                scopes.add((pid, hz))
                clocks.add(hz)
                summary['resource_drops'] = max(summary['resource_drops'], drops)
                b = values[r['api'] + '/' + r['origin']]
                b[0] += n
                b[1] += ticks
                b[2] = max(b[2], end-start)
                b[3] += failed
                b[4] += over
                peaks[r['origin'] + '_peaks'].append((start, end))
        except (ValueError, KeyError):
            summary['rejected'] += 1
    identity = next(iter(scopes)) if len(scopes) == 1 and sessions <= 1 else None
    etw, spans = read_etw(etw_lines, identity)
    summary.update(etw)
    if len(scopes) > 1 or sessions > 1:
        raise ValueError('One process/session is required per report')
    if clocks:
        hz = next(iter(clocks))
        for key, (n, ticks, peak, failed, over) in values.items():
            s = duration_stats(n, ticks, peak, hz)
            s.update(failed=failed, over_2ms=over)
            summary['resources'][key] = s
            summary['resource_calls'] += n
            summary['resource_over_2ms'] += over

    # Two sorted endpoints per class. O(events log events + gaps log events), no pairwise scan.
    indexes = {}
    for kind, pairs in {**spans, **peaks}.items():
        indexes[kind] = (sorted(a for a, b in pairs if a < b), sorted(b for a, b in pairs if a < b))
    if identity:
        for ordinal, (series, hz, start, end) in enumerate(hitches, 1):
            if hz != identity[1]:
                summary['rejected'] += 1
                continue
            hits = {k: bisect_left(left, end) - bisect_right(right, start)
                    for k, (left, right) in indexes.items()}
            if any(hits.values()):
                summary['overlap'].append({'ordinal': ordinal, 'series': series, **hits})
    summary['correlated_hitches'] = len(summary['overlap'])
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--opti', type=Path, required=True)
    ap.add_argument('--etw', type=Path, help='Text output of TraceCreation217.exe, not the binary ETL')
    args = ap.parse_args()
    try:
        with args.opti.open(encoding='utf-8-sig', errors='replace') as opti:
            if args.etw:
                with args.etw.open(encoding='utf-8-sig') as stream:
                    report = analyze(opti, stream)
            else:
                report = analyze(opti)
        print(json.dumps(report, indent=2, allow_nan=False))
        return int(bool(args.etw) and report['etw_status'] != 'complete')
    except (OSError, ValueError):
        print('Unreadable input or mixed sessions', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
