#!/usr/bin/env python3
"""Analyze measured PresentMon v2 display intervals against one optional LemmyHitch217 session."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict, deque
import csv
from fractions import Fraction
import json
from pathlib import Path
import re
import runpy
import sys


CREATION = runpy.run_path(str(Path(__file__).with_name('creation217.py')))
HISTORY = runpy.run_path(str(Path(__file__).with_name('history217.py')))
REQUIRED = {'ProcessID', 'SwapChainAddress', 'CPUStartQPC', 'DisplayLatency', 'DisplayedTime'}
NS = 1_000_000_000
TYPES = {'application': 'application', 'intel xess-fg': 'generated', 'amd afmf': 'generated',
         'repeated': 'repeated'}


def milliseconds(value):
    """Convert printed milliseconds to integer ns, without subtracting large float timestamps."""
    if not re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,6})?', value):
        raise ValueError('bad milliseconds')
    whole, _, fraction = value.partition('.')
    return int(whole)*1_000_000 + int(fraction.ljust(6, '0'))


def number(value, maximum=(1 << 63)-1):
    if not re.fullmatch(r'[0-9]{1,20}', value) or int(value) > maximum:
        raise ValueError('bad integer')
    return int(value)


def source_windows(lines):
    """Reuse the observer clock window. Its conservative endpoints exclude calibration error."""
    report = {'invalid': 0, 'duplicate': 0, 'lost_events': 0, 'dropped_total': 0}
    windows = {}
    scopes = set()
    for line in lines:
        if 'LemmyHitch217 ' not in line:
            continue
        fields = CREATION['fields'](line.split('LemmyHitch217 ', 1)[1])
        try:
            series = fields['series']
            hz, start, end = CREATION['window'](fields)
            pid, epoch, gap, drops, lost = CREATION['integers'](
                fields, 'pid', 'epoch', 'gap_us', 'dropped_total', 'lost_events')
            if (series not in HISTORY['STREAMS'] or not pid or not epoch or gap <= 50000 or
                    fields['phase'] not in ('startup', 'active') or not 1000 <= hz <= 10**10):
                raise ValueError('invalid source clock')
            scopes.add((pid, hz))
            report['lost_events'] = max(lost, report['lost_events'])
            report['dropped_total'] = max(drops, report['dropped_total'])
            key = series, epoch, int(fields['end_us'])
            if key in windows:
                report['duplicate'] += 1
                continue
            windows[key] = (start, end, series)
        except (KeyError, ValueError):
            report['invalid'] += 1
    if len(scopes) > 1:
        raise ValueError('OptiScaler session has multiple process IDs or frequencies')
    pid, hz = next(iter(scopes), (None, None))
    report.update(pid=pid, events=len(windows))
    # Per series, end-prefix maxima let us find overlaps in O(log n), even for nested events.
    index = defaultdict(lambda: ([], []))
    for start, end, series in sorted(windows.values()):
        starts, ends = index[series]
        starts.append(start * NS)
        ends.append(max(end * NS, ends[-1] if ends else 0))
    return report, hz, index


def timing(values):
    if not values:
        return None
    ordered = sorted(values)
    return {name: ordered[(len(ordered)*percent + 99)//100-1] / 1_000_000
            for name, percent in [('p50', 50), ('p95', 95), ('p99', 99), ('max', 100)]}


def target_rate(base_fps, multiplier, refresh_hz):
    if base_fps is multiplier is refresh_hz is None:
        return None

    def rate(value):
        if not re.fullmatch(r'[0-9]{1,5}(?:\.[0-9]{1,6})?', str(value)) or not Fraction(str(value)):
            raise ValueError('supply a positive decimal --base-fps and optional --refresh-hz')
        return Fraction(str(value))

    if type(multiplier) is not int or not 1 <= multiplier <= 8:
        raise ValueError('supply --base-fps with --multiplier from 1 to 8')
    expected = rate(base_fps)*multiplier
    return expected if refresh_hz is None else min(expected, rate(refresh_hz))


def cadence(ordered, hz, target):
    """Compare a user-specified target with the previous 8–31 contiguous display intervals."""
    history = deque(maxlen=31)
    lengths = defaultdict(list)
    nominal, local, groups = Counter(), Counter(), Counter()
    gaps = local_samples = resumptions = longest = 0
    prior_end = None
    # Only count complete Application -> Generated* -> Application sequences.
    generated = zeros = None
    for start, length, kind in ordered:
        if prior_end is not None and start > prior_end + 1000*hz:
            history.clear()
            generated = zeros = None
            gaps += 1
        prior_end = start + length*hz
        lengths[kind].append(length)
        if 2*length*target.numerator > 3*NS*target.denominator:
            nominal[kind] += 1
        if len(history) >= 8:
            local_samples += 1
            prior = sorted(history)
            twice_median = prior[len(prior)//2] + prior[(len(prior)-1)//2]
            if 4*length > 3*twice_median:
                local[kind] += 1
        history.append(length)

        if kind == 'application':
            if generated is not None:
                groups[str(generated) if generated < 8 else '8+'] += 1
                if generated:
                    if zeros:
                        resumptions += 1
                        longest = max(longest, zeros)
                    zeros = 0
                elif zeros is not None:
                    zeros += 1
            generated = 0
        elif kind == 'generated' and generated is not None:
            generated += 1
        else:
            generated = zeros = None

    return {'target_fps': float(target), 'target_ms': float(1000/target),
            'above_target_1_5x': sum(nominal.values()), 'above_local_1_5x': sum(local.values()),
            'local_samples': local_samples, 'capture_gaps': gaps,
            'generated_between_application': dict(groups), 'resumed_generated_runs': resumptions,
            'longest_zero_run_before_resume': longest,
            'by_type': {kind: {'displayed': len(vals), 'displayed_ms': timing(vals),
                               'above_target_1_5x': nominal[kind], 'above_local_1_5x': local[kind]}
                        for kind, vals in lengths.items()}}


def summarize(rows, threshold, hz, windows, target=None):
    # Stamps are QPC ticks scaled by NS, durations are ns. Generated frames can share CPUStartQPC.
    ordered = sorted(rows, key=lambda item: item[0])
    kinds = Counter()
    duration = []
    hitches = clustered = overlaps = 0
    series_counts = Counter()
    last_hitch_end = None
    largest = []
    uncertainty = 1000 * hz  # PresentMon v2 rounds two fields to 0.0001 ms.
    prior_start = prior_end = None
    for start, length, kind in ordered:
        end = start + length * hz
        if prior_end is not None and (start == prior_start or start < prior_end - uncertainty):
            raise ValueError('overlapping display records in one swap chain/layer, check capture or duplicates')
        prior_start, prior_end = start, end
        kinds[kind] += 1
        duration.append(length)
        if length <= threshold:
            last_hitch_end = None
            continue
        hitches += 1
        if last_hitch_end is None or abs(start-last_hitch_end) > uncertainty:
            clustered += 1
        last_hitch_end = end
        streams = []
        for name, (starts, ends) in windows.items():
            pos = bisect_left(starts, end - uncertainty)
            if end - start > 2*uncertainty and pos and ends[pos-1] > start + uncertainty:
                streams.append(name)
        series_counts.update(streams)
        overlaps += bool(streams)
        if len(largest) < 10 or length > largest[-1][0]:
            largest.append((length, start, kind, sorted(streams)))
            largest.sort(key=lambda row: -row[0])
            del largest[10:]
    extra = {'cadence': cadence(ordered, hz, target)} if target is not None else {}
    return {**extra, 'displayed': len(duration), 'reported_type': dict(kinds), 'displayed_ms': timing(duration),
            'long_frames': hitches, 'long_clusters': clustered,
            'time_overlap_count': overlaps if windows else None,
            'time_overlap_by_series': dict(series_counts) if windows else None,
            'largest_long_frames': [
                {'display_start_qpc': (start+NS//2)//NS, 'ms': length/1_000_000, 'reported_type': kind,
                 'overlap_only': streams if windows else None}
                for length, start, kind, streams in largest]}


def analyze(csv_lines, opti_lines=(), *, hz=None, threshold='50', pid=None,
            base_fps=None, multiplier=None, refresh_hz=None):
    target = target_rate(base_fps, multiplier, refresh_hz)
    trace, observed_hz, windows = source_windows(opti_lines)
    if observed_hz and hz is not None and observed_hz != hz:
        raise ValueError('QPC frequency disagrees with the trace')
    hz = observed_hz if hz is None else hz
    if hz is None or not 1000 <= hz <= 10**10:
        raise ValueError('supply --hz from the capture machine or a calibrated trace')
    if pid is not None and (pid <= 0 or (trace['pid'] and trace['pid'] != pid)):
        raise ValueError('PID disagrees with the trace')
    pid = pid or trace['pid']
    limit = milliseconds(threshold)
    if not limit:
        raise ValueError('threshold must be positive')
    csv_reader = csv.DictReader(csv_lines, strict=True)
    columns = csv_reader.fieldnames or []
    if not REQUIRED.issubset(columns) or len(set(columns)) != len(columns):
        raise ValueError('expected PresentMon v2 CSV with --qpc_time and display tracking')
    metadata = {'VidPnSourceId', 'LayerIndex'}
    if metadata.intersection(columns) and not metadata.issubset(columns):
        raise ValueError('partial display metadata')
    groups = defaultdict(list)
    chains = {}
    counts = Counter()
    skipped = 0
    for row in csv_reader:
        try:
            if None in row or None in row.values():
                raise ValueError('incomplete CSV')
            process = number(row['ProcessID'], 0xffffffff)
            if pid is not None and process != pid:
                skipped += 1
                continue
            addr = row['SwapChainAddress']
            if not process or not re.fullmatch(r'(?:0[xX])?[0-9a-fA-F]{1,16}', addr) or not int(addr, 16):
                raise ValueError('bad swap chain')
            chain = chains.setdefault((process, int(addr, 16)), len(chains)+1)
            duration, latency = row['DisplayedTime'], row['DisplayLatency']
            if duration == 'NA' and latency == 'NA':
                counts['not_displayed'] += 1
                continue
            layer = ()
            if 'LayerIndex' in columns:
                layer = number(row['VidPnSourceId']), number(row['LayerIndex'])
            length, delay, cpu = milliseconds(duration), milliseconds(latency), number(row['CPUStartQPC'])
            if not length or not cpu:
                raise ValueError('unclocked display interval')
            kind = TYPES.get(row.get('FrameType', '').casefold(), 'unknown')
            groups[process, chain, layer].append((cpu*NS + delay*hz, length, kind))
            counts['displayed'] += 1
        except ValueError:
            counts['invalid'] += 1
    if not groups:
        raise ValueError('no measured display intervals for the selected process')
    summary = []
    for (process, chain, layer), rows in sorted(groups.items()):
        stats = summarize(rows, limit, hz, windows, target)
        stats.update(pid=process, chain=chain, display_layer=list(layer) or None)
        summary.append(stats)
    return {'qpc_hz': hz, 'threshold_ms': limit/1_000_000, 'other_pid': skipped,
            'not_displayed': counts['not_displayed'], 'invalid': counts['invalid'],
            'displayed': counts['displayed'], 'source_trace': trace, 'groups': summary,
            'display_to_game_frame': 'unknown', 'cause': 'unknown'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--opti', type=Path, help='OptiScaler log from the same process and capture')
    parser.add_argument('--from-end', type=int, default=1, help='1 = last OptiScaler session')
    parser.add_argument('--hz', type=int, help='capture machine QPC frequency in ticks/second')
    parser.add_argument('--pid', type=int, help='filter a single process ID')
    parser.add_argument('--threshold-ms', default='50', help='strict threshold for a long display interval')
    parser.add_argument('--base-fps', help='reference game FPS before frame generation')
    parser.add_argument('--multiplier', type=int, help='reference multiplier 1–8, requires --base-fps')
    parser.add_argument('--refresh-hz', help='optional ceiling for the reference display rate')
    args = parser.parse_args()
    try:
        if not 1 <= args.from_end <= 1000:
            raise ValueError('invalid session index')
        lines = HISTORY['opti_session'](args.opti, args.from_end) if args.opti else ()
        with args.csv.open(encoding='utf-8-sig', newline='') as stream:
            result = analyze(stream, lines, hz=args.hz, pid=args.pid, threshold=args.threshold_ms,
                             base_fps=args.base_fps, multiplier=args.multiplier, refresh_hz=args.refresh_hz)
        print(json.dumps(result, sort_keys=True, allow_nan=False, indent=2))
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f'display217: {error}')


if __name__ == '__main__':
    main()
