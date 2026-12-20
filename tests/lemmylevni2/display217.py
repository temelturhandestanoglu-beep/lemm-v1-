"""No device required. Exercise PresentMon v2 display rows and the product's source-clock parser."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / 'tools/display217.py'
analyze = runpy.run_path(str(TOOL))['analyze']
HEADER = 'Application,ProcessID,SwapChainAddress,CPUStartQPC,DisplayLatency,DisplayedTime,FrameType'
BASE = 2**53 + 177
HZ = 10_000_000
SECRET = 'PRIVATE_GAME'


def sample(start_ms, duration, frame='Application', pid=81, chain='0xbeef', delay_ms=15):
    cpu = BASE + (start_ms-delay_ms)*10000
    return f'"{SECRET},test.exe",{pid},{chain},{cpu},{delay_ms},{duration},{frame}'


def event(series='NR-SR-call', start=100, end=200, pid=81, error=2):
    return (f'[16:00:00.100000] [I] LemmyHitch217 series={series} epoch=1 prev_id=3 id=4 '
            f'start_us={start*1000} end_us={end*1000} gap_us={(end-start)*1000} sync_us=2000000 '
            f'sync_qpc={BASE + 2*HZ} qpc_freq={HZ} sync_error_us={error} dropped_total=0 '
            f'lost_events=0 phase=active pid={pid} prev_sl_join=8 sl_join=9 sl_context=3 sl_frame=4 sl_view=0')


def rejected(*args, **kwargs):
    try:
        analyze(*args, **kwargs)
    except ValueError:
        return
    raise AssertionError('invalid capture accepted')


source = [event(), event(), event('XeFG-input', 105, 202), event('NR-present-call', 220, 280)]
rows = [HEADER, sample(30, '10.0000'), sample(40, '50.0000', 'Intel XeSS-FG', delay_ms=25),
        sample(90, '60.0000', 'AMD AFMF'), sample(150, '70.0000', 'Application'), sample(310, '58.0000', '???'),
        sample(374, '3.3000', 'Repeated'), sample(400, '30.0000', pid=83),
        sample(405, '50.0001', chain='0x1234'),
        'test.exe,81,0xBEEF,2984,NA,NA,NotSet']
result = analyze(rows, source)
assert result['displayed'] == 7 and result['not_displayed'] == result['other_pid'] == 1
assert result['source_trace']['events'] == 3 and result['source_trace']['duplicate'] == 1
assert result['cause'] == result['display_to_game_frame'] == 'unknown'
first, other = result['groups']
assert first['reported_type'] == {'application': 2, 'generated': 2, 'repeated': 1, 'unknown': 1}
assert first['long_frames'] == 3 and first['long_clusters'] == 2
assert first['time_overlap_count'] == 2  # Same time in NR + XeFG is one long displayed interval.
assert first['time_overlap_by_series'] == {'NR-SR-call': 2, 'XeFG-input': 2}
assert first['displayed_ms'] == {'p50': 50.0, 'p95': 70.0, 'p99': 70.0, 'max': 70.0}
assert first['largest_long_frames'][0]['display_start_qpc'] == BASE + 1500000
assert other['long_frames'] == 1 and other['time_overlap_count'] == 0
out = json.dumps(result).lower()
assert SECRET.lower() not in out and '0xbeef' not in out and '0x1234' not in out

# Markers are not proof of the submitted game's identity. Missing, stale, noisy or inconsistent
# clocks must not be matched. One microsecond of rounded contact is insufficient.
subset = [HEADER, sample(100, '60.0000')]
for trace in [[event(error=101)], [event().replace('gap_us=100000', 'gap_us=123456')], []]:
    group = analyze(subset, trace, hz=HZ)['groups'][0]
    assert group['time_overlap_count'] is None
for start, end in [(40, 100), (160, 310)]:
    assert analyze(subset, [event(start=start, end=end)])['groups'][0]['time_overlap_count'] == 0
edge = [HEADER, sample(100, '60.0010')]
assert analyze(edge, [event(start=160, end=310)])['groups'][0]['time_overlap_count'] == 0
assert analyze([HEADER, sample(100, '60.0400')], [event(start=160, end=310)])['groups'][0]['time_overlap_count'] == 1
assert analyze(subset, [event().replace('lost_events=0', 'lost_events=4')])['source_trace']['lost_events'] == 4
rejected(subset, [event(pid=433)])
rejected(subset, [event(), event(pid=433)])
rejected(subset, [event()], hz=HZ-1)
rejected(subset, [event()], pid=719)
rejected(subset, [event()], threshold='0')
rejected(subset)
rejected([HEADER.replace('CPUStartQPC', 'CPUStartTime'), subset[1]], hz=HZ)
rejected([HEADER + ',FrameType', subset[1]], hz=HZ)
rejected([HEADER + ',LayerIndex', subset[1] + ',2'], hz=HZ)
rejected(subset + [subset[1]], hz=HZ)
rejected(subset + [sample(120, '65')], hz=HZ)
rejected([HEADER, rows[-1]], hz=HZ)
bad = [sample(500, s) for s in ('-1', 'NaN', '1e10', 'NA', '0', 'inf', '3.10000001')]
bad += [sample(502, '1', chain='0'), 'a,1', sample(10, '2', delay_ms=-5)]
assert analyze(subset+bad, hz=HZ)['invalid'] == len(bad)

# The display time comes from its own field, not a CPU frame interval or time between sparse records.
mixed = analyze(rows, hz=HZ)
assert len(mixed['groups']) == 3
assert all(g['time_overlap_count'] is None for g in mixed['groups'])
layered = [HEADER + ',VidPnSourceId,LayerIndex,PresentId',
           subset[1] + ',9,1,12', subset[1] + ',9,2,12', subset[1] + ',11,1,12']
assert len(analyze(layered, hz=HZ)['groups']) == 3
plain = [HEADER.rsplit(',', 1)[0], subset[1].rsplit(',', 1)[0]]
assert analyze(plain, hz=HZ)['groups'][0]['reported_type'] == {'unknown': 1}
assert analyze(subset, hz=HZ, threshold='60')['groups'][0]['long_frames'] == 0
assert analyze(subset, hz=HZ, threshold='59.9999')['groups'][0]['long_frames'] == 1

# Clock order, nearest-rank tails, discontinuities and output-size bounds on a long capture.
soak = [sample(200+i*150, str(1+i%100)) for i in range(100000)]
summary = analyze([HEADER] + list(reversed(soak)), hz=HZ)['groups'][0]
assert summary['displayed_ms'] == {'p50': 50., 'p95': 95., 'p99': 99., 'max': 100.}
assert summary['long_frames'] == summary['long_clusters'] == 50000
assert len(summary['largest_long_frames']) == 10

with tempfile.TemporaryDirectory() as tmp:
    capture, log = Path(tmp)/'capture.csv', Path(tmp)/'opti.log'
    capture.write_text('\n'.join(rows)+'\n', encoding='utf-8-sig')
    header = '[15:59:56.000000] [W] OptiScaler v0.7.2-opennr+lemmylevni-2.1.17 (7c08ee4) (build) loaded'
    log.write_text('\n'.join([header, event(pid=83), header, *source])+'\n', encoding='utf-8')
    cmd = [sys.executable, '-I', '-B', str(TOOL), str(capture), '--opti', str(log)]
    assert json.loads(subprocess.check_output(cmd)) == result
    previous = json.loads(subprocess.check_output(cmd+['--from-end', '2']))
    assert previous['displayed'] == 1 and previous['groups'][0]['pid'] == 83
    assert subprocess.run(cmd + ['--hz', '1'], capture_output=True).returncode
print('PASS display217: 100000 rows, v2 display times, generated frames, PID/layer separation, tails, clusters, QPC and unknown source')
