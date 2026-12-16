"""Fresh-process WARP trials. Pass this run's own library over pipes only, never from disk."""
from itertools import permutations
from pathlib import Path
import re
from statistics import median
from struct import pack
import subprocess
from time import perf_counter_ns

EXE = Path(__file__).with_name('pipeline_warp.exe')
MODES = {'direct': ('direct', 72, 0, 0), 'hold': ('slots12', 12, 60, 0),
         'restore': ('library_restored', 0, 0, 72)}


def invoke(mode, data=b''):
    start = perf_counter_ns()
    call = subprocess.run([str(EXE), mode], input=data, capture_output=True, timeout=45)
    elapsed = perf_counter_ns() - start
    if call.returncode:
        # Never print opaque driver bytes.
        raise RuntimeError(f'{mode} exited {call.returncode}')
    return call.stdout, elapsed


def run():
    output, _ = invoke('seed')
    if b'PSO LIBRARY UNSUPPORTED' in output[:200]:
        print('RESTART UNSUPPORTED no library test')
        return
    header, mark, raw = output.partition(b'WARP_DATA ')
    count, nl, data = raw.partition(b'\n')
    if not (mark and nl and b'library_seed requests=12 creates=12 retained=0 stores=12' in header and
            0 < len(data) < 8 << 20 and len(data) == int(count)):
        raise ValueError('bad capture')
    packet = pack('<I', len(data))+data
    stats = {k: [] for k in MODES}
    # All six permutations prevent a systematic first/last position advantage.
    for i, order in enumerate(permutations(MODES)):
        for mode in order:
            log, wall = invoke(mode, packet if mode == 'restore' else b'')
            tag, create, reuse, loaded = MODES[mode]
            match = re.search(r'PSO '+tag+r' requests=72 creates=(\d+) retained=(\d+) stores=0 loads=(\d+) '
                              r'pixels=1536 values=24 first_ns=(\d+) lookup_ns=(\d+)', log.decode('ascii'))
            if not match or tuple(map(int,match.groups()[:3])) != (create, reuse, loaded):
                raise ValueError('wrong path or totals')
            init = 0
            if mode == 'restore':
                init = int(re.search(rb'PSO library_init_ns=(\d+)', log).group(1))
            first, total = map(int, match.groups()[3:])
            if not 0 < first <= total <= wall:
                raise ValueError('bad clocks')
            stats[mode].append((first + init, total - first, total + init, wall))
            print(f'RESTART trial={i} mode={mode} init_ns={init} first_ns={first} '
                  f'later_ns={total-first} wall_ns={wall}')
    for mode, rows in stats.items():
        values = [round(median(col)/1000, 2) for col in zip(*rows)]
        print(f'RESTART medians_us mode={mode} first_plus_init={values[0]} later={values[1]} '
              f'all_plus_init={values[2]} process={values[3]}')
    print(f'RESTART PASS seed_bytes={len(data)} processes=18 restored=432 direct=432 retained=360 '
          'pixels=27648 compute_values=432 adapter=WARP game=0')


if __name__ == '__main__':
    run()
