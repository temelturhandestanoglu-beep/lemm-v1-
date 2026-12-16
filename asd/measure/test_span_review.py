"""Synthetic windows in the native LemmySpan v1 log format."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from . import span_review as sr
else:
    import span_review as sr


ROW = ('[info] LemmySpan v=1 tid=12 fps=30 n=320 us=10600000 slow=6 lost=0 stale=0 failed=0 '
       'gfx=3 compute=2 stream=8 alloc=13 localPso=2 localAlloc=1 workerPso=2 workerAlloc=2 '
       'buckets=300,4,5,5,1,2,2,1')
EMPTY = ('LemmySpan v=1 tid=12 fps=30 n=512 us=7000000 slow=0 lost=0 stale=0 failed=1 '
         'gfx=0 compute=0 stream=0 alloc=0 localPso=0 localAlloc=0 workerPso=0 workerAlloc=0 '
         'buckets=512,0,0,0,0,0,0,0')


class SpanReview(unittest.TestCase):
    def test_native_four_frames(self):
        # Mirrors the first completed window from probe/test_spans.cpp.
        line = ('LemmySpan v=1 tid=11 fps=30 n=4 us=10000000 slow=2 lost=0 stale=0 failed=1 '
                'gfx=1 compute=1 stream=1 alloc=2 localPso=1 localAlloc=1 workerPso=1 workerAlloc=1 '
                'buckets=1,1,0,0,0,0,1,1')
        doc = sr.summarize([line])
        self.assertEqual(doc['slowPct'], 50)
        self.assertEqual(doc['pso']['with'], dict(n=2,slow=1,slowPct=50))
        self.assertEqual(doc['pso']['without'], dict(n=2,slow=1,slowPct=50))
        self.assertEqual(doc['alloc']['with'], dict(n=2,slow=2,slowPct=100))
        self.assertEqual(doc['alloc']['without'], dict(n=2,slow=0,slowPct=0))
        self.assertEqual(doc['both']['shareOfSlowPct'], 50)
        self.assertEqual(doc['calls']['failed'], 1)

    def test_successful_completions_need_a_matching_frame(self):
        for key in ('gfx','compute','stream','alloc'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                sr.summarize([EMPTY.replace(key+'=0',key+'=1')])

    def test_absent_unexposed_group(self):
        one = ('LemmySpan v=1 tid=4294967295 fps=500 n=1 us=10000000 slow=1 lost=0 stale=0 failed=0 '
               'gfx=0 compute=0 stream=3 alloc=0 localPso=1 localAlloc=0 workerPso=1 workerAlloc=0 '
               'buckets=0,0,0,0,0,1,0,0')
        doc = sr.summarize([one])
        self.assertEqual(doc['pso']['with']['n'], 1)
        self.assertIsNone(doc['pso']['without']['slowPct'])
        self.assertEqual(doc['pso']['shareOfSlowPct'], 100)

    def test_conditional_rates_and_overlapping_threads(self):
        d = sr.summarize([ROW])
        self.assertEqual((d['n'], d['slow'], d['slowPct']), (320, 6, 1.875))
        self.assertEqual(d['calls']['pso'], 13)
        self.assertEqual(d['pso']['with'], dict(n=12, slow=3, slowPct=25.0))
        self.assertEqual(d['pso']['without']['n'], 308)
        self.assertEqual(d['alloc']['with']['n'], 13)
        self.assertEqual(d['alloc']['without']['slow'], 3)
        self.assertEqual(d['either']['with']['slow'], 5)
        self.assertEqual(d['both']['with']['slow'], 1)
        self.assertEqual(d['pso']['shareOfSlowPct'], 50.0)
        self.assertEqual(d['slowOverlap']['localPso'], 2)
        self.assertEqual(d['slowOverlap']['workerPso'], 2)

    def test_counts_are_pooled_before_dividing(self):
        d = sr.summarize(['LemmyHitch v=1 lane=base tid=7', ROW, EMPTY,
                          'LemmyHitch v=1 lane=output tid=99', 'LemmySpan v=1 lane=fg n=9'])
        self.assertEqual((d['windows'], d['n'], d['us']), (2, 832, 17600000))
        self.assertAlmostEqual(d['slowPct'], 600/832)
        self.assertAlmostEqual(d['pso']['without']['slowPct'], 300/820)
        self.assertEqual(d['calls']['failed'], 1)
        self.assertEqual(d['calls']['pso'], 13)

    def test_exclude_entire_incomplete_window_once(self):
        bad = ROW.replace('lost=0 stale=0', 'lost=8 stale=2').replace('failed=0', 'failed=9')
        d = sr.summarize([EMPTY, bad, ROW.replace('stale=0','stale=1')])
        self.assertEqual((d['windows'], d['n'], d['slow'], d['calls']['failed']), (1, 512, 0, 1))
        self.assertEqual(d['excluded'], dict(windows=2,n=640,us=21200000,lost=8,stale=3,failed=9))
        self.assertIsNone(d['pso']['with']['slowPct'])
        self.assertIsNone(d['pso']['shareOfSlowPct'])
        self.assertEqual(d['pso']['without']['slowPct'], 0)
        d = sr.summarize([bad])
        self.assertIsNone(d['slowPct'])
        self.assertIsNone(d['either']['without']['slowPct'])

    def test_reject_mixed_runs_and_unknown_data(self):
        for log in ([ROW, ROW.replace('tid=12','tid=13')],
                    [ROW, ROW.replace('fps=30','fps=60').replace('lost=0','lost=1')],
                    ['LemmyHitch v=1 lane=base'], ['OtherLemmySpan '+ROW.split('LemmySpan ')[1]],
                    ['LemmySpan v=1 lane=output tid=4'], []):
            with self.assertRaises(ValueError):
                sr.summarize(log)

    def test_reject_inconsistent_counts(self):
        for key,value in [('v=1','v=2'),('tid=12','tid=0'),('tid=12','tid=4294967296'),
                          ('n=320','n=513'),('fps=30','fps=9'),('fps=30','fps=501'),
                          ('us=10600000','us=9999999'),('slow=6','slow=5'),
                          ('failed=0','failed=18446744073709551616'),('gfx=3','gfx=+3'),
                          ('stream=8','stream=-1'),('stream=8','stream=7'),('workerPso=2','workerPso=0'),
                          ('alloc=13','alloc=12'),('localPso=2','localPso=4'),
                          ('workerAlloc=2','workerAlloc=4'),('lost=0','lost=٠'),
                          ('300,4','301,4'),('300,4','300,4,0'),('300,4','304'),
                          ('300,4','300,'),('alloc=13',''),('lost=0','lost=0 lost=2'),
                          ('stale=0','stale=0 extra=1')]:
            with self.subTest(old=key,new=value), self.assertRaises(ValueError):
                sr.summarize([ROW.replace(key,value)])
        with self.assertRaises(ValueError):
            sr.summarize([EMPTY.replace('us=7000000','us=0')])

    def test_cli_does_not_print_path_or_bad_content(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/'private-path.log'
            args = [sys.executable, '-I', '-B', sr.__file__, str(p)]
            for text in (None, ROW+' private-data', ROW):
                if text:
                    p.write_text(text,encoding='utf-8-sig')
                result = subprocess.run(args, capture_output=True, timeout=15)
                self.assertNotIn(b'private-',result.stderr+result.stdout)
                if text==ROW:
                    self.assertEqual(result.returncode,0)
                    self.assertEqual(json.loads(result.stdout)['n'],320)
                else:
                    self.assertNotEqual(result.returncode,0)


if __name__ == '__main__':
    unittest.main()
