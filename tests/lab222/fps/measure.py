"""Offline #503 measurement. No integration with the game, menu, driver or release package."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics as stats
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
BASE = json.loads((HERE/'reference.json').read_text(encoding='utf8'))['sha']
EMPTY = json.loads((HERE/'empty.json').read_text(encoding='utf8'))
COUNTS = 'calls depth eligible silver recorded history with_boil'.split()
REASONS = 'blocked unconfirmed declined cut gap setting rebuild'.split()
TARGETS = {'fps': 1, 'low1_fps': 2, 'p99_ms': 2}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def profile(data, condition):
    # Patch two keys only. Preserve comments, BOM, unrelated sections and original line endings.
    require(condition in ('A', 'B', 'C', 'D'), 'E is lab-only and cannot be activated by INI')
    require(b'\x00' not in data, 'use an ASCII-compatible INI')
    bom = data[:3] if data.startswith(b'\xef\xbb\xbf') else b''
    lines = data[len(bom):].splitlines(keepends=True)
    sep = b'\r\n' if b'\r\n' in data else b'\n'
    headers = [(i, m[1].strip().lower()) for i, line in enumerate(lines)
               if (m := re.match(rb'^\s*\[([^\]]+)\]', line))]
    targets = [i for i, name in headers if name == b'dlssnr']
    require(len(targets) == 1, 'expected one [DlssNr] section')
    start = targets[0]
    end = next((i for i, name in headers if i > start), len(lines))
    add = []
    for key, value in ((b'MochizukiGhost503', b'true' if condition in 'BD' else b'false'),
                       (b'MochizukiBoilFilter', b'0.2' if condition in 'CD' else b'0')):
        matches = [i for i in range(start+1, end)
                   if lines[i].partition(b'=')[0].strip().lower() == key.lower()]
        require(len(matches) < 2, 'duplicate filter option')
        line = key + b'=' + value + sep
        if matches:
            lines[matches[0]] = line
        else:
            add.append(line)
    if not lines[start].endswith(b'\n'):
        lines[start] += sep
    return bom + b''.join(lines[:start+1] + add + lines[start+1:])


def replace(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        if path.exists():
            os.chmod(tmp, path.stat().st_mode)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def backup_path(ini):
    require((ini.is_file() or not ini.exists()) and ini.suffix.lower() == '.ini' and not ini.is_symlink(), 'use a test INI file')
    return ini.with_name(ini.name + '.fps222.bak')


def restore(ini):
    backup = backup_path(ini)
    require(not backup.is_symlink(), 'invalid backup file')
    original = backup.read_bytes()
    profile(original, 'A')  # Reject an empty or malformed backup.
    replace(ini, original)
    require(ini.read_bytes() == original, 'restore failed, keep the backup')
    backup.unlink()


def run(ini, condition, command):
    backup = backup_path(ini)
    if backup.exists():
        raise FileExistsError(f'restore previous backup first: {backup}')
    original = ini.read_bytes()
    edited = profile(original, condition)
    with backup.open('xb') as f:  # Refuse an unfinished run, even after a power interruption.
        f.write(original)
        f.flush()
        os.fsync(f.fileno())
    try:
        require(backup.read_bytes() == original, 'backup failed')
        replace(ini, edited)
        print('profile_sha256_excluding_filters', digest(profile(original, 'A')), flush=True)
        if command:
            subprocess.run(command, check=True)
        else:
            input('Start the game now. Press Enter only after the game exits. ')
    finally:
        restore(ini)


def capture(exe, pid, output):
    import ctypes
    require(os.name == 'nt' and pid > 0 and not output.exists(), 'use Windows, a live PID and a new CSV')
    hz = ctypes.c_int64()
    require(ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(hz)), 'QPC unavailable')
    print(f'pid={pid} qpc_hz={hz.value} settling 3 s, tracking 90 s', flush=True)
    time.sleep(3)
    subprocess.run([str(exe.resolve()), '--process_id', str(pid), '--v2_metrics', '--qpc_time',
                    '--track_frame_type', '--timed', '90', '--terminate_after_timed',
                    '--output_file', str(output.resolve())], check=True)
    require(output.is_file(), 'PresentMon did not create the CSV')


def trace(path, pid, hz, fg):
    require(type(pid) is int and pid > 0 and type(hz) is int and 1000 <= hz <= 10**10, 'PID or QPC')
    require(fg in ('off', 'XeFG 2x'), 'unsupported FG mode')
    stamps = []
    generated = shown = 0
    groups = set()
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = csv.DictReader(f, strict=True)
        cols = rows.fieldnames or []
        require(len(set(cols)) == len(cols) and {'ProcessID', 'SwapChainAddress', 'CPUStartQPC',
                'DisplayedTime', 'FrameType'} <= set(cols), 'expected PresentMon v2 with QPC and frame type')
        for r in rows:
            require(None not in r and None not in r.values() and int(r['ProcessID']) == pid, 'mixed or corrupt rows')
            groups.add((int(r['SwapChainAddress'], 16), r.get('LayerIndex'), r.get('VidPnSourceId')))
            require(len(groups) == 1 and int(r['SwapChainAddress'], 16) > 0, 'isolate a single presentation chain')
            kind = r['FrameType'].casefold()
            require(kind in ('application', 'intel xess-fg'), 'unknown or repeated frame type')
            if kind == 'application':
                stamp = int(r['CPUStartQPC'])
                require(stamp > 0 and (not stamps or stamp > stamps[-1]), 'application clock reversed or repeated')
                if stamps:
                    last_counts = generated, shown
                stamps.append(stamp)
            elif stamps:
                generated += 1
            if stamps and r['DisplayedTime'] != 'NA':
                require(0 < float(r['DisplayedTime']) < math.inf, 'display interval')
                shown += 1
    require(len(stamps) >= 101, 'short recording')
    # Half-open range [first app, last app), omitting unmatched leading/trailing generated frames.
    generated, shown = last_counts
    count = len(stamps)-1
    seconds = (stamps[-1]-stamps[0])/hz
    require(89 <= seconds <= 91, 'not a 90 s capture')
    require(generated == 0 if fg == 'off' else 0 < generated <= count, 'FG count disagrees with fixed mode')
    ms = [1000*(b-a)/hz for a, b in zip(stamps, stamps[1:])]
    ordered = sorted(ms)
    worst = ms.index(ordered[-1])
    return dict(real=count, generated=generated, total=count+generated, displayed=shown, seconds=seconds,
                fps=count/seconds, total_fps=(count+generated)/seconds, generated_fps=generated/seconds,
                mean_ms=1000*seconds/count, median_ms=stats.median(ms),
                p95_ms=ordered[(95*count+99)//100-1], p99_ms=ordered[(99*count+99)//100-1],
                low1_fps=1000/stats.mean(ordered[-((count+99)//100):]), worst_ms=ms[worst],
                worst_end_seconds=(stamps[worst+1]-stamps[0])/hz, over50=sum(x > 50 for x in ms))


def log_deltas(lines):
    # Differences between two log samples, never extrapolate to include unobserved frames.
    starts, lasts, result = {}, {}, {}
    for line in lines:
        if 'LemmyGhost503 path=' not in line:
            continue
        path, tail = line.split('LemmyGhost503 path=', 1)[1].split(' ', 1)
        require(path in ('SR', 'Present'), 'unknown NR path')
        values = {k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', tail) if k in COUNTS + REASONS}
        require(all(k in values for k in COUNTS), 'partial counters')
        if path in lasts:
            prev = lasts[path]
            require(prev.keys() == values.keys() and values['calls'] > prev['calls'] and
                    all(values[k] >= v for k, v in prev.items()), 'counter reset, split log by session')
            result[path] = {k: v-starts[path][k] for k, v in values.items()}
        else:
            starts[path] = values
        lasts[path] = values
    require(result, 'need two snapshots within one enabled epoch')
    return result


def critical(df):
    # Student t, one-sided 95%. Substitute t = sqrt(df) tan(theta) and integrate cos^(df-1).
    def integral(theta):
        n = df-1
        x, c = math.sin(theta), math.cos(theta)
        value = x if n % 2 else theta
        for k in range(2+n%2, n+1, 2):
            value = (x*c**(k-1) + (k-1)*value)/k
        return value
    lo, hi = 0., math.pi/2
    target = .9*integral(hi)
    for _ in range(54):
        mid = (lo+hi)/2
        if integral(mid) < target:
            lo = mid
        else:
            hi = mid
    return math.sqrt(df)*math.tan(hi)


def order(pair, experiment):
    tags = ['oldA', 'newA', 'oldB', 'newB', 'oldC', 'newC', 'oldD', 'newD',
            'oldA2', 'newA2', 'newAplain', 'newBplain']
    if experiment:
        tags.append('labE')
    shift = (pair-1)//2 % len(tags)
    tags = tags[shift:] + tags[:shift]
    return tags if pair % 2 else list(reversed(tags))


def plan(template, pairs, experiment):
    require(type(pairs) is int and 1 <= pairs <= 100, 'pair count')
    rows = []
    for p in range(1, pairs+1):
        for tag in order(p, experiment):
            rows.append({**EMPTY['run'], 'pair': p, 'tag': tag, 'context': template['context'],
                         'sha': BASE if tag.startswith('old') else template['candidate_sha'],
                         'instrumented': not tag.endswith('plain'), 'ghost503': tag[3] in 'BDE',
                         'boiling': .2 if tag[3] in 'CDE' else 0})
    return dict(candidate_sha=template['candidate_sha'], context=template['context'],
                pairs=pairs, experiment=experiment, runs=rows)


def compare(rows, left, right):
    pairs = [(r[left], r[right]) for r in rows]
    n = len(pairs)
    result = {'pairs': n, 'mean_delta_ms': stats.mean(b['mean_ms']-a['mean_ms'] for a, b in pairs),
              'more_over50_pairs': sum(b['over50'] > a['over50'] for a, b in pairs)}
    for metric, threshold in TARGETS.items():
        sign = 1 if metric == 'p99_ms' else -1
        loss = [sign*100*(b[metric]/a[metric]-1) for a, b in pairs]
        mean = stats.mean(loss)
        bound = mean + critical(n-1)*stats.stdev(loss)/math.sqrt(n) if n > 1 else None
        result[metric] = dict(paired_losses_pct=loss, mean_loss_pct=mean, worst_loss_pct=max(loss),
                              lower95_pct=2*mean-bound if n > 1 else None,
                              upper95_pct=bound, limit_pct=threshold, mean_abs_pct=stats.mean(map(abs, loss)),
                              within_limit=n >= 5 and bound <= threshold)
    return result


def coverage(row):
    counters = row['counters']
    if not row['ghost503']:
        require(not counters, 'off counters must not carry over')
        return {}
    require(isinstance(counters, dict) and row['context']['nr_path'] in counters, 'missing enabled epoch')
    require(set(counters) <= {'SR', 'Present'}, 'counter source')
    for c in counters.values():
        require(all(type(v) is int and v >= 0 for v in c.values()), 'bad counter')
        require(0 < c['history'] <= c['recorded'] <= c['silver'] <= c['eligible'] <= c['depth'] <= c['calls'],
                'inconsistent #503 coverage')
        require(c['with_boil'] == (c['recorded'] if row['boiling'] else 0), 'Boiling state mismatch')
        if not row['tag'].startswith('old') or any(k in c for k in REASONS):
            require(sum(c[k] for k in REASONS) + c['history'] == c['calls'], 'missing reset reasons')
    require(len(counters) == 1, 'isolate SR and Present epochs')
    c = counters[row['context']['nr_path']]
    return {k: c[k]/c['calls'] for k in COUNTS[1:]}


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def analyze(doc, folder):
    ctx = doc['context']
    require(set(ctx) == set(EMPTY['context']) and all(v not in (None, '') for v in ctx.values()), 'incomplete context')
    require(ctx['hardware'] is True and ctx['real_depth'] is True and
            ctx['nr_path'] in ('SR', 'Present') and ctx['model'] == 'Silver Optimized' and ctx['sade'] == 2 and
            ctx['cpu_or_gpu_bound'] in ('CPU', 'GPU') and type(ctx['vsync']) is bool and
            number(ctx['fps_limit']), 'different workload or no real depth')
    require(not re.search('warp|lavapipe|llvmpipe|swiftshader|software', ctx['gpu'], re.I), 'software adapter')
    for key in ['model_sha256', 'profile_sha256_excluding_filters']:
        require(re.fullmatch('[0-9a-f]{64}', ctx[key]), 'need verified '+key)
    require(doc['candidate_sha'] != BASE and re.fullmatch('[0-9a-f]{40}', doc['candidate_sha']), 'candidate SHA')
    require(type(doc['experiment']) is bool, 'experiment flag')
    expected = plan(doc, doc['pairs'], doc['experiment'])['runs']
    require(len(expected) == len(doc['runs']), 'missing paired runs')
    data = [{} for _ in range(doc['pairs'])]
    seen, blockers = set(), []
    for row, target in zip(doc['runs'], expected):
        tag, pair = target['tag'], target['pair']
        key = f'{pair}/{tag}'
        for field in ('pair', 'tag', 'sha', 'context', 'instrumented', 'ghost503', 'boiling'):
            require(row[field] == target[field], f'{key} unmatched {field}')
        for flag in ('same_context_verified', 'app_clock_verified', 'real_model_and_history_ready'):
            require(row[flag] is True, f'{key} unverified {flag}')
        require(number(row['settle_seconds']) and row['settle_seconds'] >= 3, f'{key} warmup')
        for flag, wanted in [('limit_masked', False), ('image_verified', True), ('latency_verified', True),
                             ('recurring_new_stutter', False)]:
            if row[flag] is not wanted:
                blockers.append(f'{key} {flag}')
        file = folder/row['csv']
        file_id = digest(file.read_bytes())
        require(file_id not in seen, f'{key} duplicated capture')
        seen.add(file_id)
        metrics = trace(file, row['pid'], row['qpc_hz'], ctx['fg'])
        active = row['ghost503']
        metrics.update(csv_sha256=file_id, counters=row['counters'], telemetry=row['telemetry'])
        if row['instrumented']:
            metrics['coverage'] = coverage(row)
            t = row['telemetry']
            for field in EMPTY['run']['telemetry']:
                if field == 'warm_503_gpu_ms' and (not active or tag == 'labE'):
                    continue  # No stand-alone dispatch.
                if not number(t[field]) or (field in ('completed_503', 'changed_pixels', 'network_calls')
                                            and type(t[field]) is not int):
                    blockers.append(f'{key} missing {field}')
            for field in ('completed_503', 'changed_pixels'):
                if number(t[field]) and bool(t[field]) != active:
                    blockers.append(f'{key} unexpected {field}')
            if number(t['network_calls']):
                metrics['network_per_real'] = t['network_calls']/metrics['real']
                if not t['network_calls']:
                    blockers.append(f'{key} no network')
            if (t['warm_nr_gpu_ms'] == 0 or (active and tag != 'labE' and t['warm_503_gpu_ms'] == 0) or t['peak_memory_mib'] == 0 or
                    ((active or row['boiling']) and t['warm_filter_gpu_ms'] == 0)):
                blockers.append(f'{key} no GPU sample')
        data[pair-1][tag] = metrics

    comparisons = {}
    for left, right in [('oldA', 'oldA2'), ('newA', 'newA2'), ('oldA', 'newA'), ('oldB', 'newB'),
                        ('oldC', 'newC'), ('oldD', 'newD'), ('oldA', 'oldB'), ('oldC', 'oldD'),
                        ('newA', 'newB'), ('newC', 'newD'), ('newAplain', 'newBplain'),
                        ('newAplain', 'newA'), ('newBplain', 'newB')] + ([('newD', 'labE')] if doc['experiment'] else []):
        name = right+'-'+left
        comparison = comparisons[name] = compare(data, left, right)
        if name in ('oldB-oldA', 'oldD-oldC', 'labE-newD'):
            continue  # Reference cost and experiment are descriptive only.
        if not all(comparison[m]['within_limit'] for m in TARGETS):
            blockers.append(name+' outside limit or insufficient pairs')
        if comparison['more_over50_pairs'] >= 2:
            blockers.append(name+' repeated additional stalls')
        for i, pair in enumerate(data, 1):
            a, b = pair[left], pair[right]
            if a.get('coverage') and b.get('coverage'):
                for field in ('eligible', 'silver', 'recorded', 'history'):
                    if b['coverage'][field] < a['coverage'][field]:
                        blockers.append(f'{i}/{name} reduced {field}')
            if 'network_per_real' in a and 'network_per_real' in b:
                if not math.isclose(a['network_per_real'], b['network_per_real'], abs_tol=1/min(a['real'], b['real'])):
                    blockers.append(f'{i}/{name} changed network workload')

    if doc['experiment']:
        for metric in TARGETS:
            result = comparisons['labE-newD'][metric]
            noise = comparisons['newA2-newA'][metric]['mean_abs_pct']
            result['benefit_above_noise'] = (len(data) >= 5 and result['upper95_pct'] < -noise)
    return dict(reference_sha=BASE, candidate_sha=doc['candidate_sha'], context=ctx, pairs=data,
                comparisons=comparisons, blockers=blockers, cell_within_limits=not blockers)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    for name in ('plan', 'run', 'restore', 'capture', 'log', 'trace', 'analyze'):
        s = sub.add_parser(name)
        s.add_argument('file', type=Path)
        if name == 'plan':
            s.add_argument('--pairs', type=int, default=5)
            s.add_argument('--experiment', action='store_true')
        if name == 'run':
            s.add_argument('condition', choices=list('ABCD'))
            s.add_argument('command', nargs=argparse.REMAINDER)
        if name in ('capture', 'trace'):
            s.add_argument('pid', type=int)
        if name == 'capture':
            s.add_argument('output', type=Path)
        if name == 'trace':
            s.add_argument('hz', type=int)
            s.add_argument('fg', choices=['off', 'XeFG 2x'])
    a = p.parse_args()
    if a.action == 'run':
        return run(a.file, a.condition, a.command)
    if a.action == 'restore':
        return restore(a.file)
    if a.action == 'capture':
        return capture(a.file, a.pid, a.output)
    if a.action == 'log':
        with a.file.open(encoding='utf8', errors='replace') as f:
            result = log_deltas(f)
    if a.action == 'trace':
        result = trace(a.file, a.pid, a.hz, a.fg)
    if a.action == 'plan':
        result = plan(read(a.file), a.pairs, a.experiment)
    if a.action == 'analyze':
        result = analyze(read(a.file), a.file.resolve().parent)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 2 if result.get('blockers') else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError, ValueError, csv.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f'Invalid measurement: {exc}')
