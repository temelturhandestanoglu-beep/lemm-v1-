"""Behavioral negative controls. Recompute the evidence digest after each mutation."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from verify import Oracle, scene, check_image, check_readiness, read_trace, require


class OracleControls(unittest.TestCase):
    def verify_rows(self, rows):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'control.jsonl'
            raw = ''.join(json.dumps(row) + '\n' for row in rows).encode()
            path.write_bytes(raw)
            # Digest is correct even for deliberately corrupted evidence.
            rows = read_trace(path, hashlib.sha256(raw).hexdigest())
            ready = False
            for row in rows:
                if row['event'] == 'present':
                    ready = check_readiness(row, ready, 1)
                else:
                    require(ready, 'early readiness')
                    check_image(row, 'A', 1, 1, 0, 320, 180)

    def test_controls(self):
        # Explicit expected RGBA samples from a 3x group's first synthetic image.
        present = dict(event='present', gen=1, flags=0, hr=0, delta=1, ready=1)
        image = dict(event='image', gen=1, frame=1, slot=0, w=320, h=180,
                     x=32, y=62, anchor=0xff011101, moving=0xff229501,
                     outside=0xff20160c, sourceShape=0xff328e01)
        self.verify_rows([present, image])
        for field, val in [('anchor', 0), ('moving', 0), ('x', 30), ('slot', 1), ('gen', 2)]:
            with self.subTest(field=field):
                corrupted = dict(image, **{field: val})
                with self.assertRaises(ValueError):
                    self.verify_rows([present, corrupted])
        for change in [dict(flags=1), dict(gen=2), dict(hr=0x087a0001), dict(delta=0)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.verify_rows([dict(present, **change), image])


def synthetic_soak(work_us, gap_us, case='', groups=None):
    """Complete test-only trace. Real native execution never uses this generator."""
    start = 100_000
    period = work_us+gap_us
    groups = groups or (300_000_000 + period-1)//period+1
    yield dict(event='start', t=0, case='soak', pid=123, displayObserved=False)
    yield dict(event='device', t=1, warp=True, debug=0, info=0, dxgiDebug=0, vendor=1)
    prefix = dict(chain='A', gen=1)
    yield dict(event='open', t=2, **prefix, w=320, h=180, visible=True, factoryHr=0, queueHr=0,
               queue=10, resolved=10, list=11)
    yield dict(event='feature', t=3, **prefix, capacity=5, handle=12)
    calls = fence = 0
    index = 0
    for i in range(groups):
        begin = start + i*period
        if case == 'overlap' and i == 1:
            begin = start + work_us-1
        end = begin+work_us
        frame, mult = i+1, 2+i%5
        for ordinal in range(mult):
            slot = ordinal-1
            # Restart the recorded index once while preserving correct local rotation.
            if case == 'discontinuous' and i == 0 and ordinal == 1:
                index = 1-index
            target = 20+index
            image_us = begin + work_us*(2*ordinal+1)//(2*mult+1)
            if slot >= 0:
                yield dict(event='attempt', t=image_us//1000, **prefix, frame=frame, slot=slot,
                           count=mult-1, result=1, before=calls, after=calls+1, pf=frame, pi=slot,
                           pc=mult-1, pg=1, w=320, h=180, source=19, target=target,
                           queue=10, list=11, handle=12)
                calls += 1
            fence += 1
            image_ms = image_us//1000
            if case == 'outside' and i == ordinal == 0:
                image_ms = begin//1000-1
            yield dict(event='image', t=image_ms, **prefix, frame=frame, slot=slot, mult=mult, w=320,h=180,
                       **scene('A',1,frame,slot,320,180), buffer=index, source=19, target=target,
                       fence=fence, completed=fence)
            after = index if case == 'constant' else 1-index
            wrapper = work_us//(4*mult)
            if case == 'overspend' and i == 0:
                wrapper = 250_001
            yield dict(event='present', t=(begin+work_us*(2*ordinal+2)//(2*mult+1))//1000,
                       **prefix, purpose='image', flags=0, hr=0, delta=1, local=1, one=slot>=0,
                       buffer=index, postBuffer=after, ready=True, wrapperUs=wrapper, nativeUs=max(0,wrapper-1))
            index = after
        yield dict(event='group', t=end//1000, **prefix, frame=frame, mult=mult,
                   beginUs=begin, endUs=end, workUs=work_us)
    yield dict(event='retire', t=end//1000, **prefix)
    yield dict(event='debug', t=end//1000, errors=0,
               dxgiFilterApplied=(case != 'filter-missing'), dxgiMessages=0,
               dxgiStored=(1 if case == 'stored-mismatch' else 0), dxgiAllowed=0,
               dxgiDenied=19, dxgiDiscarded=(1 if case == 'overflow' else 0),
               dxgiErrors=0, dxgiNonSeriousStored=(1 if case == 'severity-leak' else 0))
    yield dict(event='end', t=end//1000)


class SoakEvidenceControls(unittest.TestCase):
    def replay(self, work, gap, case=''):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'soak.jsonl'
            digest = hashlib.sha256()
            with path.open('wb') as f:
                for row in synthetic_soak(work, gap, case):
                    line = json.dumps(row, separators=(',', ':')).encode()+b'\n'
                    f.write(line)
                    digest.update(line)
            rows = read_trace(path, digest.hexdigest())
            return Oracle('soak', rows, path.parent, 123).run()

    def test_50ms_cadence(self):
        report = self.replay(40_000, 10_000)
        self.assertEqual(report['completedSpanMs'], 300_000)
        self.assertEqual(report['groups'], 6001)
        self.assertEqual(report['pacing']['totalIdleUs'], 60_000_000)
        self.assertEqual(report['pacing']['excessIdleUs'], 0)

    def test_slow_busy(self):
        # 30 sustained 10s intervals, without artificial inter-group waits.
        report = self.replay(10_000_000, 0)
        self.assertEqual(report['groups'], 31)
        self.assertEqual(report['completedSpanMs'], 300_000)

    def test_elapsed_without_work(self):
        with self.assertRaisesRegex(ValueError, 'single soak idle'):
            self.replay(850, 49_999_150)

    def test_accumulated_idle(self):
        # Each gap individually fits the 1 s allowance. Extra idle totals 30 s.
        with self.assertRaisesRegex(ValueError, 'cumulative soak idle'):
            self.replay(900_000, 100_000)

    def test_serial_present_budget(self):
        with self.assertRaisesRegex(ValueError, 'serial Present duration'):
            self.replay(100_000, 0, 'overspend')

    def test_event_outside_group(self):
        with self.assertRaisesRegex(ValueError, 'event time outside'):
            self.replay(3_000_000, 0, 'outside')

    def test_submillisecond_overlap(self):
        # First end has a 123us fraction. The next begin overlaps it by 1us.
        with self.assertRaisesRegex(ValueError, 'overlapping groups'):
            self.replay(3_000_123, 0, 'overlap')

    def test_missing_dxgi_filter(self):
        with self.assertRaisesRegex(ValueError, 'DXGI serious storage filter'):
            self.replay(10_000_000, 0, 'filter-missing')

    def test_dxgi_overflow(self):
        with self.assertRaisesRegex(ValueError, 'DXGI messages discarded'):
            self.replay(10_000_000, 0, 'overflow')

    def test_dxgi_stored_mismatch(self):
        with self.assertRaisesRegex(ValueError, 'DXGI stored/retrieved'):
            self.replay(10_000_000, 0, 'stored-mismatch')

    def test_dxgi_nonserious_leak(self):
        with self.assertRaisesRegex(ValueError, 'DXGI serious-only'):
            self.replay(10_000_000, 0, 'severity-leak')

    def test_buffer_progression(self):
        # Both packet target and image target agree with the corrupted pre-index.
        for kind, message in [('constant', 'flip-discard rotation'),
                              ('discontinuous', 'post-index continuity')]:
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, message):
                self.replay(40_000, 10_000, kind)


if __name__ == '__main__':
    unittest.main()
