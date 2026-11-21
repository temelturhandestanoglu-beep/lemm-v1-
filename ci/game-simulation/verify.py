"""Reconstruct graphics evidence from independently checked image and packet events."""
from collections import deque
import argparse
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

BASE = 'eb013cee3ed9aafc044c56f6ae94d079b497654b'
TREE = '14af5e7e3b209d8a16b6ae061f963ce84d26ab6b'
SUCCESS, EARLY, INJECTED = 1, 0xbad00007, 0xbad00002
BUSY, OCCLUDED = 0x887a000a, 0x087a0001
SOAK_PERIOD_US = 50_000
MAX_SOAK_IDLE_US = 1_000_000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_trace(path, digest):
    raw = path.read_bytes()
    require(sha(raw) == digest, 'trace digest')
    return [json.loads(line) for line in raw.splitlines()]


def same(row, **expected):
    for field, value in expected.items():
        require(field in row and row[field] == value,
                f"{row.get('event')}: {field}={row.get(field)!r}, expected {value!r}")


def check_readiness(row, ready, generation):
    same(row, gen=generation)
    admitted = row['delta'] == 1 and row['flags'] & 1 == 0 and row['hr'] == 0
    ready = ready or admitted
    same(row, ready=ready)
    return ready


def packed(r, g, b):
    return (255 << 24) | (b << 16) | (g << 8) | r


def scene(chain, generation, frame, slot, width, height):
    x = 8 + (17*frame + 7*(slot+1)) % (width-32)
    y = 20 if slot == -1 else 55 + (7*frame + 3*slot) % (height-95)
    src = packed(frame % 256, 142, 50)
    return dict(x=x, y=y, anchor=packed(frame % 256, {'A': 17, 'B': 34}[chain], generation % 256),
                moving=src if slot == -1 else packed(frame % 256, 149+slot, 34+slot),
                outside=packed(12, 22, 32), sourceShape=src)


def check_image(row, chain, generation, frame, slot, width, height):
    same(row, gen=generation, frame=frame, slot=slot, w=width, h=height,
         **scene(chain, generation, frame, slot, width, height))


def check_capture(path, image):
    # Validate complete RGB pixels against source, copied region and synthetic shape.
    rows = path.read_bytes().splitlines()
    w, h = image['w'], image['h']
    require(len(rows) == h+3 and rows[:3] == [b'P3', f'{w} {h}'.encode(), b'255'], 'P3 header')
    def rgb(c):
        return (c & 255, c >> 8 & 255, c >> 16 & 255)
    colors = {k: rgb(image[k]) for k in ['anchor', 'moving', 'outside', 'sourceShape']}
    sx = 8 + (17*image['frame']) % (w-32)
    mx, my = image['x'], image['y']
    for y, raw in enumerate(rows[3:]):
        expected = [colors['outside']] * w
        if 1 <= y < 5:
            expected[1:5] = [colors['anchor']]*4
        if 20 <= y < 30:
            expected[sx:sx+14] = [colors['sourceShape']]*14
        if my <= y < my+10:
            expected[mx:mx+14] = [colors['moving']]*14
        values = list(map(int, raw.split()))
        require(len(values) == 3*w and list(zip(values[::3],values[1::3],values[2::3])) == expected,
                f'{path.name}: P3 pixels row {y}')


class Oracle:
    def __init__(self, name, rows, directory, pid):
        self.name, self.rows, self.directory = name, deque(rows), directory
        self.previous_time = -1
        self.chains = {}
        self.calls = self.images = self.groups = self.presents = self.accepted = 0
        self.times = []
        self.first_end_us = self.last_end_us = None
        self.last_work_us = 0
        self.max_idle_us = self.total_idle_us = self.excess_idle_us = 0
        self.captures = []
        self.probe_count = self.busy = 0
        self.group_counts = {}
        self.take('start', case=name, pid=pid, displayObserved=False)
        device = self.take('device', warp=True)
        for key in ('debug', 'info', 'dxgiDebug', 'vendor'):
            require(isinstance(device[key], int), 'graphics availability')

    def take(self, name, **expected):
        row = self.rows.popleft() if self.rows else None
        require(row is not None, f'missing {name}')
        same(row, event=name, **expected)
        require(isinstance(row['t'], int) and row['t'] >= self.previous_time, 'monotonic event clock')
        self.previous_time = row['t']
        return row

    def open(self, label):
        row = self.take('open', chain=label, gen=1, w=320, h=180, visible=True, factoryHr=0, queueHr=0)
        require(row['resolved'] == row['queue'] != 0 and row['list'], 'factory DIRECT queue')
        require(not any(chain['queue'] == row['queue'] for chain in self.chains.values()), 'distinct queues')
        feature = self.take('feature', chain=label, gen=1, capacity=5)
        require(feature['handle'] and all(c['handle'] != feature['handle'] for c in self.chains.values()),
                'distinct features')
        self.chains[label] = dict(label=label, queue=row['queue'], list=row['list'], handle=feature['handle'],
                                  gen=1, ready=False, w=320, h=180, frame=0, fence=0, source=0, targets={}, next_buffer=None)

    def present(self, c, purpose, flags, one, delta, local, accepted, image=None):
        row = self.take('present', chain=c['label'], purpose=purpose, flags=flags, one=one, delta=delta, local=local)
        require(row['hr'] in accepted if accepted is not None else 0 <= row['hr'] < 2**31, f'{purpose} unexpected HRESULT {row["hr"]:#x}')
        require(row['wrapperUs'] >= 0 and 0 <= row['nativeUs'] <= row['wrapperUs'] + 1 and (delta or row['nativeUs'] == 0),
                'native/wrapper Present durations')
        c['ready'] = check_readiness(row, c['ready'], c['gen'])
        if delta:
            require(row['buffer'] in (0, 1) and row['postBuffer'] in (0, 1), 'DXGI buffer observation')
            if flags == 0 and row['hr'] == 0:
                require(row['postBuffer'] == 1-row['buffer'], 'two-buffer flip-discard rotation')
            c['next_buffer'] = row['postBuffer']
        else:
            same(row, buffer=-1, postBuffer=-1)
        if image:
            same(row, buffer=image['buffer'])
        self.presents += delta
        self.accepted += int(delta == 1 and flags & 1 == 0 and row['hr'] == 0)
        return row['wrapperUs']

    def probes(self, label):
        c = self.chains[label]
        require(not c['ready'], 'TEST probe must begin in cold generation')
        self.present(c, 'probe', 1, False, 1, 0, None)
        self.present(c, 'busy', 8, True, 0, 0, {BUSY})
        self.probe_count += 1
        self.busy += 1

    def resize(self, label, w, h):
        c = self.chains[label]
        c.update(gen=c['gen']+1, ready=False, w=w, h=h, source=0, targets={}, next_buffer=None)
        self.take('resize', chain=label, gen=c['gen'], w=w, h=h, hr=0, ready=False)
        self.probes(label)

    def attempt(self, c, slot, count, result, enters):
        row = self.take('attempt', chain=c['label'], gen=c['gen'], frame=c['frame'], slot=slot, count=count,
                        result=result, before=self.calls, after=self.calls+int(enters))
        self.calls += int(enters)
        if enters:
            same(row, pf=c['frame'], pi=slot, pc=count, pg=c['gen'], w=c['w'], h=c['h'],
                 queue=c['queue'], list=c['list'], handle=c['handle'])
            require(row['source'] and row['target'] and row['source'] != row['target'], 'packet resources')
            if c['source']:
                same(row, source=c['source'])
            if result == SUCCESS:
                require(c['ready'], 'early successful Evaluate')
            if result == EARLY:
                require(not c['ready'], 'early failure must precede A readiness')
            if result == INJECTED:
                require(c['ready'], 'injected failure requires warm chain')
        else:
            same(row, pg=0, pc=0, pf=0, pi=0, w=0, h=0, source=0, target=0, queue=0, list=0, handle=0)
        return row

    def group_time(self, row, first_event_ms, last_event_ms, wrapper_us):
        begin, end, work = row['beginUs'], row['endUs'], row['workUs']
        require(isinstance(begin, int) and isinstance(end, int) and begin >= 0 and
                work == end-begin > 0 and row['t'] == end//1000, 'measured group time')
        # take() enforces monotonic timestamps for all events. As each t is the
        # floored millisecond, bounding the endpoints bounds every group event.
        require(begin//1000 <= first_event_ms <= last_event_ms <= end//1000, 'event time outside group')
        # Driver wrapperUs and workUs are differences of the same integer clock.
        require(wrapper_us <= work, 'serial Present duration exceeds group work')
        if self.last_end_us is not None:
            idle = begin - self.last_end_us
            require(idle >= 0, 'overlapping groups')
            if self.name == 'soak':
                require(idle <= MAX_SOAK_IDLE_US, 'single soak idle exceeds 1s')
                ideal_idle = max(0, SOAK_PERIOD_US-self.last_work_us)
                self.total_idle_us += idle
                self.max_idle_us = max(self.max_idle_us, idle)
                self.excess_idle_us += max(0, idle-ideal_idle)
        else:
            self.first_end_us = end
        self.last_end_us, self.last_work_us = end, work

    def group(self, label, mult, capture=False):
        c = self.chains[label]
        c['frame'] += 1
        first_event_ms = None
        wrapper_us = 0
        for slot in range(-1, mult-1):
            packet = self.attempt(c, slot, mult-1, SUCCESS, True) if slot >= 0 else None
            image = self.take('image', chain=label, mult=mult)
            if first_event_ms is None:
                first_event_ms = image['t']  # the source image is the group's first event
            if c['next_buffer'] is not None:
                require(image['buffer'] == c['next_buffer'], 'readback post-index continuity')
            check_image(image, label, c['gen'], c['frame'], slot, c['w'], c['h'])
            require(image['target'] != image['source'] and image['target'] and image['source'], 'image resources')
            if not c['source']:
                c['source'] = image['source']
            same(image, source=c['source'])
            if packet:
                same(image, source=packet['source'], target=packet['target'])
            require(image['fence'] > c['fence'] and image['completed'] == image['fence'], 'completed fence')
            c['fence'] = image['fence']
            require(image['buffer'] in {0,1}, 'current buffer index')
            assigned = c['targets'].setdefault(image['buffer'], image['target'])
            require(assigned == image['target'] and len(set(c['targets'].values())) == len(c['targets']),
                    'backbuffer identity/index')
            if capture and slot in {-1, 0}:
                filename = f'capture-{label}-g{c["gen"]}-f{c["frame"]}-s{slot}.ppm'
                self.take('capture', chain=label, gen=c['gen'], frame=c['frame'], slot=slot,
                          mult=mult, file=filename, buffer=image['buffer'], fence=image['fence'])
                check_capture(self.directory / filename, image)
                self.captures.append(filename)
            wrapper_us += self.present(c, 'image', 0, slot >= 0, 1, 1, {0}, image)
            self.images += 1
        last_event_ms = self.previous_time
        row = self.take('group', chain=label, gen=c['gen'], frame=c['frame'], mult=mult)
        self.group_time(row, first_event_ms, last_event_ms, wrapper_us)
        self.times.append(row['t'])
        self.groups += 1
        self.group_counts[mult] = self.group_counts.get(mult, 0)+1

    def retire(self, label):
        self.take('retire', chain=label, gen=self.chains[label]['gen'])
        del self.chains[label]

    def run(self):
        self.open('A')
        if self.name == 'soak':
            self.group('A', 2)
            # Peek only at event type to find end. All group contents and frame multipliers are predicted.
            while self.rows and self.rows[0]['event'] != 'retire':
                self.group('A', 2+self.groups%5)
            duration_us = self.last_end_us-self.first_end_us
            require(self.excess_idle_us <= max(MAX_SOAK_IDLE_US, duration_us//20),
                    'cumulative soak idle beyond pacing allowance')
            require(duration_us >= 300_000_000 and len(self.times) > 5 and
                    max(b-a for a,b in zip(self.times,self.times[1:])) < 60000, 'soak runtime/progress')
            require(set(self.group_counts) == set(range(2,7)), 'soak multipliers')
            self.retire('A')
        elif self.name == 'game':
            self.probes('A')
            self.group('A', 2, True); self.group('A', 3, True)
            self.resize('A', 640, 360)
            self.group('A', 4, True); self.group('A', 5, True)
            self.take('window', chain='A', gen=2, iconic=True)
            self.present(self.chains['A'], 'minimized', 0, True, 1, 1, None)
            self.take('window', chain='A', gen=2, iconic=False)
            self.resize('A', 320,180); self.group('A', 6, True)
            self.open('B'); self.probes('B'); self.group('B', 3)
            self.group('A', 2); self.retire('A'); self.group('B', 4); self.retire('B')
        else:
            self.open('B'); self.probes('A')
            if self.name == 'injected':
                self.group('A', 2)
            self.group('B', 2)
            result = EARLY if self.name == 'early' else INJECTED
            self.attempt(self.chains['A'], 0, 1, result, True)
            self.attempt(self.chains['A'], 0, 1, result, False)
            self.attempt(self.chains['B'], 0, 1, result, False)
            self.retire('A'); self.retire('B')
        audit = self.take('debug', errors=0)
        # The actual storage filter must admit both severe categories before DXGI
        # factory construction. Zero stored ERROR with unmeasured overflow is NOT
        # evidence of zero errors.
        require(audit.get('dxgiFilterApplied') is True, 'DXGI serious storage filter not proven')
        numeric = ('dxgiMessages', 'dxgiStored', 'dxgiAllowed', 'dxgiDenied',
                   'dxgiDiscarded', 'dxgiErrors', 'dxgiNonSeriousStored')
        require(all(type(audit.get(k)) is int and audit[k] >= 0 for k in numeric),
                'DXGI counter types/ranges')
        require(audit['dxgiDiscarded'] == 0,
                'DXGI messages discarded by storage limit')
        require(audit['dxgiStored'] == audit['dxgiMessages'] and
                audit['dxgiAllowed'] >= audit['dxgiStored'],
                'DXGI stored/retrieved/allowed counter mismatch')
        require(audit['dxgiErrors'] == 0 and audit['dxgiNonSeriousStored'] == 0,
                'DXGI serious-only diagnostic integrity')
        self.take('end')
        require(not self.rows, 'trailing events')
        result = dict(name=self.name, groups=self.groups, images=self.images, backendCalls=self.calls,
                    nativePresents=self.presents, acceptedNonTest=self.accepted,
                    testProbes=self.probe_count, lockRefusals=self.busy, groupCounts=self.group_counts,
                    firstCompletedMs=self.times[0], lastCompletedMs=self.times[-1],
                    completedSpanMs=self.times[-1]-self.times[0], captures=self.captures)
        result['dxgiAudit'] = {key: audit[key] for key in (
            'dxgiFilterApplied','dxgiMessages','dxgiStored','dxgiAllowed',
            'dxgiDenied','dxgiDiscarded','dxgiErrors','dxgiNonSeriousStored')}
        if self.name == 'soak':
            result['pacing'] = dict(targetUs=SOAK_PERIOD_US, maxIdleUs=self.max_idle_us,
                                    totalIdleUs=self.total_idle_us, excessIdleUs=self.excess_idle_us,
                                    excessBudgetUs=max(MAX_SOAK_IDLE_US, duration_us//20))
        return result


def rehashed_game_controls(rows, directory, pid):
    mutations = [('premature TEST readiness', 'present', 'ready', True, lambda r: r['purpose'] == 'probe'),
                 ('packet index', 'attempt', 'pi', 1, lambda r: r['slot'] == 0),
                 ('wrong generation', 'image', 'gen', 2, lambda r: r['slot'] == -1),
                 ('wrong generated pixel', 'image', 'moving', 0, lambda r: r['slot'] == 0)]
    results = []
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'corrupted.jsonl'
        for name, event, key, value, match in mutations:
            altered = list(rows)
            index = next(i for i,r in enumerate(rows) if r['event'] == event and match(r))
            require(rows[index][key] != value, 'control must change evidence')
            altered[index] = dict(rows[index], **{key: value})
            raw = b''.join(json.dumps(r, separators=(',',':')).encode()+b'\n' for r in altered)
            path.write_bytes(raw)
            digest = sha(raw)
            rehashed = read_trace(path, digest)
            try:
                Oracle('game', rehashed, directory, pid).run()
            except ValueError as err:
                results.append(dict(mutation=name, sha256=digest, rejected=str(err)))
            else:
                raise ValueError('oracle accepted rehashed mutation '+name)
    return results


def verify(directory):
    manifest = json.loads((directory/'evidence.json').read_bytes())
    require(manifest['profile'] in {'soak','smoke'}, 'profile')
    same(manifest, schema=1, **{'pass': True})
    names = ['soak'] if manifest['profile'] == 'soak' else ['early','injected','game']
    require([c['name'] for c in manifest['cases']] == names, 'child process order')
    pids = [c['pid'] for c in manifest['cases']]
    require(all(p > 0 for p in pids) and len(set(pids)) == len(names), 'distinct child processes')
    required = {'build.json','source-manifest.json','driver-build.log','caller-build.log',
                'driver-build-command.json','caller-build-command.json'}
    for name in names:
        required |= {name+'.jsonl',name+'.stderr.log'}
    require(required <= set(manifest['files']), 'missing source/build/case evidence')
    for name, record in manifest['files'].items():
        require(re.fullmatch(r'[a-zA-Z0-9_.-]+',name) and not name.startswith('.'), 'unsafe file')
        raw = (directory/name).read_bytes()
        require(len(raw) == record['bytes'] and sha(raw) == record['sha256'], 'artifact hash '+name)
    binary_checks = {}
    for name in ['game.exe','game-caller.dll']:
        record = manifest['binaries'][name]
        require(record['bytes'] > 0 and re.fullmatch('[0-9a-f]{64}', record['sha256']), 'binary receipt')
        binary_checks[name] = dict(recordedSha256=record['sha256'], bytes=record['bytes'],
                                   locallyRehashed=(directory/name).exists())
        if (directory/name).exists():
            require(sha((directory/name).read_bytes()) == record['sha256'], 'binary hash')
    source = json.loads((directory/'source-manifest.json').read_bytes())
    same(source, revision=BASE, tree=TREE)
    build = json.loads((directory/'build.json').read_bytes())
    same(build, production=BASE)
    require(build['compiler'] and build['sdk'] and build['version'], 'compiler/SDK')
    reports, controls = [], []
    for case in manifest['cases']:
        name = case['name']
        same(case, exit=0, timeout=False)
        filename = name+'.jsonl'
        rows = read_trace(directory/filename, manifest['files'][filename]['sha256'])
        reports.append(Oracle(name, rows, directory, case['pid']).run())
        if name == 'game':
            controls = rehashed_game_controls(rows, directory, case['pid'])
    captures = {n for r in reports for n in r['captures']}
    require(captures == {n for n in manifest['files'] if n.endswith('.ppm')}, 'capture set')
    return dict(profile=manifest['profile'], evidenceSha256=sha((directory/'evidence.json').read_bytes()),
                cases=reports, binaries=binary_checks, rehashedNegativeControls=controls,
                physicalDisplayObserved=False, privateHostExecuted=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--record', type=Path, required=True)
    args = p.parse_args()
    result = verify(args.evidence)
    with args.record.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)
        out.write('\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
