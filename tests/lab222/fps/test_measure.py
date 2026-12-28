"""Synthetic clocks and temporary profiles only. These tests produce no hardware report."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure as m


def write_trace(path, stamp=1, fg=False):
    lines = ['ProcessID,SwapChainAddress,CPUStartQPC,DisplayedTime,FrameType']
    # Exactly 90 s with two 50 ms intervals replaced by a 40 and a 60.
    for i in range(1801):
        current = stamp + i*50000 - (10000 if i == 100 else 0)
        lines.append(f'17,0xA,{current},25,Application')
        if fg:
            lines.append(f'17,0xA,{current},25,Intel XeSS-FG')
    path.write_text('\n'.join(lines), encoding='utf8')


class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_profile(self):
        path = self.root/'ölçüm.ini'
        original = b'\xef\xbb\xbf[DlssNr]\r\nMochizukiGhost503=true\r\nSade=2.00\r\n[X]\r\nLimit=93'
        path.write_bytes(original)
        for c in 'ABCD':
            modified = m.profile(original, c)
            self.assertEqual(modified.startswith(b'\xef\xbb\xbf'), True)
            self.assertTrue(modified.endswith(b'Sade=2.00\r\n[X]\r\nLimit=93'))
            self.assertEqual(b'MochizukiGhost503=true' in modified, c in 'BD')
            self.assertEqual(b'MochizukiBoilFilter=0.2' in modified, c in 'CD')
            self.assertEqual(m.profile(modified, c), modified)
        with self.assertRaises(ValueError):
            m.profile(original, 'E')
        with self.assertRaises(ValueError):
            m.profile(original+b'\n[DLSSNR]', 'A')
        with self.assertRaises(ValueError):
            m.profile(b'[DlssNr]\nx=1\nMOCHIZUKIGHOST503=1\nMochizukiGhost503=false', 'A')
        child = [sys.executable, '-IB', '-c',
                 'import sys,pathlib;p=pathlib.Path(sys.argv[1]);assert b"MochizukiGhost503=false" in p.read_bytes();'
                 'p.write_bytes(b"game saved config");sys.exit(int(sys.argv[2]))', str(path)]
        m.run(path, 'C', child+['0'])
        self.assertEqual(path.read_bytes(), original)
        with self.assertRaises(subprocess.CalledProcessError):
            m.run(path, 'C', child+['1'])
        self.assertEqual(path.read_bytes(), original)
        backup = m.backup_path(path)
        backup.write_bytes(original)
        path.write_bytes(b'interrupted')
        with self.assertRaises(FileExistsError):
            m.run(path, 'A', child+['0'])
        m.restore(path)
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse(backup.exists())

    def test_trace(self):
        f = self.root/'test.csv'
        write_trace(f, fg=True)
        report = m.trace(f, 17, 1000000, 'XeFG 2x')
        self.assertEqual((report['real'], report['generated'], report['total']), (1800, 1800, 3600))
        self.assertEqual((report['fps'], report['total_fps']), (20, 40))
        self.assertEqual((report['over50'], report['worst_ms'], report['p99_ms']), (1, 60, 50))
        self.assertAlmostEqual(report['low1_fps'], 18000/910)
        for pid, hz, fg in [(17, 1000000, 'off'), (17, 100000, 'XeFG 2x'), (9, 1000000, 'XeFG 2x')]:
            with self.assertRaises(ValueError):
                m.trace(f, pid, hz, fg)
        original = f.read_text()
        for kind in ('Unknown', 'Application'):
            f.write_text(original.replace('Intel XeSS-FG', kind, 1))
            with self.assertRaises(ValueError):
                m.trace(f, 17, 1000000, 'XeFG 2x')

    def test_logs(self):
        def sample(k, n):
            return 'INFO LemmyGhost503 path='+k+' '+' '.join(v+'='+str(n) for v in m.COUNTS)
        lines = [sample('SR', 1), sample('Present', 2), sample('SR', 13), sample('Present', 45)]
        deltas = m.log_deltas(lines)
        self.assertEqual((deltas['SR']['history'], deltas['Present']['calls']), (12, 43))
        with self.assertRaises(ValueError):
            m.log_deltas(lines+[sample('SR', 1)])

    def test_statistics(self):
        for df, value in [(1, 6.31375), (4, 2.13185), (5, 2.01505), (30, 1.69726)]:
            self.assertAlmostEqual(m.critical(df), value, places=5)
        def entry(fps):
            return {'fps': fps, 'low1_fps': fps, 'p99_ms': 1000/fps, 'mean_ms': 1000/fps, 'over50': 0}
        entries = [{'a': entry(100), 'b': entry(fps)} for fps in [101, 100, 100, 99, 98]]
        report = m.compare(entries, 'a', 'b')
        self.assertAlmostEqual(report['fps']['mean_loss_pct'], .4)
        self.assertGreater(report['fps']['upper95_pct'], 1)
        self.assertFalse(report['fps']['within_limit'])
        self.assertFalse(m.compare(entries[:1], 'a', 'b')['fps']['within_limit'])

    def test_analysis(self):
        # Temp-only synthetic rows exercise the decision logic, never written to evidence or distributed.
        temp = copy.deepcopy(m.EMPTY)
        temp['candidate_sha'] = 'a'*40
        temp['context'] = dict.fromkeys(temp['context'], 'fixture')
        temp['context'].update(hardware=True, gpu='test adapter', nr_path='SR', fg='off',
                               cpu_or_gpu_bound='CPU', vsync=False, fps_limit=0, sade=2, real_depth=True,
                               model='Silver Optimized', model_sha256='1'*64,
                               profile_sha256_excluding_filters='2'*64)
        self.assertEqual(list(reversed(m.order(1, True))), m.order(2, True))
        doc = json.loads(json.dumps(m.plan(temp, 5, True)))
        for i, row in enumerate(doc['runs']):
            name = str(i)+'.csv'
            write_trace(self.root/name, 1+i)
            row.update(csv=name, pid=17, qpc_hz=1000000, same_context_verified=True, app_clock_verified=True,
                       real_model_and_history_ready=True, settle_seconds=3, limit_masked=False,
                       image_verified=True, latency_verified=True, recurring_new_stutter=False)
            row['telemetry'] = dict.fromkeys(row['telemetry'], 1)
            row['telemetry'].update(changed_pixels=int(row['ghost503']), completed_503=1800*int(row['ghost503']),
                                    network_calls=1800)
            if row['ghost503']:
                counters = dict.fromkeys(m.COUNTS, 1000)
                counters.update(with_boil=1000 if row['boiling'] else 0)
                if not row['tag'].startswith('old'):
                    counters.update(dict.fromkeys(m.REASONS, 0))
                row.update(counters={'SR': counters})
        result = m.analyze(doc, self.root)
        self.assertTrue(result['cell_within_limits'], result['blockers'])
        self.assertEqual(result['comparisons']['labE-newD']['mean_delta_ms'], 0)
        first = doc['runs'][0]
        first['context']['driver'] = 'other'
        with self.assertRaises(ValueError):
            m.analyze(doc, self.root)
        first['context'] = doc['context']
        first['limit_masked'] = True
        new = next(r for r in doc['runs'] if r['tag'] == 'newB')
        new['counters']['SR'].update(history=999, gap=1)
        new['telemetry']['warm_filter_gpu_ms'] = None
        result = m.analyze(doc, self.root)
        self.assertFalse(result['cell_within_limits'])
        for text in ('limit_masked', 'reduced history', 'missing warm_filter_gpu_ms'):
            self.assertIn(text, str(result['blockers']))
        doc['runs'][1]['csv'] = first['csv']
        with self.assertRaises(ValueError):
            m.analyze(doc, self.root)


if __name__ == '__main__':
    unittest.main(verbosity=2)
