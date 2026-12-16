"""Synthetic LemmyHitch v1 windows. No game files or Windows dependencies."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from . import review
else:
    import review


BASE = ("[info] LemmyHitch v=1 lane=base tid=17 fps=60 n=500 us=10000000 p99us=20000 maxus=50000 "
        "events=2 slow=3 ge100ms=0 excessus=75000 slowNRus=6000 slowLemmyPSOus=4000 "
        "slowAllocUs=3000 slowHandoffUs=200 sdkSamples=500 queued=850 sdkNonNominal=2")
OUTPUT = "[info] LemmyHitch v=1 lane=output tid=17 n=512 us=4096000 p99us=8000 maxus=8000"
CALLS = " nrCalls=500 psoCalls=4 allocCalls=1000 handoffCalls=2"


class Review(unittest.TestCase):
    def test_separate_lanes_and_window_peaks(self):
        doc = review.summarize(['other log', BASE, OUTPUT, BASE.replace('p99us=20000', 'p99us=22000')])
        a, b = doc['base'][0], doc['output'][0]
        self.assertEqual((a['n'], a['us'], a['events'], a['slow']), (1000, 20000000, 4, 6))
        self.assertEqual((a['eventsPerMinute'], a['excessMsPerMinute']), (12, 450))
        self.assertEqual((a['highestWindowP99us'], a['maxus']), (22000, 50000))
        self.assertNotIn('p99us', a)
        self.assertEqual((a['slowNRus'], a['slowLemmyPSOus'], a['slowAllocUs'], a['slowHandoffUs']),
                         (12000, 8000, 6000, 400))
        self.assertEqual((a['sdkSamples'], a['queued'], a['sdkNonNominal']), (1000, 1700, 4))
        self.assertEqual((b['n'], b['maxus']), (512, 8000))
        self.assertFalse({'events', 'fps', 'slow', 'eventsPerMinute'} & b.keys())

    def test_burst_crosses_window_as_in_meter_cpp(self):
        first = ("LemmyHitch v=1 lane=base tid=1 fps=30 n=7 us=10350666 p99us=10000000 maxus=10000000 "
                 "events=3 slow=4 ge100ms=2 excessus=10034000 slowNRus=12000 slowLemmyPSOus=6000 "
                 "slowAllocUs=2000 slowHandoffUs=0 sdkSamples=2 queued=3 sdkNonNominal=1")
        tail = ("LemmyHitch v=1 lane=base tid=1 fps=30 n=1 us=10000001 p99us=10000001 maxus=10000001 "
                "events=0 slow=1 ge100ms=1 excessus=9950001 slowNRus=0 slowLemmyPSOus=0 "
                "slowAllocUs=0 slowHandoffUs=0 sdkSamples=0 queued=0 sdkNonNominal=0")
        a = review.summarize([first, tail])['base'][0]
        self.assertEqual((a['events'], a['slow'], a['ge100ms'], a['excessus']), (3, 5, 3, 19984001))

    def test_missing_calls_are_unknown(self):
        g = review.summarize([BASE + CALLS] * 2)['base'][0]
        self.assertEqual((g['nrCalls'], g['psoCalls'], g['allocCalls'], g['handoffCalls']), (1000, 8, 2000, 4))
        for rows in [[BASE], [BASE, BASE + CALLS], [BASE + CALLS, BASE]]:
            self.assertIsNone(review.summarize(rows)['base'][0]['nrCalls'])
        for calls in [CALLS.replace('nrCalls=500', 'nrCalls=-1'), CALLS.replace('psoCalls=4', 'psoCalls=0')]:
            with self.assertRaises(ValueError):
                review.summarize([BASE + calls])

    def test_thread_and_fps_guards(self):
        other = BASE.replace('tid=17', 'tid=99')
        changed = BASE.replace('fps=60', 'fps=50').replace('excessus=75000', 'excessus=60000')
        mixed = review.summarize([BASE, other, changed, OUTPUT, OUTPUT.replace('tid=17', 'tid=99')])
        self.assertEqual((len(mixed['base']), len(mixed['output'])), (3, 2))
        for doc in [mixed, review.summarize([changed]), review.summarize([OUTPUT])]:
            with self.assertRaises(ValueError):
                review.compare(review.summarize([BASE]), doc)

    def test_normalize_before_comparing_and_allow_new_tid(self):
        a = review.summarize([BASE, OUTPUT] * 5)
        other = BASE.replace('tid=17', 'tid=99').replace('events=2', 'events=1')
        b = review.summarize([other] * 10)
        diff = review.compare(a, b)
        self.assertEqual(diff['eventRateChangePct'], -50)
        self.assertEqual(diff['excessRateChangePct'], 0)

    def test_sparse_and_zero(self):
        full = review.summarize([BASE] * 5)
        small = review.summarize([BASE])
        empty = review.summarize([BASE.replace('events=2', 'events=0')])
        for a, b in [(small, full), (full, small), (empty, full)]:
            diff = review.compare(a, b)
            self.assertIsNone(diff['eventRateChangePct'])
            self.assertIsNone(diff['excessRateChangePct'])
            self.assertTrue(diff['warning'])

    def test_reject_missing_or_malformed_measurements(self):
        for bad in ['LemmySDR v=1', BASE.replace('v=1', 'v=0'), BASE.replace('lane=base', 'lane=fg'),
                    BASE.replace('slowLemmyPSOus', 'slowPSOus'), BASE + ' n=5', BASE.rsplit(' ', 1)[0],
                    BASE.replace('n=500', 'n=0'), BASE.replace('us=10000000', 'us=-2'),
                    BASE.replace('events=2', 'events=4'), BASE.replace('p99us=20000', 'p99us=70000')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                review.summarize([bad])
        with self.assertRaises(ValueError):
            review.summarize([BASE, OUTPUT + ' fps=30'])

    def test_cli_private(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'private-user.log'
            args = [sys.executable, '-B', review.__file__, str(path)]
            for text in [None, 'private-user.log', (BASE + '\n') * 5]:
                if text:
                    path.write_text(text, encoding='utf-8-sig')
                proc = subprocess.run(args, capture_output=True)
                self.assertNotIn(b'private-user', proc.stdout + proc.stderr)
                if text and BASE in text:
                    self.assertEqual(proc.returncode, 0)
                    self.assertEqual(json.loads(proc.stdout)['A']['base'][0]['events'], 10)
                    pair = subprocess.run(args + [str(path)], capture_output=True, check=True)
                    self.assertEqual(json.loads(pair.stdout)['B_vs_A']['eventRateChangePct'], 0)
                    self.assertNotIn(b'private-user', pair.stdout + pair.stderr)
                else:
                    self.assertNotEqual(proc.returncode, 0)


if __name__ == '__main__':
    unittest.main()
