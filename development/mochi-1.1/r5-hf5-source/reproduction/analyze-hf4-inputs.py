#!/usr/bin/env python3
"""Reproduce bounded observations from the user's HF4 session, keeping sampling limits explicit."""
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

ROOT = Path('/workspace/library-files/lemmylevni-r5-hf5-20261129')
INPUT = ROOT / 'evidence/input'
CORE = INPUT / 'OptiScaler(20261129-001245).log'
NR = INPUT / 'mochizuki_nr(20261129-001245).log'
BRIDGE = INPUT / 'dxgi-x86(20261129-001245).log'

def lines(path):
    return path.read_text(encoding='utf-8-sig').splitlines()

def timestamp(line):
    return re.search(r'(\d\d:\d\d:\d\d\.\d+)', line).group(1)

def seconds(value):
    t = datetime.strptime(value, '%H:%M:%S.%f')
    return t.hour * 3600 + t.minute * 60 + t.second + t.microsecond / 1e6

def fields(line):
    return dict(re.findall(r'\b([A-Za-z][A-Za-z0-9]*)=([^\s,]+)', line))

def row(number, line):
    return {'line': number, 'time': timestamp(line), 'fields': fields(line)}

def summarize(reports):
    totals = Counter()
    for item in reports:
        totals.update(item['counts'])
    return {'reports': len(reports), 'totals': dict(totals),
            'first_lower_boundary': reports[0]['since'] if reports else None,
            'last_upper_boundary': reports[-1]['time'] if reports else None,
            'report_lines': [item['line'] for item in reports]}

core, nr, bridge = lines(CORE), lines(NR), lines(BRIDGE)
assert 'base-r5-hf4' in core[1] and '06222f809475' in core[1]
nr_start = next(i for i, line in enumerate(nr) if 'base-r5-hf4 (MochizukiNrRuntime.dll)' in line)
nr_rows = [row(i + 1, line) for i, line in enumerate(nr) if i >= nr_start and 'NR-INTERLEAVED' in line]
assert len(nr_rows) == 135
first_real = seconds(nr_rows[0]['time'])
off_line = next((i + 1, line) for i, line in enumerate(core) if 'TryDeactivate SetEnabled: false' in line)
on_line = next((i + 1, line) for i, line in enumerate(core) if i + 1 > off_line[0] and 'Activate SetEnabled: true' in line)
off, on = seconds(timestamp(off_line[1])), seconds(timestamp(on_line[1]))

reports, previous = [], None
for i, line in enumerate(core, 1):
    if 'FGPresent XeFG sayım (son rapordan beri her sunum):' not in line:
        continue
    count_text = line.split('her sunum): ', 1)[1]
    counts = {key.strip(): int(value) for part in count_text.split(',') for key, value in [part.rsplit('=', 1)]}
    assert counts['sunum'] == sum(counts[key] for key in ('ara kareli', 'tek kare', 'sıfır kare', 'sorgulanamayan', 'hazırlıksız'))
    item = {'line': i, 'time': timestamp(line), 'since': previous, 'counts': counts}
    previous = item['time']
    reports.append(item)
post = [item for item in reports if item['since'] and seconds(item['since']) >= first_real]
enabled_before = [item for item in post if seconds(item['time']) <= off]
enabled_after = [item for item in post if seconds(item['since']) >= on]
disabled = [item for item in post if seconds(item['since']) >= off and seconds(item['time']) <= on]
enabled = enabled_before + enabled_after
assert len(reports) == 60 and len(post) == 31 and len(enabled) == 21 and len(disabled) == 8
assert sum(item['counts']['sunum'] for item in enabled) == 2514
assert sum(item['counts']['hazırlıksız'] for item in enabled) == 2488

guides = [row(i, line) for i, line in enumerate(core, 1) if 'NR-GUIDE-EXPORT' in line]
active_guides = [item for item in guides if seconds(item['time']) >= first_real]
enabled_guides = [item for item in active_guides if seconds(item['time']) < off or seconds(item['time']) > on]
pending = [item for item in guides if item['fields']['exportReceipt'] == 'producer-pending']
assert all(int(item['fields']['required']) - int(item['fields']['completed']) == 1 for item in pending)
assert Counter(item['fields']['exportStatus'] for item in enabled_guides) == {'motion-rejected': 22, 'ready': 1}
assert all(int(item['fields']['producerSerial']) - int(item['fields']['exportSerial']) == 1 for item in enabled_guides)

bursts = []
for item in [item for item in nr_rows if item['fields']['reset'] == '1']:
    frame = int(item['fields']['frame'])
    if not bursts or frame != bursts[-1]['end_frame'] + 1:
        bursts.append({'start_frame': frame, 'end_frame': frame, 'count': 1, 'start_line': item['line'], 'end_line': item['line']})
    else:
        bursts[-1]['end_frame'] = frame
        bursts[-1]['count'] += 1
        bursts[-1]['end_line'] = item['line']
assert len(bursts) == 16 and sum(item['count'] for item in bursts) == 107
assert all(all(item['fields'][key] == value for key, value in {'requested': '3', 'preset': '1', 'state': '3', 'active': '1', 'actualPasses': '1', 'motion': '1', 'depth': '1'}.items()) for item in nr_rows)

builds = [row(i + 1, line) | {'text': line} for i, line in enumerate(nr) if i >= nr_start and re.search(r'runtime \d+x\d+ built in', line)]
assert len(builds) == 2
terminal = [row(i, line) | {'text': line} for i, line in enumerate(bridge, 1) if 'session=11400839959937025' in line and 'HF2-' in line]
assert terminal[-1]['fields']['detail'] == '0x47000010' and terminal[-1]['fields']['phaseAgeMs'] == '172'
data = {
    'schema': 1, 'session': 11400839959937025, 'timezone': 'Europe/Istanbul', 'date': '2026-11-29',
    'observed_release': 'base-r5-hf4', 'source_commit_prefix': '06222f809475',
    'input_manifest': 'input-manifest.json',
    'fg': {'all': summarize(reports), 'after_nr_excluding_crossover': summarize(post),
           'nr_and_sdk_enabled': summarize(enabled), 'enabled_before_disable': summarize(enabled_before),
           'enabled_after_reenable': summarize(enabled_after), 'sdk_disabled_full_windows': summarize(disabled),
           'deactivate': {'line': off_line[0], 'time': timestamp(off_line[1])},
           'reactivate': {'line': on_line[0], 'time': timestamp(on_line[1])},
           'physical_fps_observed': False, 'counts_are_attributed_sdk_present_groups': True},
    'guides': {'all': dict(Counter(item['fields']['exportStatus'] for item in guides)),
               'after_nr': dict(Counter(item['fields']['exportStatus'] for item in active_guides)),
               'nr_and_sdk_enabled': dict(Counter(item['fields']['exportStatus'] for item in enabled_guides)),
               'pending_count': len(pending), 'all_pending_exactly_one_fence_value_behind': True,
               'enabled_exports_lag_current_producer_one_serial': True,
               'samples_are_not_per_frame_totals': True, 'rows': guides},
    'nr': {'runtime_banner_line': nr_start + 1, 'first_real_time': nr_rows[0]['time'],
           'sample_count': len(nr_rows), 'all_samples_actual_passes_one': True,
           'all_samples_have_motion_depth': True, 'only_observed_mode': 'IL3 preset1',
           'reset_sample_count': 107, 'nonreset_periodic_sample_count': 28,
           'reset_rows_include_each_seed_slot': True, 'contiguous_reset_runs': bursts,
           'settings_capacity_reuse_tested_in_game': False, 'builds': builds,
           'last_submission': nr_rows[-1]},
    'host': {'terminal_journal': terminal, 'inclusive_phase': 'PrepareGuides',
             'single_blocked_api_identified': False, 'host_terminated_by_bridge_after_deadline': True,
             'menu_closed_by_bridge_on_fault': True, 'final_flow_provider_change_observed': False},
    'limits': ['No physical display FPS or completed network duration inferred.',
               'The two sessions compared elsewhere are not a controlled benchmark.',
               'No evidence of VRAM exhaustion, device removal, or unsuccessful network build in this HF4 session.',
               'Snapshot one-shot early observation explains rejected admission but is not proof of the independent 172 ms preparation stall.',
               'Repeated scene-cut/seed reset flags do not by themselves prove physical camera cuts or lost NR motion.'],
}
out = ROOT / 'evidence/hf4-game-analysis.json'
out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'analysis': str(out), 'all_reports': len(reports), 'enabled': summarize(enabled),
                  'guides_enabled': data['guides']['nr_and_sdk_enabled'], 'nr_samples': len(nr_rows),
                  'sha256': hashlib.sha256(out.read_bytes()).hexdigest()}, ensure_ascii=False))
