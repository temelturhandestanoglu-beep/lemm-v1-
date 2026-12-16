"""Compare PSO, generic and partial graphics creation in fresh WARP processes."""
from dataclasses import dataclass
from itertools import permutations
import re
from statistics import median
import subprocess


MODES = ('classic', 'generic', 'partial')
COUNTS = (4, 7, 64)
EARLY = ('classic', 'partial', 'staged')
FILTER = ('classic', 'staged', 'filtered')
INDEX = ('classic', 'filtered', 'indexed')
ROW = re.compile(rb'PGP_RUN mode=(classic|generic|partial|staged|filtered|indexed) count=(4|7|64) '
                 rb'prep_ns=([0-9]{1,20}) first_ns=([0-9]{1,20}) '
                 rb'live_ns=([0-9]{1,20}) cpu_cycles=([0-9]{1,20})')


@dataclass(frozen=True)
class Reading:
    prep_ns: int
    first_ns: int
    live_ns: int
    cpu_cycles: int

    @property
    def total_ns(self):
        # The first request is a subset of the live interval.
        return self.prep_ns + self.live_ns


def orders(modes=MODES):
    if modes not in (MODES, EARLY, FILTER, INDEX):
        raise ValueError('unknown comparison')
    forward = list(permutations(modes))
    return forward + forward[::-1]


def parse(output, mode, count):
    rows = [line for line in output.splitlines() if line.lstrip().startswith(b'PGP_RUN')]
    match = ROW.fullmatch(rows[0]) if len(rows) == 1 else None
    if not match or match[1].decode('ascii') != mode or int(match[2]) != count:
        raise ValueError(f'unexpected PGP_RUN for {mode} {count}: {rows!r}')
    sample = Reading(*map(int, match.groups()[2:]))
    if not (0 < sample.first_ns <= sample.live_ns and sample.total_ns < 2**64
            and 0 < sample.cpu_cycles < 2**64 and
            (sample.prep_ns > 0) == (mode in ('partial','staged','filtered','indexed'))):
        raise ValueError(f'inconsistent {mode} counters: {sample}')
    return sample


def stats(samples, mode, modes=MODES, baseline="classic"):
    if (mode not in modes or baseline not in modes or len(samples) != len(orders(modes))
            or any(set(trial) != set(modes) for trial in samples)):
        raise ValueError('incomplete PGP trial group')
    pairs = [(trial[mode], trial[baseline]) for trial in samples]
    result = {}
    for duration in ('prep', 'first', 'live', 'total'):
        result[duration + '_us'] = median(getattr(x, duration + '_ns') for x, _ in pairs) / 1000
    result['cpu_cycles'] = median(x.cpu_cycles for x, _ in pairs)
    for field in ('first', 'live', 'total', 'cycles'):
        key = 'cpu_cycles' if field == 'cycles' else field + '_ns'
        result[f'paired_{field}_delta_pct'] = median(
            100 * (getattr(x, key) / getattr(baseline, key) - 1) for x, baseline in pairs)
    result['total_wins'] = sum(x.total_ns < baseline.total_ns for x, baseline in pairs)
    return result


def run(work, modes=MODES):
    work = work.resolve()
    label = {INDEX:'INDEX', EARLY:'EARLY', FILTER:'FILTER', MODES:'PGP'}[modes]
    for count in COUNTS:
        samples = []
        for order in orders(modes):
            trial = {}
            for mode in order:
                process = subprocess.run([work / 'pgp.exe', mode, str(count)], cwd=work,
                                         stdout=subprocess.PIPE, timeout=45, check=True)
                print(process.stdout.decode('utf-8', errors='replace').rstrip().replace('PGP_RUN',label+'_RUN'))
                trial[mode] = parse(process.stdout, mode, count)
            samples.append(trial)
        for mode in modes:
            values = stats(samples, mode, modes)
            fields = ' '.join(f'{k}={v}' if isinstance(v, int) else f'{k}={v:.3f}'
                              for k, v in values.items())
            print(f'{label}_TIME mode={mode} count={count} pairs={len(samples)} {fields}')
        if modes == INDEX:
            direct = stats(samples, 'indexed', modes, baseline='filtered')
            print('INDEX_VS_FILTER count=' + str(count), ' '.join(
                f'{key}={v:.3f}' for key,v in direct.items() if key.startswith('paired_')),
                'total_wins=' + str(direct['total_wins']))
