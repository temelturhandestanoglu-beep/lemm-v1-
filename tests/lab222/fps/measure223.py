"""2.1.23 paired halo workloads. Offline analysis only, alongside the #503 lab."""
import argparse
import copy
import csv
import importlib.util
import json
import math
from pathlib import Path
import re
import statistics as stats
import sys

HERE = Path(__file__).resolve().parent
# Keep the historical analyzer's reference, 2x rules and CLI unchanged.
spec = importlib.util.spec_from_file_location('lab223', HERE / 'measure.py')
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)
lab.MODES['XeFG 3x'] = 2
require = lab.require
BASE = '63312fbb6eed0e4ce8f803119dc171c88f5ac9be'
DLL = '55b94fa4fd2169576a98a8f333426c404673ed09457b869e372a6688e8a0511b'
RUNTIME = '93fc675b455c08ec24f3d23d6461a54ef9934216a76e3d6962628eeea16badc2'
# Installed model packs opened by nr_runtime.cpp. Require the active model, not its menu label
# or the base .bin when Optimized actually opens a prepared .nrb.
WEIGHTS = {
    'Silver Optimized':'b9825303819d493e6ee007675ddef382f0326952570595a1b9b56084e0b3b649',
    'Silver':'2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
    'Small':'7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
}
FILTER_STUDIES = ('filters','stability-filters')
STUDIES = {'total': ['R0', 'K3'], 'halo': ['K0', 'K1'], 'off': ['R1', 'R0'],
           'probe': ['K3plain', 'K3'], 'filters': ['A', 'B', 'C', 'D'],
           'stability': ['R0', 'K2'], 'stability-probe': ['K2plain', 'K2'],
           'stability-filters': ['A', 'B', 'C', 'D']}
GAMES = {
    'Call of Duty 2': 'Çözünürlük geçişi, uzaktaki asker, pencere önü',
    'World at War': 'Asker ve silah, duman, patlama, yaralanma, derinliksiz yol',
    'Black Ops 2': 'Silah, silüet, nişangâh ve hızlı kamera',
    'Black Flag Resynced': 'Gökyüzü ve deniz, saç, ip, yelken, odaklı NR geçişi',
    'The Witcher 3': 'Saç ve sakal, dallar, gün batımı ve hareketli arka plan',
    'Cronos': 'Koyu duvar, parlak ışık, kamera duruşu ve FSR',
    'Resident Evil 9': 'Ten, saç, yansıma, pozlama ve doğrulanmış transfer',
}
FLAGS = {'off': ('off',), 'bright': ('bright',), 'dual': ('dual',), 'dual+fallback': ('dual', 'bright')}


def matrix():
    rows = []
    for game, scene in GAMES.items():
        def add(group, size, model, method, power, profile, camera, fg):
            rows.append(dict(cell=len(rows)+1, group=group, game=game, target=scene, resolution=size,
                             model=model, method=method, power=power, profile=profile, camera=camera,
                             fg=fg, status='ÖLÇÜLMEDİ'))
        for power in (2, 3):
            for profile in ('Original', 'Full N'):
                for camera in ('static', 'moving'):
                    for fg in ('off', 'XeFG 2x', 'XeFG 3x'):
                        add('core', '2560x1440', 'Silver Optimized', 'Sade', power, profile, camera, fg)
        add('compat', '1920x1080', 'Small', 'Sade', 1, 'Balanced Cinema', 'moving', 'off')
        add('compat', '3840x2160', 'Silver', 'single', 1, 'Original', 'static', 'off')
        add('compat', '2560x1440', 'Silver Optimized', 'extrapolation', 3, 'Full N', 'moving', 'off')
    return rows


def template(cell, study):
    require(type(cell) is int and 1 <= cell <= len(matrix()), 'cell number')
    row = matrix()[cell-1]
    ctx = dict.fromkeys(lab.EMPTY['context'])
    ctx.update(dict.fromkeys('api arch upscaler transfer compiler temperature_control'.split()))
    ctx.update({k: row[k] for k in ('game', 'resolution', 'model', 'profile', 'method', 'power', 'camera', 'fg')})
    ctx.update(quality='Quality', hardware=True, sade=row['power'] if row['method']=='Sade' else 0)
    return dict(schema=223, cell=cell, study=study, context=ctx, reference_sha=BASE, candidate_sha=None,
                candidate_dll_sha256=None, candidate_runtime_sha256=None, halo=None, ghost503=None, boiling=None)


def sha(value, length=64):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{'+str(length)+'}', value) and int(value, 16)


def plan(settings):
    study, ctx = settings['study'], settings['context']
    proto = template(settings['cell'], study)
    require(set(settings) == set(proto) and settings['schema'] == 223 and settings['reference_sha'] == BASE,
            'invalid schema or reference')
    require(study in STUDIES and settings['halo'] in FLAGS, 'unknown study or halo selection')
    require(set(ctx) == set(proto['context']) and all(v is not None and v != '' for v in ctx.values()), 'context')
    for k, v in proto['context'].items():
        if v is not None and k != 'hardware':
            require(ctx[k] == v and type(ctx[k]) is type(v), 'profile mismatch '+k)
        elif k not in ('hardware', 'real_depth', 'fps_limit', 'vsync'):
            require(isinstance(ctx[k], str) and ctx[k].strip(), 'missing '+k)
    require(all(type(ctx[k]) is bool for k in ('hardware', 'real_depth', 'vsync')) and
            ctx['nr_path'] in ('SR', 'Present') and ctx['cpu_or_gpu_bound'] in ('CPU', 'GPU') and
            lab.number(ctx['fps_limit']), 'hardware or route')
    require(re.fullmatch(r'[1-9][0-9]* *[xX×] *[1-9][0-9]*', ctx['work_extent'].strip()), 'work extent')
    if ctx['hardware']:
        require(re.search(r'\bRX\s*9070\s*XT\b', ctx['gpu'], re.I) and not re.search(
            'warp|lavapipe|llvmpipe|swiftshader|software|fixture|test adapter|synthetic', ctx['gpu'], re.I),
            'need RX 9070 XT')
        require(ctx['model_sha256'] == WEIGHTS[ctx['model']], 'loaded weight identity')
    candidate = settings['candidate_sha']
    require(sha(candidate, 40) and candidate not in (BASE, lab.BASE, lab.REVIEW,
            '9532cdcd5d791e10b106ff6b1c886a3a044bd35a'), 'invalid candidate SHA')
    require(sha(settings['candidate_dll_sha256']) and settings['candidate_dll_sha256'] != DLL and
            sha(settings['candidate_runtime_sha256']) and sha(ctx['model_sha256']) and
            sha(ctx['profile_sha256_excluding_filters']), 'unverified binary/model/profile')
    require(lab.number(settings['boiling']) and settings['boiling'] <= 1 and
            type(settings['ghost503']) is bool, 'filter settings')
    if study in ('off', 'halo'):
        require(settings['halo'] != 'off', 'inactive protection cannot measure cost')
    filters = study in FILTER_STUDIES
    candidate_variant = 'K2' if study.startswith('stability') else 'K3'
    if filters or settings['ghost503']:
        require(ctx['real_depth'] and ctx['model'] == 'Silver Optimized', '#503 needs real depth and Silver Optimized')
    runs = []
    for pair in range(1, 6):
        arms = STUDIES[study]
        sequence = [(tag, False) for tag in arms] + [(tag, True) for tag in arms]
        for tag, repeat in sequence if pair % 2 else reversed(sequence):
            ref = tag.startswith('R')
            row = copy.deepcopy(lab.EMPTY['run'])
            row.update(pair=pair, tag=tag+('_aa' if repeat else ''), sha=BASE if ref else candidate,
                       context=ctx.copy(), instrumented=not tag.endswith('plain'),
                       ghost503=tag in ('B', 'D') if filters else settings['ghost503'],
                       boiling=(.2 if tag in ('C', 'D') else 0) if filters else settings['boiling'],
                       variant=candidate_variant if filters or tag.endswith('plain') else tag,
                       halo='off' if tag=='R1' else settings['halo'],
                       dll_sha256=DLL if ref else settings['candidate_dll_sha256'],
                       runtime_sha256=RUNTIME if ref else settings['candidate_runtime_sha256'],
                       temperature_c=None, recurring_new_latency=None)
            row['csv'] = f"{pair}-{row['tag']}.csv"
            row['proof'] = f"{pair}-{row['tag']}.json"
            runs.append(row)
    return {'settings': settings, 'runs': runs}


def timing(values):
    n = len(values)
    require(n and all(lab.number(t) for t in values), 'invalid timing')
    ordered = sorted(values)
    return dict(median_ms=stats.median(values), p95_ms=ordered[math.ceil(.95*n)-1],
                p99_ms=ordered[math.ceil(.99*n)-1], p999_ms=ordered[math.ceil(.999*n)-1],
                worst_ms=ordered[-1], over33=sum(x>33.3 for x in values), over50=sum(x>50 for x in values),
                over100=sum(x>100 for x in values),
                jumps=sum(values[i] > 2*stats.median(values[i-9:i]) for i in range(9, n)),
                low1_fps=1000/stats.mean(ordered[-math.ceil(n/100):]) if ordered[-1] else None,
                low01_fps=1000/stats.mean(ordered[-math.ceil(n/1000):]) if ordered[-1] else None)


def checked_display(path, frames, stamps, seen):
    # Replay detection also covers a relabelled session or a CSV with different line endings.
    timeline = ('qpc', lab.digest(json.dumps(stamps, separators=(',', ':')).encode()))
    require(timeline not in seen, 'duplicated timeline')
    seen.add(timeline)
    results, generated, presents = set(), set(), []
    for frame in frames:
        require(frame['nr_completed'] is True and frame['network_calls'] > 0 and
                type(frame['source_id']) is int and frame['source_id'] == frame['input_id'],
                'missing or stale real result')
        output = frame['result_id']
        require(type(output) is int and output > 0 and output not in results, 'invalid or repeated NR result')
        results.add(output)
        ids = frame['generated_ids']
        require(isinstance(ids, list) and len(ids) == frame['generated'], 'missing generation receipts')
        for identifier in ids:
            require(type(identifier) is int and identifier > 0 and identifier not in generated,
                    'invalid or repeated generated frame')
            generated.add(identifier)
        ids = frame['present_ids']
        require(isinstance(ids, list) and len(ids) == 1+frame['generated'], 'missing present receipts')
        for identifier in ids:
            require(type(identifier) is int and identifier > 0 and (not presents or identifier > presents[-1]),
                    'invalid or repeated present')
            presents.append(identifier)
    display, count = [], 0
    with path.open(encoding='utf-8-sig', newline='') as stream:
        records = csv.DictReader(stream, strict=True)
        id_key = next((k for k in records.fieldnames if k.casefold() == 'presentid'), None)
        for rec in records:
            if not stamps[0] <= int(rec['CPUStartQPC']) < stamps[-1]:
                continue
            require(count < len(presents) and (not id_key or presents[count] == int(rec[id_key])),
                    'present receipt mismatch')
            count += 1
            if rec['DisplayedTime'] != 'NA':
                display.append(float(rec['DisplayedTime']))
    require(count == len(presents), 'missing Present row')
    return display


def duration_stats(samples):
    summary = timing(samples)
    summary['mean_ms'] = stats.mean(samples)
    for rate in ('low1_fps','low01_fps'):
        summary.pop(rate)
    return summary


def check_boiling(proof, target, result):
    # The two dispatches can share one submitted list. The #503 history flag
    # alone cannot prove that Boiling had motion, history or any effect.
    events = lab.event_index(proof.get('boil_reset_events', ()), 'boil reset')
    frames = proof['frames']
    if not target['boiling']:
        require(not events and all(f.get('boil') is None for f in frames), 'unexpected Boiling work')
        return
    reasons, window = result['reasons'], result['window']
    used, signals, observations = set(), [], []
    counts = dict.fromkeys(('eligible', 'motion', 'recorded', 'history', 'depth', 'submitted', 'completed',
                            'completed_after_end', 'changed_pixels', 'sampled_frames', 'longest_without_history'), 0)
    gap = 0
    for i, frame in enumerate(frames):
        item = frame.get('boil')
        require(isinstance(item, dict), 'missing Boiling receipt')
        for key in ('motion', 'eligible', 'recorded'):
            require(item.get(key) is True, 'inactive Boiling '+key)
            counts[key] += 1
        counts['depth'] += frame['depth']
        history = item.get('history')
        require(type(history) is bool, 'Boiling history')
        counts['history'] += history
        gap = 0 if history else gap+1
        counts['longest_without_history'] = max(gap, counts['longest_without_history'])
        reason, name = item.get('reason'), item.get('reset_event')
        if history:
            require(reason is None and name is None, 'unexpected Boiling reset')
        else:
            end = frames[i+1]['qpc'] if i+1 < len(frames) else window['end_qpc']
            require(reason in ('cut','rebuild') and isinstance(name,str) and name not in used and
                    lab.matches_event(events.get(name),reason,frame,end,window), 'missing Boiling reset')
            used.add(name)
        signal, done, observed = (item.get(k) for k in ('submitted','completed','completed_qpc'))
        require(all(type(v) is int and 0 < v < 2**64-1 for v in (signal,done,observed)) and
                (not signals or signal > signals[-1][1]) and done >= signal and observed >= frame['qpc'],
                'Boiling completion or order')
        if target['ghost503'] and frame['recorded']:
            require(frame['submitted']==signal and (not frame['history'] or history), 'Boiling/#503 shared ticket')
        signals.append((frame['qpc'],signal))
        observations.append((observed,done))
        counts['submitted'] += 1
        counts['completed'] += 1
        counts['completed_after_end'] += observed >= window['end_qpc']
        pixels = item.get('changed_pixels')
        if pixels is not None:
            require(type(pixels) is int and pixels >= 0 and (history or not pixels), 'Boiling changed pixels')
            counts['sampled_frames'] += 1
            counts['changed_pixels'] += pixels
    # A signal for a future input cannot be covered by an earlier observation.
    next_signal = previous = 0
    for observed, done in sorted(observations):
        while next_signal < len(signals) and signals[next_signal][0] <= observed:
            next_signal += 1
        require(done >= previous and (next_signal == len(signals) or done < signals[next_signal][1]),
                'Boiling future or reversed fence')
        previous = done
    require(set(events)==used, 'unmatched Boiling reset')
    if counts['history']*100 < 99*len(frames) or counts['longest_without_history'] > 2:
        reasons['boil_insufficient_history'] = counts['history']
    if not counts['changed_pixels']:
        reasons['boil_no_changes'] = 'no separate evidence of Boiling effect'
    result['boil'] = counts


def latency_bounds(data, left, right):
    # One sample per paired run, even when the number of optical samples differs.
    bounds = {}
    for metric in ('mean_ms','median_ms','p95_ms','p99_ms','p999_ms'):
        deltas = [p[right]['latency'][metric]-p[left]['latency'][metric] for p in data]
        point = stats.mean(deltas)
        radius = lab.critical(len(data)-1)*stats.stdev(deltas)/math.sqrt(len(data))
        bounds[metric] = dict(paired_delta_ms=deltas, mean_delta_ms=point,
                              lower95_ms=point-radius, upper95_ms=point+radius)
    return bounds


def evaluate(folder, row, target, seen):
    ctx = target['context']
    for key in ('variant', 'halo', 'dll_sha256', 'runtime_sha256'):
        require(row[key] == target[key], 'arm mismatch '+key)
    require(type(row['temperature_c']) in (float, int) and 0 < row['temperature_c'] < 150, 'temperature')
    for key in ('csv', 'proof'):
        require((folder/row[key]).resolve().is_relative_to(folder.resolve()), 'external input path')
    kind = 'hardware' if ctx['hardware'] else 'synthetic'
    result = lab.measure_run(folder, row, target, kind, seen)
    proof = lab.read(folder/row['proof'])
    require(proof['context'] == ctx and proof['instrumented'] is target['instrumented'], 'changed context or probe')
    require(proof['settle_seconds'] == row['settle_seconds'] == 3 and proof['capture_seconds'] == 90,
            'not 3+90 seconds')
    for key in ('dll_sha256', 'runtime_sha256', 'variant', 'halo'):
        require(proof[key] == target[key], 'wrong loaded '+key)
    frames = proof['frames']
    for f in frames:
        for key in ('model', 'model_sha256', 'method', 'power', 'quality', 'profile', 'work_extent'):
            require(f[key] == ctx[key] and type(f[key]) is type(ctx[key]), 'effective '+key)
        require(f['fallback_reason'] is None and f['current'] is True and f['on_time'] is True and
                f['nr_history_ready'] is True, 'stale or fallback')
        require(f['halo'] == target['halo'] and f['variant'] == target['variant'] and
                f['executed_path'] in FLAGS[target['halo']] and f['instrumented'] is target['instrumented'] and
                f['halo_executed'] is (target['halo'] != 'off') and
                f['correction_enabled'] is (target['variant'] in ('K1', 'K3') and target['halo'] != 'off'),
                'inactive or wrong halo path')
        require(f['depth'] is ctx['real_depth'], 'depth mismatch')
        if ctx['method']=='single':
            require(f['network_calls']==1, 'single pass requires one network call')
        if target['ghost503']:
            require(f['block503'] == '1x1', 'unsupported #503 sampling')
        if row['instrumented']:
            require(lab.number(f['halo_gpu_ms']) and bool(f['halo_gpu_ms']) == f['halo_executed'], 'halo GPU cost')
    check_boiling(proof, target, result)
    reasons = result['reasons']
    if ctx['fg'] == 'XeFG 3x':
        if 100*(result['cut_skips']+result['transition_skips']) > result['real'] or result['longest_without_generation'] > 2:
            reasons['insufficient_generation_coverage'] = '3x outage'
    if row['recurring_new_latency'] is True:
        reasons['extra_latency'] = 'repeated latency increase'
    elif row['recurring_new_latency'] is not False:
        reasons['latency'] = 'missing independent check'
    result['executed_paths'] = sorted({f['executed_path'] for f in frames})
    result['path_counts'] = {k: sum(f['executed_path']==k for f in frames) for k in result['executed_paths']}
    if row['latency_verified'] is True:
        require(proof['latency_method'] == ('optical' if ctx['hardware'] else 'synthetic'), 'latency source')
        samples = [f['input_to_display_ms'] for f in frames]
        result['latency'] = duration_stats(samples)
        require(all(v > 0 for v in samples), 'latency samples')
    if row['instrumented']:
        for key in ('cpu_ms', 'gpu_ms', 'halo_gpu_ms'):
            result[key] = duration_stats([f[key] for f in frames])
            if key != 'halo_gpu_ms':
                require(all(f[key] > 0 for f in frames), 'empty timing')
    # Component intervals can overlap. They cannot stand in for optical latency.
    parts = result['latency_parts'] = {'missing': []}
    if 'gpu_ms' in result:
        parts['gpu_ms'] = result['gpu_ms']
    else:
        parts['missing'].append('gpu_ms')
    for key in ('input_ms','simulation_ms','queue_ms','present_ms'):
        if not any(key in f for f in frames):
            parts['missing'].append(key)
        else:
            require(all(lab.number(f.get(key)) for f in frames), 'invalid or partial latency component '+key)
            parts[key] = duration_stats([f[key] for f in frames])
    stamps = [f['qpc'] for f in frames]+[result['end_qpc']]
    # PresentMon records 90 s. A half-open application trace drops the partial
    # edge intervals. Retain the lab's 1 s cap and also bound the error in QPC
    # ticks by the observed first and last periods, without changing FPS time.
    edges = (stamps[1]-stamps[0]) + (stamps[-1]-stamps[-2])
    require(abs(stamps[-1]-stamps[0]-90*row['qpc_hz']) <= edges, '90 s capture exceeds edge intervals')
    result['application'] = timing([1000*(b-a)/row['qpc_hz'] for a,b in zip(stamps, stamps[1:])])
    display = checked_display(folder/row['csv'], frames, stamps, seen)
    require(len(display) == result['displayed'], 'display range mismatch')
    if result['displayed'] != result['presented']:
        reasons['missing_display'] = result['presented'] - result['displayed']
    if display:
        result['screen'] = timing(display)
    result.update(temperature_c=row['temperature_c'], dll_sha256=row['dll_sha256'], runtime_sha256=row['runtime_sha256'])
    result['blockers'] = list(reasons)
    return result


def matching_paths(left, right):
    # Equal sets can hide a completely different workload. Allow only the rounding
    # of a single interval if the two runs have different real-frame counts.
    if left['executed_paths'] != right['executed_paths']:
        return False
    a, b = left['real'], right['real']
    if 'boil' in left and 'boil' in right and right['boil']['history']*a < left['boil']['history']*b:
        return False
    rounding = 0 if a == b else max(a,b)
    return all(abs(left['path_counts'][k]*b - right['path_counts'][k]*a) <= rounding
               for k in left['executed_paths'])


def analyze(doc, folder):
    settings = doc['settings']
    expected = plan(settings)['runs']
    require(len(doc['runs']) == len(expected), 'partial pairs')
    data, seen, reasons, comparisons = [{} for _ in range(5)], set(), {}, {}
    previous = None
    for row, target in zip(doc['runs'], expected):
        result = evaluate(folder, row, target, seen)
        # Recorded QPC intervals, not just manifest labels, must follow the planned
        # order on one host. Restart a cell if the measurement clock was reset.
        current = result['window']
        if previous:
            require(current['qpc_hz'] == previous['qpc_hz'] and
                    current['first_qpc'] - previous['end_qpc'] >= 3*current['qpc_hz'],
                    'measurement chronology, clock or 3 s lead-in')
        previous = current
        data[target['pair']-1][target['tag']] = result
        for key, reason in result['reasons'].items():
            reasons.setdefault(key, []).append(f"{row['pair']}/{row['tag']} {reason}")
    limits = dict(lab.TARGETS, total_fps=1, presented_fps=1, display_ratio=1, display_p99_ms=2,
                  display_low1_fps=2, displayed_fps=1)
    if settings['context']['fg'] != 'off':
        limits['generated_per_real'] = 1
    arms = STUDIES[settings['study']]
    aa_latency = {}
    for tag in arms:
        repeat = tag+'_aa'
        lab.assess(data, comparisons, tag, repeat, limits, reasons)
        if all('latency' in p[tag] and 'latency' in p[repeat] for p in data):
            name = repeat+'-'+tag
            bounds = comparisons[name]['latency_bounds'] = latency_bounds(data,tag,repeat)
            aa_latency[tag] = {}
            for metric, values in bounds.items():
                aa_latency[tag][metric] = stats.mean(map(abs, values['paired_delta_ms']))
                if values['lower95_ms']>0 or values['upper95_ms']<0:
                    reasons.setdefault('aa_latency_drift', []).append(name+' '+metric)
        if any(not matching_paths(p[tag], p[tag+'_aa']) for p in data):
            reasons.setdefault('execution_changed', []).append(tag+'_aa-'+tag)
    noise = {key:max(comparisons[tag+'_aa-'+tag][key]['mean_abs_pct'] for tag in arms) for key in limits}
    for key, value in noise.items():
        if value > limits[key]:
            reasons.setdefault('aa_noise_'+key, []).append(value)
        if key in ('display_ratio', 'generated_per_real'):
            limits[key] = min(limits[key], value)
    changes = [('A','B'), ('C','D'), ('A','C'), ('B','D')] if settings['study'] in FILTER_STUDIES else [arms]
    for left, right in changes:
        lab.assess(data, comparisons, left, right, limits, reasons)
        name = right+'-'+left
        comp = comparisons[name]
        if settings['study'] != 'off' and any(not matching_paths(p[left],p[right]) for p in data):
            reasons.setdefault('execution_changed', []).append(name)
        for region in ('application', 'screen', 'latency'):
            for key in ('over33', 'over50', 'over100', 'jumps'):
                increases = 0
                for p in data:
                    if region not in p[left] or region not in p[right]:
                        continue
                    a, b = p[left][region][key], p[right][region][key]
                    if region=='latency':
                        # Compare incidence per sampled input. More frames at
                        # identical delay do not mean that input latency rose.
                        skipped = 9 if key=='jumps' else 0
                        increases += b*(p[left]['real']-skipped) > a*(p[right]['real']-skipped)
                    else:
                        increases += b > a
                if increases >= 2:
                    reasons.setdefault('recurring_spikes', []).append(name+' '+region+' '+key)
        for key in ('gpu_ms', 'halo_gpu_ms'):
            if all(key in p[left] and key in p[right] for p in data):
                comp[key+'_paired_delta_ms'] = [p[right][key]['median_ms']-p[left][key]['median_ms'] for p in data]
        if all('latency' in p[left] and 'latency' in p[right] for p in data):
            bounds = comp['latency_bounds'] = latency_bounds(data,left,right)
            comp['latency_paired_delta_ms'] = bounds['median_ms']['paired_delta_ms']
            for metric, values in bounds.items():
                if values['lower95_ms'] > 0:
                    reasons.setdefault('extra_latency', []).append(name+' '+metric)
        if settings['study'] in FILTER_STUDIES:
            for field in ('warm_filter_gpu_ms', 'warm_nr_gpu_ms'):
                comp[field+'_paired_delta_ms'] = [p[right]['telemetry'][field]-p[left]['telemetry'][field] for p in data]
    # Preserve the original strict gates. A bound crossing a limit is inconclusive,
    # not permission to publish or round the estimate into a pass.
    uncertain = {'latency_verified', 'image_verified', 'limit_masked', 'latency', 'boil_no_changes', 'aa_latency_drift'}
    uncertain.update(k for k in reasons if k.startswith('aa_noise_'))
    for key, threshold in limits.items():
        if all(r[key].get('mean_loss_pct', math.inf) <= threshold for r in comparisons.values()):
            uncertain.add(key)
    status = 'KALDI' if set(reasons)-uncertain else 'BELİRSİZ' if reasons else 'GEÇTİ'
    return dict(schema=223, settings=settings, pairs=data, comparisons=comparisons, reasons=reasons,
                tool_sha256=lab.digest(Path(__file__).read_bytes()), lab_sha256=lab.digest((HERE/'measure.py').read_bytes()),
                scope='hardware' if settings['context']['hardware'] else 'synthetic', status=status,
                aa_noise_pct=noise, aa_latency_noise_ms=aa_latency, cell_within_limits=not reasons,
                hardware_accepted=bool(settings['context']['hardware'] and not reasons))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action', required=True)
    sub.add_parser('matrix')
    tmp = sub.add_parser('template')
    tmp.add_argument('cell', type=int)
    tmp.add_argument('study', choices=STUDIES)
    for op in ('plan', 'analyze'):
        sub.add_parser(op).add_argument('file', type=Path)
    args = cli.parse_args()
    if args.action == 'matrix':
        rows = matrix()
        writer = csv.DictWriter(sys.stdout, rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        return 0
    if args.action == 'template':
        result = template(args.cell, args.study)
    elif args.action == 'plan':
        result = plan(lab.read(args.file))
    else:
        result = analyze(lab.read(args.file), args.file.parent)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 2 if result.get('cell_within_limits') is False else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, TypeError, KeyError, OSError, csv.Error, OverflowError) as e:
        print('Invalid evidence:', e, file=sys.stderr)
        raise SystemExit(1)
