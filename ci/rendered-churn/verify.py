"""Verify one native R7 rendered-churn trace and its complete pixel captures."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

r4_path = Path(__file__).resolve().parents[1] / 'game-simulation' / 'verify.py'
r4_spec = importlib.util.spec_from_file_location('rendered_churn_r4_oracle', r4_path)
r4 = importlib.util.module_from_spec(r4_spec)
r4_spec.loader.exec_module(r4)
require = r4.require

# The R4 driver emits booleans as JSON booleans and HRESULTs as unsigned integers.
# Type-check before equality because Python considers True == 1 and False == 0.
NUMERIC = {
    'start': 'pid', 'device': 'vendor debug info dxgiDebug', 'r7_begin': 'schema',
    'incarnation': 'epoch lastFrame', 'open': 'gen w h factoryHr queueHr queue resolved list',
    'feature': 'gen capacity handle', 'cycle_begin': 'cycle', 'resize': 'gen w h hr',
    'attempt': 'gen frame slot count result before after pf pi pc pg w h source target queue list handle',
    'image': 'gen frame slot mult w h x y anchor moving outside sourceShape buffer source target fence completed',
    'present': 'gen flags hr delta local buffer postBuffer wrapperUs nativeUs',
    'group': 'gen frame mult beginUs endUs workUs', 'capture': 'gen frame slot mult buffer fence',
    'retire': 'gen', 'destroyed': 'epoch lastFrame', 'survivor': 'epoch queue frame',
    'cycle_end': 'cycle beginUs endUs workUs',
    'd3d12_audit': 'stored retrieved allowed denied discarded liveSerious',
    'debug': 'd3dMessages errors dxgiMessages dxgiStored dxgiAllowed dxgiDenied dxgiDiscarded dxgiErrors dxgiNonSeriousStored',
    'post_destroy_dxgi': 'stored retrieved allowed denied discarded errors',
    'r7_end': 'cycles epochsA groupsA groupsB groupWorkUs',
}
BOOLS = {
    'start': 'displayObserved', 'device': 'warp',
    'diagnostic_setup': 'd3d12Debug d3d12Info d3d12Callback d3d12FilterApplied',
    'r7_begin': 'privateHost physicalGpu', 'open': 'visible', 'resize': 'ready',
    'present': 'one ready', 'd3d12_audit': 'filterApplied callback',
    'debug': 'dxgiFilterApplied', 'r7_end': 'privateHost physicalGpu',
}
SIGNED = {'slot', 'buffer', 'postBuffer'}
SCOPE = dict(privateHost=False, physicalGpu=False)
SOAK_US = 300_000_000
MAX_GROUP_SILENCE_MS = 60_000


class ChurnOracle(r4.Oracle):
    def __init__(self, rows, directory, mode):
        pid = rows[0].get('pid')
        require(type(pid) is int and pid > 0, 'positive native process id')
        self.start_ms = rows[0].get('t')
        self.group_previous_event = self.before_group_ms = None
        super().__init__('r7-'+mode, rows, directory, pid)
        self.mode, self.pid = mode, pid
        self.frames = dict(A=0, B=0)
        self.epochs = dict(A=0, B=0)
        self.resizes = dict(A=0, B=0)
        self.cycles = self.continuations = 0
        self.first_cycle_end = self.last_cycle_end = None
        self.cycle_idle = self.max_cycle_idle = 0
        self.first_group_begin = None
        self.group_work = self.first_cycle_group_work = self.group_tail = 0

    def take(self, name, **expected):
        require(self.rows and self.rows[0].get('event') == name, f'expected {name}')
        row = self.rows[0]
        require(type(row.get('t')) is int and row['t'] >= 0, f'{name}: event clock')
        for key in NUMERIC.get(name, '').split():
            require(type(row.get(key)) is int and (key in SIGNED or row[key] >= 0),
                    f'{name}: invalid integer {key}')
        for key in BOOLS.get(name, '').split():
            require(type(row.get(key)) is bool, f'{name}: invalid boolean {key}')
        if self.before_group_ms is not None:
            if self.group_previous_event is not None and self.mode == 'soak':
                require(row['t'] - self.group_previous_event < MAX_GROUP_SILENCE_MS,
                        'no observed in-group progress for 60 seconds')
            self.group_previous_event = row['t']
        if name == 'device':
            r4.same(row, debug=0, info=0, dxgiDebug=0)
        return super().take(name, **expected)

    def open_instance(self, label):
        self.epochs[label] += 1
        self.take('incarnation', chain=label, epoch=self.epochs[label], lastFrame=self.frames[label])
        self.open(label)
        lists = [c['list'] for c in self.chains.values()]
        require(len(set(lists)) == len(lists), 'shared live command list')
        self.chains[label]['frame'] = self.frames[label]
        self.probes(label)

    def destroy(self, label):
        self.frames[label] = self.chains[label]['frame']
        self.retire(label)
        self.take('destroyed', chain=label, epoch=self.epochs[label], lastFrame=self.frames[label])

    def resize(self, label, w, h):
        super().resize(label, w, h)
        self.resizes[label] += 1

    def present(self, c, purpose, flags, one, delta, local, accepted, image=None):
        duration = super().present(c, purpose, flags, one, delta, local, accepted, image)
        if image is not None:
            # Both event timestamps are floored to milliseconds.
            maximum_us = (self.previous_time - image['t'] + 1) * 1000
            require(duration <= maximum_us, 'wrapper duration exceeds image-to-Present interval')
        return duration

    def group(self, label, mult, capture=False):
        self.before_group_ms = self.previous_time
        self.group_previous_event = None
        super().group(label, mult, capture)
        self.before_group_ms = None
        chain = self.chains[label]
        textures = {chain['source'], *chain['targets'].values()}
        for other in self.chains.values():
            if other is not chain:
                require(textures.isdisjoint({other['source'], *other['targets'].values()}),
                        'shared live source or backbuffer identity')

    def group_time(self, row, first_event_ms, last_event_ms, wrapper_us):
        super().group_time(row, first_event_ms, last_event_ms, wrapper_us)
        begin, end = row['beginUs'], row['endUs']
        require(begin >= self.before_group_ms * 1000, 'group begins before prior observation')
        if self.mode == 'soak':
            require(first_event_ms - begin//1000 < MAX_GROUP_SILENCE_MS,
                    'no observed initial group progress for 60 seconds')
        # Present is the last operation. t is floored; charge only provable delay.
        tail = max(0, end - (last_event_ms*1000 + 999))
        require(tail <= 1_000_000, 'unexplained idle after final Present')
        self.group_tail += tail
        self.group_work += row['workUs']
        if self.first_group_begin is None:
            self.first_group_begin = row['beginUs']

    def cycle(self):
        self.cycles += 1
        n = self.cycles
        first_ms = self.take('cycle_begin', cycle=n)['t']
        self.first_group_begin = None
        smoke = self.mode == 'smoke'
        mult_b = 2+(n+1)%5
        self.group('A', 2+(n-1)%5, smoke and n==1)
        self.group('B', mult_b, smoke and n==1)
        if n%2 == 0:
            self.resize('A', *((640,360) if n%4==2 else (320,180)))
            self.group('A', mult_b, smoke and n==2)
        if n%3 == 0:
            self.resize('B', *((384,216) if n%6==3 else (320,180)))
            self.group('B', mult_b, smoke and n==3)
        if n%4 == 0:
            self.destroy('A')
            self.group('B', 4)
            b = self.chains['B']
            self.take('survivor', chain='B', epoch=1, queue=b['queue'], frame=b['frame'])
            self.continuations += 1
            self.open_instance('A')
            self.group('A', 3, smoke and n==4)
        last_ms = self.previous_time
        row = self.take('cycle_end', cycle=n)
        begin, end = row['beginUs'], row['endUs']
        require(row['workUs'] == end-begin > 0 and row['t'] == end//1000, 'measured cycle duration')
        require(begin//1000 <= first_ms <= last_ms <= end//1000, 'event outside cycle')
        require(begin <= self.first_group_begin and self.last_end_us <= end, 'group outside cycle')
        if self.last_cycle_end is None:
            self.first_cycle_end = end
            self.first_cycle_group_work = self.group_work
        else:
            gap = begin-self.last_cycle_end
            require(gap >= 0, 'overlapping cycles')
            require(gap <= 1_000_000, 'inter-cycle idle exceeds 1 second')
            self.cycle_idle += gap
            self.max_cycle_idle = max(self.max_cycle_idle, gap)
        self.last_cycle_end = end

    def run(self):
        setup = self.take('diagnostic_setup', d3d12Debug=True, d3d12Info=True,
                          d3d12Callback=True, d3d12FilterApplied=True)
        self.take('r7_begin', schema=1, mode=self.mode, **SCOPE)
        self.open_instance('A')
        self.open_instance('B')
        while self.rows and self.rows[0].get('event') == 'cycle_begin':
            self.cycle()
        require(self.cycles >= 12, 'at least 12 complete cycles')
        span = self.last_cycle_end-self.first_cycle_end
        require(self.cycle_idle <= max(1_000_000, span//20), 'cumulative inter-cycle idle exceeds budget')
        completed_work = self.group_work - self.first_cycle_group_work
        require(self.group_tail <= max(1_000_000, self.group_work//20),
                'cumulative unexplained idle after final Presents')
        if self.mode == 'smoke':
            require(self.cycles == 12, 'smoke cycle count')
        else:
            require(span >= SOAK_US, 'soak requires 300s between completed cycles')
            require(completed_work >= SOAK_US, 'soak requires 300s of group work after cycle one')
        self.destroy('A')
        self.destroy('B')
        d3d = self.take('d3d12_audit', filterApplied=True, callback=True, stored=0, retrieved=0,
                        discarded=0, liveSerious=0)
        debug = self.take('debug', d3dMessages=0, errors=0, dxgiFilterApplied=True, dxgiMessages=0,
                          dxgiStored=0, dxgiDiscarded=0, dxgiErrors=0, dxgiNonSeriousStored=0)
        dxgi = self.take('post_destroy_dxgi', stored=0, retrieved=0, discarded=0, errors=0)
        # The external observer reports the current queue after Device destruction.
        decrease_observed = dxgi['allowed'] < debug['dxgiAllowed'] or dxgi['denied'] < debug['dxgiDenied']
        self.take('r7_end', cycles=self.cycles, epochsA=self.epochs['A'], groupsA=self.frames['A'],
                  groupsB=self.frames['B'], groupWorkUs=self.group_work, **SCOPE)
        end_ms = self.take('end')['t']
        require(not self.rows, 'trailing events')
        elapsed_ms = end_ms-self.start_ms
        require(elapsed_ms <= (180_000 if self.mode == 'smoke' else 420_000), 'trace duration exceeds cap')
        expected_captures = 10 if self.mode == 'smoke' else 0
        require(len(self.captures) == len(set(self.captures)) == expected_captures, 'unique captures')
        require({p.name for p in self.directory.glob('*.ppm')} == set(self.captures), 'capture file set')
        return dict(mode=self.mode, pid=self.pid, cycles=self.cycles, instances=self.epochs,
                    groups=self.groups, groupsByChain=self.frames, images=self.images, generated=self.calls,
                    nativePresents=self.presents, acceptedNonTest=self.accepted, groupCounts=self.group_counts,
                    testProbes=self.probe_count, lockRefusals=self.busy, resizes=self.resizes,
                    destroyedInstanceContinuations=self.continuations, captures=self.captures,
                    completedSpanUs=span, groupWorkUs=self.group_work, completedGroupWorkUs=completed_work,
                    elapsedMs=elapsed_ms,
                    pacing=dict(totalIdleUs=self.cycle_idle, maxIdleUs=self.max_cycle_idle, groupTailIdleUs=self.group_tail),
                    diagnostics=dict(setup=setup, d3d12=d3d, debug=debug, postDestroyDxgi=dxgi,
                                     postDeviceSnapshotOnly=True, counterDecreaseObserved=decrease_observed),
                    privateHost=False, physicalGpu=False)


def verify_trace(path: Path, directory: Path, mode: str) -> dict:
    require(mode in ('smoke', 'soak'), 'unknown R7 mode')
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    require(rows and all(isinstance(r, dict) for r in rows), 'expected JSONL event objects')
    oracle = ChurnOracle(rows, directory, mode)
    result = oracle.run()
    return dict(traceSha256=hashlib.sha256(raw).hexdigest(), **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--events', type=Path, required=True)
    parser.add_argument('--mode', choices=('smoke','soak'), required=True)
    parser.add_argument('--record', type=Path, required=True)
    args = parser.parse_args()
    result = verify_trace(args.events, args.events.parent, args.mode)
    with args.record.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()
