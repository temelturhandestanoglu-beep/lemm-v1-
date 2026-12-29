"""Offline #503 measurement. No integration with the game, menu, driver or release package."""
import argparse
import csv
import copy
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
REFERENCE = json.loads((HERE/'reference.json').read_text(encoding='utf8'))
BASE, REVIEW, SCHEMA = REFERENCE['sha'], REFERENCE['review_sha'], REFERENCE['schema']
MODES = {'off': 0, 'XeFG 2x': 1, 'XeFG dynamic': None}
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


def event_index(events, kind):
    require(isinstance(events, (list, tuple)), kind+' events')
    labels = {}
    for receipt in events:
        require(isinstance(receipt, dict), 'invalid '+kind+' event')
        key = receipt['event']
        require(isinstance(key, str) and key.strip() == key and key and key not in labels,
                'invalid or repeated '+kind+' event')
        labels[key] = receipt
    return labels


def matches_event(receipt, reason, frame, end, window):
    return (receipt and receipt.get('reason') == reason and
            type(receipt.get('input_id')) is int and receipt['input_id'] > 0 and
            receipt['input_id'] == frame.get('input_id') and
            type(receipt.get('qpc')) is int and frame['qpc'] <= receipt['qpc'] < end and
            (window is None or all(type(receipt[k]) is type(window[k]) and receipt[k] == window[k]
                                   for k in window.keys() & receipt.keys())))


def trace(path, pid, hz, fg, frames=None, events=(), window=None):
    """Join each generated Present to its Application interval, never to a total counter."""
    require(type(pid) is int and pid > 0 and type(hz) is int and 1000 <= hz <= 10**10, 'PID or QPC')
    require(fg in MODES, 'unsupported FG mode')
    stamps, extras = [], []
    shown = [0, 0]
    durations = []
    previous = 0
    groups, last_present = set(), 0
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = csv.DictReader(f, strict=True)
        cols = rows.fieldnames or []
        require(len(set(cols)) == len(cols) and {'ProcessID', 'SwapChainAddress', 'CPUStartQPC',
                'DisplayedTime', 'FrameType'} <= set(cols), 'expected PresentMon v2 with QPC and frame type')
        id_fields = [c for c in cols if c.casefold() == 'presentid']
        require(len(id_fields) <= 1, 'ambiguous PresentID')
        for r in rows:
            require(None not in r and None not in r.values() and int(r['ProcessID']) == pid, 'mixed or corrupt rows')
            chain = int(r['SwapChainAddress'], 16)
            groups.add((chain, r.get('LayerIndex'), r.get('VidPnSourceId')))
            require(len(groups) == 1 and chain > 0, 'isolate a single presentation chain')
            kind = r['FrameType'].casefold()
            require(kind in ('application', 'intel xess-fg'), 'unknown or repeated frame type')
            extra = kind != 'application'
            stamp = int(r['CPUStartQPC'])
            # A generated row may share the application's CPU clock, never the next one's.
            require(stamp > 0 and (stamp >= previous if extra else stamp > previous), 'QPC order')
            previous = stamp
            if id_fields:
                identifier = int(r[id_fields[0]])
                require(identifier > last_present, 'invalid or repeated PresentID')
                last_present = identifier
            if not extra:
                last_shown = shown.copy()
                stamps.append(stamp)
                extras.append(0)
            elif stamps:
                extras[-1] += 1
            if r['DisplayedTime'] != 'NA':
                require(0 < float(r['DisplayedTime']) < math.inf, 'display interval')
                if stamps:
                    shown[extra] += 1
                    durations.append(float(r['DisplayedTime']))
    require(len(stamps) >= 101, 'short recording')
    # Half-open range [first app, last app). Neither edge credits a partial interval.
    extras.pop()
    count = len(extras)
    presented_extra, displayed = sum(extras), sum(last_shown)
    presented = count+presented_extra
    seconds = (stamps[-1]-stamps[0])/hz
    require(89 <= seconds <= 91, 'not a 90 s capture')
    if fg == 'off':
        require(presented_extra == 0, 'FG reported while disabled')
    if frames is not None:
        require(len(frames) == count, 'missing frame evidence or partial interval')
    cuts = transitions = expected = missed = excess = longest = gap = dry = longest_dry = 0
    known = True
    generated = not_presented = unattributed = 0
    # A pasted skip label is not an SDK event. Join an independent provider event
    # to exactly one game interval. A transition spanning two needs two distinct receipts.
    require(window is None or isinstance(window, dict), 'event window')
    labels, used, reasons = event_index(events, 'provider'), set(), {}
    for i, submitted in enumerate(extras):
        frame = frames[i] if frames is not None else {}
        if frames is not None:
            require(type(frame['qpc']) is int and frame['qpc'] == stamps[i], 'evidence clock or frame order')
        # A provider can produce a frame that never gets a Present row. Only standalone
        # CSV diagnostics fall back to counting the XeSS-FG rows as observed production.
        actual = frame['generated'] if frames is not None and fg != 'off' else frame.get('generated', submitted)
        require(type(actual) is int and 0 <= actual <= 32, 'provider count')
        generated += actual
        not_presented += max(actual-submitted, 0)
        unattributed += max(submitted-actual, 0)
        target = MODES[fg]
        skip = frame.get('skip')
        if skip is not None:
            require(fg != 'off' and isinstance(skip, dict) and skip['reason'] in ('cut', 'transition')
                    and isinstance(skip['event'], str) and skip['event'].strip(), 'undocumented FG skip')
            name = skip['event'].strip()
            event = labels.get(name)
            if name in used:
                reasons.setdefault('skip_reuse', name)
            used.add(name)
            if (actual or submitted or
                    not matches_event(event, skip['reason'], frame, stamps[i+1], window)):
                reasons.setdefault('unverified_skip', name)
            cuts += skip['reason'] == 'cut'
            transitions += skip['reason'] == 'transition'
            target = 0
        elif target is None:
            target = frame.get('target_extra')
            if target is None:
                known = False
                continue
            require(type(target) is int and 0 <= target <= 32, 'dynamic SDK decision')
        elif 'target_extra' in frame:
            require(frame['target_extra'] == target, 'fixed target changed')
        expected += target
        missed += max(target-actual, 0)
        excess += max(actual-target, 0)
        gap = gap+1 if target and not actual else 0
        longest = max(longest, gap)
        dry = dry+1 if not actual and fg != 'off' else 0
        longest_dry = max(longest_dry, dry)
    if labels.keys() - used:
        reasons['unmatched_provider_event'] = len(labels.keys() - used)
    # A fixed 2x run must have enough actual 2x work to be comparable even if
    # *every* reference arm is equally starved. Dynamic and FG-off have no such invariant.
    if fg == 'XeFG 2x':
        if 100 * (count-cuts-transitions) < 99 * count:
            reasons['insufficient_generation_coverage'] = count-cuts-transitions
        if longest_dry > 2:
            reasons['generation_outage'] = longest_dry
    if not known:
        reasons['unknown_target'] = 'missing dynamic SDK decisions'
    elif fg == 'XeFG 2x' and not expected:
        reasons['no_opportunity'] = 'no eligible interval'
    if not_presented:
        reasons['generated_not_presented'] = not_presented
    if unattributed:
        reasons['unattributed_present'] = unattributed
    if missed:
        reasons['missing_generation'] = missed
    if excess:
        reasons['extra_generation'] = excess
    if not displayed:
        reasons['unverified_display'] = 'no verified display interval'
    ms = [1000*(b-a)/hz for a, b in zip(stamps, stamps[1:])]
    display = sorted(durations[:displayed])
    display_worst = display[-1] if display else None
    display_p99 = display[(99*displayed+99)//100-1] if display else 0
    display_p95 = display[(95*displayed+99)//100-1] if display else 0
    display_elapsed = math.fsum(display)
    if abs(display_elapsed - seconds*1000) > max(2*max(ms), 0.001*seconds*1000):
        reasons['incomplete_display_window'] = display_elapsed
    ordered = sorted(ms)
    worst = ms.index(ordered[-1])
    return dict(real=count, generated=generated, total=count+generated, presented=presented,
                production_source='provider' if frames is not None else 'present_rows',
                presented_generated=presented_extra, presented_fps=presented/seconds,
                displayed=displayed, displayed_real=last_shown[0], displayed_generated=last_shown[1],
                display_ratio=displayed/presented, displayed_fps=displayed/seconds,
                display_p95_ms=display_p95, display_p99_ms=display_p99, display_worst_ms=display_worst,
                display_elapsed_ms=display_elapsed, display_over50=sum(x>50 for x in display),
                display_low1_fps=1000/stats.mean(display[-((displayed+99)//100):]) if display else 0,
                generated_per_real=generated/count, expected_generated=expected if known else None,
                missed_generated=missed if known else None, excess_generated=excess if known else None,
                longest_missing=longest if known else None, longest_without_generation=longest_dry if known else None,
                cut_skips=cuts, transition_skips=transitions, reasons=reasons, blockers=list(reasons),
                seconds=seconds, first_qpc=stamps[0], end_qpc=stamps[-1], swap_chain=hex(chain),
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
            'revA', 'revB', 'revC', 'revD', 'revA2', 'oldA2', 'newA2', 'newAplain', 'newBplain']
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
            rows.append({**copy.deepcopy(EMPTY['run']), 'pair': p, 'tag': tag, 'context': dict(template['context']),
                         'sha': {'old': BASE, 'rev': REVIEW}.get(tag[:3], template['candidate_sha']),
                         'instrumented': not tag.endswith('plain'), 'ghost503': tag[3] in 'BDE',
                         'boiling': .2 if tag[3] in 'CDE' else 0})
    return dict(schema=SCHEMA, candidate_sha=template['candidate_sha'], context=template['context'],
                pairs=pairs, experiment=experiment, runs=rows)


def compare(rows, left, right, limits=TARGETS):
    pairs = [(r[left], r[right]) for r in rows]
    n = len(pairs)
    result = {'pairs': n, 'mean_delta_ms': stats.mean(b['mean_ms']-a['mean_ms'] for a, b in pairs),
              'more_over50_pairs': sum(b['over50'] > a['over50'] for a, b in pairs)}
    if 'expected_generated' in pairs[0][0]:
        result['more_display_over50_pairs'] = sum(b['display_over50'] > a['display_over50'] or
            (b['display_over50'] and b['display_worst_ms'] > 1.02*(a['display_worst_ms'] or 0))
            for a, b in pairs)
        result['paired_deltas'] = {k: [b[k]-a[k] if None not in (a[k], b[k]) else None for a, b in pairs]
                                   for k in ('real', 'generated', 'presented', 'displayed', 'expected_generated',
                                             'missed_generated', 'excess_generated', 'longest_missing',
                                             'longest_without_generation', 'cut_skips', 'transition_skips')}
    for metric, threshold in limits.items():
        sign = 1 if metric.endswith('p99_ms') else -1
        # A ratio with zero reference is not a valid comparison, even when both are zero.
        valid = all(a[metric] > 0 for a, b in pairs)
        loss = [sign*100*(b[metric]/a[metric]-1) for a, b in pairs if a[metric] > 0]
        if not valid:
            result[metric] = dict(within_limit=False, mean_abs_pct=0, upper95_pct=None, limit_pct=threshold,
                                  reason='zero reference')
            continue
        mean = stats.mean(loss)
        bound = mean + critical(n-1)*stats.stdev(loss)/math.sqrt(n) if n > 1 else None
        result[metric] = dict(paired_losses_pct=loss, mean_loss_pct=mean, worst_loss_pct=max(loss),
                              lower95_pct=2*mean-bound if n > 1 else None,
                              upper95_pct=bound, limit_pct=threshold, mean_abs_pct=stats.mean(map(abs, loss)),
                              within_limit=n >= 5 and bound <= threshold)
    return result


def coverage(row, metrics, proof):
    """Verify a dense external trace. Never promote rendering commands or log samples to GPU work."""
    active = row['ghost503']
    window = row['window']
    require(isinstance(window, dict) and window == proof['window'], 'unmatched evidence window')
    require(window['sha'] == row['sha'] and window['path'] == row['context']['nr_path'] and
            window['nr_position'] == row['context']['nr_position'] and
            all(window[k] == row[k] for k in ('pid', 'qpc_hz')) and
            all(window[k] == metrics[k] for k in ('first_qpc', 'end_qpc', 'swap_chain')), 'window identity')
    require(all(isinstance(window[k], str) and window[k].strip() for k in ('session', 'fence_id')) and
            type(window['generation']) is int and window['generation'] > 0, 'session, fence or generation')
    require(proof['boiling'] == row['boiling'] and proof['ghost503'] is active, 'filter workload')
    totals = dict.fromkeys(COUNTS + REASONS + ['submitted', 'completed', 'changed_pixels', 'network_calls',
                                             'completed_after_end'], 0)
    last_id = last_serial = 0
    signals, observations = [], []
    resets = event_index(proof.get('reset_events', ()), 'reset')
    seen_resets = set()
    gap = longest_gap = 0
    reasons = metrics['reasons']
    for i, frame in enumerate(proof['frames']):
        for k in window.keys() & frame.keys():
            require(frame[k] == window[k], 'mixed proof '+k)
        identity = frame['input_id']
        require(type(identity) is int and identity > 0 and (not i or identity == last_id+1),
                'input identity gap, repeat or reversal')
        last_id = identity
        if frame['boiling'] != row['boiling']:
            reasons.setdefault('boiling_mismatch', identity)
        if type(frame['source_id']) is not int or frame['source_id'] != identity:
            reasons.setdefault('wrong_source', identity)
        calls = frame['network_calls']
        require(type(calls) is int and calls >= 0, 'network workload')
        totals['network_calls'] += calls
        if not calls:
            reasons.setdefault('no_model_call', identity)
        if not active:
            require(not any(frame.get(k) for k in ('recorded', 'submitted', 'completed', 'history',
                                                   'changed_pixels', 'with_boil')), 'unexpected filter work')
            continue
        totals['calls'] += 1
        for k in COUNTS[1:]:
            require(type(frame[k]) is bool, 'bad frame flag '+k)
            totals[k] += frame[k]
        reason = frame['reason']
        require(reason in REASONS+[None] and (reason is None) == frame['history'], 'missing reset reason')
        gap = 0 if frame['history'] else gap + 1
        longest_gap = max(longest_gap, gap)
        event = frame.get('reset_event')
        if reason:
            totals[reason] += 1
            if reason not in ('cut', 'rebuild') or not isinstance(event, str) or not event.strip():
                reasons.setdefault('unexplained_history_loss', identity)
            else:
                if event in seen_resets:
                    reasons.setdefault('reset_reuse', identity)
                seen_resets.add(event)
                end = proof['frames'][i+1]['qpc'] if i+1 < metrics['real'] else window['end_qpc']
                if not matches_event(resets.get(event), reason, frame, end, window):
                    reasons.setdefault('unverified_reset', identity)
        elif event is not None:
            reasons.setdefault('unexpected_reset', identity)
        if not (frame['history'] <= frame['recorded'] <= frame['silver'] <= frame['eligible'] <= frame['depth']):
            reasons.setdefault('inconsistent_stages', identity)
        if not frame['recorded'] and reason != 'cut':
            reasons.setdefault('unrecorded_503', identity)
        if frame['with_boil'] != (frame['recorded'] and bool(row['boiling'])):
            reasons.setdefault('boiling_mismatch', identity)
        # Serials belong to this proof's fence, not a global count (other passes may signal it).
        signal, completed, observed = (frame[k] for k in ('submitted', 'completed', 'completed_qpc'))
        require(all(type(v) is int and 0 <= v < 2**64-1 for v in (signal, completed, observed)),
                'invalid serial, observation or device loss')
        if bool(signal) != frame['recorded']:
            reasons.setdefault('submission_mismatch', identity)
        if signal:
            require(signal > last_serial, 'reused or reversed submission serial')
            last_serial = signal
            signals.append((frame['qpc'], signal))
            totals['submitted'] += 1
            if completed < signal or observed < frame['qpc']:
                reasons.setdefault('incomplete_503', identity)
            else:
                totals['completed'] += 1
                observations.append((observed, completed))
                totals['completed_after_end'] += observed >= window['end_qpc']
        else:
            require(not completed and not observed, 'completion without submission')
        pixels = frame['changed_pixels']
        if pixels is None:
            continue  # A separate image probe may only sample selected completed frames.
        require(type(pixels) is int and pixels >= 0, 'changed pixel count')
        if pixels and not (signal and completed >= signal and frame['history']):
            reasons.setdefault('unattributed_pixels', identity)
        totals['changed_pixels'] += pixels
    # Several jobs can be covered by one observation. A fence cannot cover a
    # future input, go backwards, or inherit credit from another generation.
    next_signal = previous = 0
    for observed, completed in sorted(observations):
        while next_signal < len(signals) and signals[next_signal][0] <= observed:
            next_signal += 1
        if completed < previous or (next_signal < len(signals) and completed >= signals[next_signal][1]):
            reasons.setdefault('inconsistent_fence', observed)
        previous = completed
    metrics['network_per_real'] = totals['network_calls']/metrics['real']
    metrics['verified'] = totals
    if resets.keys() - seen_resets:
        reasons['unmatched_reset_event'] = len(resets.keys() - seen_resets)
    counters = row['counters']
    if active:
        # Relative comparisons alone let equally starved B and D arms look healthy.
        metrics['longest_without_history'] = longest_gap
        if 100 * totals['history'] < 99 * metrics['real']:
            reasons['insufficient_history_coverage'] = totals['history']
        if longest_gap > 2:
            reasons['history_outage'] = longest_gap
        if not totals['history'] or not totals['completed']:
            reasons['no_verified_history'] = totals['history']
        if not totals['changed_pixels']:
            reasons['no_changed_pixels'] = 0
        if counters or row['instrumented']:
            require(isinstance(counters, dict) and set(counters) == {window['path']}, 'ambiguous counter source')
            c = counters[window['path']]
            for name in COUNTS + REASONS + [k for k in ('submitted', 'completed') if k in c]:
                if name in REASONS and row['tag'].startswith('old') and name not in c:
                    continue
                if type(c.get(name)) is not int or c[name] != totals[name]:
                    reasons['counter_'+name] = f'{c.get(name)} vs {totals[name]}'
    else:
        require(not counters, 'off counters must not carry over')
    if row['instrumented']:
        t = row['telemetry']
        for name in ('submitted', 'completed', 'changed_pixels', 'network_calls'):
            key = name+'_503' if name in ('submitted', 'completed') else name
            if type(t.get(key)) is not int or t[key] != totals[name]:
                reasons[key] = f'{t.get(key)} vs {totals[name]}'
    return {k: totals[k]/metrics['real'] for k in COUNTS[1:]+['submitted','completed']} if active else {}


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def measure_run(folder, row, expected, kind, seen):
    tag = expected['tag']
    for field in ('pair', 'tag', 'sha', 'context', 'instrumented', 'ghost503', 'boiling'):
        require(type(row[field]) is type(expected[field]) and row[field] == expected[field],
                f'{tag} unmatched {field}')
    for flag in ('same_context_verified', 'app_clock_verified', 'real_model_and_history_ready'):
        require(row[flag] is True, f'{tag} unverified {flag}')
    require(number(row['settle_seconds']) and row['settle_seconds'] >= 3, f'{tag} warmup')
    file = folder/row['csv']
    file_id = digest(file.read_bytes())
    require(file_id not in seen, f'{tag} duplicated capture')
    seen.add(file_id)
    raw = (folder/row['proof']).read_bytes()
    proof = json.loads(raw)
    require(proof['kind'] == kind and proof['schema'] == SCHEMA, 'proof type or schema mismatch')
    metrics = trace(file, row['pid'], row['qpc_hz'], row['context']['fg'], proof['frames'],
                    proof.get('provider_events', ()), proof['window'])
    metrics.update(csv_sha256=file_id, proof_sha256=digest(raw), window=row['window'],
                   counters=row['counters'], telemetry=row['telemetry'])
    metrics['coverage'] = coverage(row, metrics, proof)
    w = row['window']
    window_id = tuple(w[k] for k in ('session','path','generation','pid','swap_chain','first_qpc','end_qpc'))
    require(window_id not in seen, 'duplicated window')
    seen.add(window_id)
    reasons = metrics['reasons']
    for flag, wanted in [('limit_masked', False), ('image_verified', True), ('latency_verified', True),
                         ('recurring_new_stutter', False)]:
        if row[flag] is not wanted:
            reasons[flag] = f'expected {wanted}'
    if row['instrumented']:
        t = row['telemetry']
        for field in EMPTY['run']['telemetry']:
            if field == 'warm_503_gpu_ms' and (not row['ghost503'] or tag == 'labE'):
                continue  # No stand-alone dispatch.
            if not number(t.get(field)):
                reasons[field] = f'missing {field}'
        if (t['warm_nr_gpu_ms'] == 0 or t['peak_memory_mib'] == 0 or
                (row['ghost503'] and tag != 'labE' and t['warm_503_gpu_ms'] == 0) or
                ((row['ghost503'] or row['boiling']) and t['warm_filter_gpu_ms'] == 0)):
            reasons['no_gpu_sample'] = 'no GPU sample'
    metrics['blockers'] = list(reasons)
    return metrics


def assess(data, comparisons, left, right, limits, reasons):
    name = right+'-'+left
    report = comparisons[name] = compare(data, left, right, limits)
    for metric in limits:
        if not report[metric]['within_limit']:
            reasons.setdefault(metric, []).append(name+' outside limit or insufficient pairs')
    if report['more_display_over50_pairs'] >= 2:
        reasons.setdefault('display_stalls', []).append(name+' repeated additional display stalls')
    if report['more_over50_pairs'] >= 2:
        reasons.setdefault('stalls', []).append(name+' repeated additional stalls')
    for i, pair in enumerate(data, 1):
        a, b = pair[left], pair[right]
        if a['coverage'] and b['coverage']:
            for field in ('eligible', 'silver', 'recorded', 'submitted', 'completed', 'history'):
                if b['coverage'][field] < a['coverage'][field]:
                    reasons.setdefault('reduced_'+field, []).append(f'{i}/{name} reduced {field}')
        if not math.isclose(a['network_per_real'], b['network_per_real'], rel_tol=0,
                            abs_tol=1/min(a['real'], b['real'])):
            reasons.setdefault('network_workload', []).append(f'{i}/{name} changed network workload')


def analyze(doc, folder):
    ctx = doc['context']
    require(set(ctx) == set(EMPTY['context']) and all(v not in (None, '') for v in ctx.values()), 'incomplete context')
    require(doc['schema'] == SCHEMA and type(ctx['hardware']) is bool, 'schema or evidence type')
    kind = 'hardware' if ctx['hardware'] else 'synthetic'
    require(ctx['real_depth'] is True and ctx['nr_path'] in ('SR', 'Present') and
            ctx['model'] == 'Silver Optimized' and ctx['sade'] == 2 and ctx['cpu_or_gpu_bound'] in ('CPU', 'GPU')
            and type(ctx['vsync']) is bool and number(ctx['fps_limit']), 'different workload or no real depth')
    require(not re.search('warp|lavapipe|llvmpipe|swiftshader|software', ctx['gpu'], re.I), 'software adapter')
    if ctx['hardware']:
        require(not re.search('fixture|test adapter|synthetic', ctx['gpu'], re.I), 'test adapter')
    for key in ['model_sha256', 'profile_sha256_excluding_filters']:
        require(re.fullmatch('[0-9a-f]{64}', ctx[key]), 'need verified '+key)
    require(doc['candidate_sha'] not in (BASE, REVIEW) and re.fullmatch('[0-9a-f]{40}', doc['candidate_sha']),
            'candidate SHA')
    require(type(doc['experiment']) is bool, 'experiment flag')
    expected = plan(doc, doc['pairs'], doc['experiment'])['runs']
    data = [{} for _ in range(doc['pairs'])]
    seen, reasons, experiment = set(), {}, {}
    # Keep the product order and pair identity even when an experiment never ran.
    primary = [r for r in doc['runs'] if r['tag'] != 'labE']
    product_plan = [r for r in expected if r['tag'] != 'labE']
    require(len(primary) == len(product_plan), 'missing paired runs')
    jobs = list(zip(primary, product_plan))
    if doc['experiment']:
        if [(r['pair'], r['tag']) for r in doc['runs']] != [(r['pair'], r['tag']) for r in expected]:
            experiment['experiment_order'] = ['missing or out-of-order E runs']
        else:
            jobs.extend((r, t) for r, t in zip(doc['runs'], expected) if t['tag'] == 'labE')
    else:
        require(len(primary) == len(doc['runs']), 'unexpected E run')
    for row, target in jobs:
        tag, pair = target['tag'], target['pair']
        key = f'{pair}/{tag}'
        issues = experiment if tag == 'labE' else reasons
        try:
            metrics = measure_run(folder, row, target, kind, seen)
        except (OSError, KeyError, TypeError, ValueError, csv.Error) as exc:
            if tag != 'labE':
                raise
            issues.setdefault('experiment_input', []).append(f'{key} {exc}')
            continue
        for name, detail in metrics['reasons'].items():
            issues.setdefault(name, []).append(f'{key} {name} {detail}')
        data[pair-1][tag] = metrics

    comparisons = {}
    limits = dict(TARGETS, total_fps=1, presented_fps=1, display_ratio=1, display_p99_ms=2,
                  display_low1_fps=2, displayed_fps=1)
    if ctx['fg'] == 'XeFG 2x':
        limits['generated_per_real'] = 1
    controls = [('oldA', 'oldA2'), ('revA', 'revA2'), ('newA', 'newA2')]
    for left, right in controls:
        assess(data, comparisons, left, right, limits, reasons)
    # A/A noise can tighten the new ratio limits, never loosen the existing FPS/time limits.
    noise = {m: max(comparisons[b+'-'+a][m]['mean_abs_pct'] for a, b in controls) for m in limits}
    for metric, value in noise.items():
        if value > limits[metric]:
            reasons.setdefault('aa_noise_'+metric, []).append(f'A/A {metric} noise exceeds limit')
    for metric in ('display_ratio', 'generated_per_real'):
        if metric in limits:
            limits[metric] = min(limits[metric], noise[metric])
    for prefix in ('old', 'rev'):
        for variant in 'ABCD':
            assess(data, comparisons, prefix+variant, 'new'+variant, limits, reasons)
        for a, b in [('A', 'B'), ('C', 'D')]:
            comparisons[prefix+b+'-'+prefix+a] = compare(data, prefix+a, prefix+b, limits)
    for left, right in [('newA', 'newB'), ('newC', 'newD'), ('newAplain', 'newBplain'),
                        ('newAplain', 'newA'), ('newBplain', 'newB')]:
        assess(data, comparisons, left, right, limits, reasons)
    if doc['experiment'] and all('labE' in pair for pair in data):
        assess(data, comparisons, 'newD', 'labE', limits, experiment)
        for metric in TARGETS:
            result = comparisons['labE-newD'][metric]
            result['benefit_above_noise'] = (len(data) >= 5 and result['upper95_pct'] is not None and
                                              result['upper95_pct'] < -noise[metric])
        if not comparisons['labE-newD']['fps']['benefit_above_noise']:
            experiment.setdefault('unproven_benefit', []).append('E-D not above A/A noise')
    blockers = [message for messages in reasons.values() for message in messages]
    return dict(schema=SCHEMA, reference_sha=BASE, review_sha=REVIEW, candidate_sha=doc['candidate_sha'], context=ctx, pairs=data,
                evidence_kind=kind, hardware_accepted=ctx['hardware'] and not reasons,
                aa_noise_pct=noise, comparisons=comparisons, reasons=reasons, blockers=blockers,
                experiment_reasons=experiment, experiment_accepted=doc['experiment'] and not experiment and not reasons,
                cell_within_limits=not reasons)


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
            s.add_argument('fg', choices=MODES)
            s.add_argument('--proof', type=Path)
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
        proof = read(a.proof) if a.proof else {}
        if a.proof:
            require(isinstance(proof, dict) and isinstance(proof.get('frames'), list), 'proof frames')
        result = trace(a.file, a.pid, a.hz, a.fg, proof['frames'] if a.proof else None,
                       proof.get('provider_events', ()), proof.get('window'))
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
