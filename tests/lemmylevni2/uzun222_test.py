"""Yerel WARP sonuç okuyucusu. Bütün örnekler yapaydır."""
import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

script = Path(__file__).resolve().parents[2] / 'tools/uzun222.py'


def series(load, pid, leak=False):
    var = load == 'variable'
    count, duration = (240, 1800000) if var else (720, 7200000)
    rows = [f'READY pid={pid} init_ms=150 duration={duration}']
    for i in range(count + 1):
        width = 2560 if var and i % 2 else 1920
        t = min(duration, (i+1)*(duration//count))
        mb = (200 if width == 2560 else 50) + (i if leak else min(i, 4))
        rows.append(f'SAMPLE {t} {100*i + pid} {i if var else 0} {width} {mb << 20} 50 2')
    rows.append(f'PASS elapsed_ms={duration} frames={100*count+pid} ABA={120 if var else 0}')
    return rows


class LongTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.count = 0

    def check(self, load, test, code, exitcode='0'):
        self.count += 1
        output = self.dir / str(self.count)
        ref = self.dir / 'off.txt'
        target = self.dir / 'installed.txt'
        ref.write_text('\r\n'.join(series(load, 1)), encoding='utf-16')
        target.write_text(''.join('2026-12-29T12:34:56.1234567Z '+r+'\n' for r in test), encoding='utf8')
        cp = subprocess.run([sys.executable, '-IB', script, '--load', load, '--off', ref,
                             '--installed', target, '--off-exit', '0', '--installed-exit', exitcode,
                             '--out', output], text=True, capture_output=True, timeout=20)
        self.assertEqual(cp.returncode, code, cp.stderr)
        return output

    def test_complete(self):
        for load in ('variable', 'steady'):
            out = self.check(load, series(load, 2), 0)
            r = json.loads((out / 'uzun.json').read_text(encoding='utf8'))
            self.assertEqual(r['runs']['installed']['aba'], 120 if load == 'variable' else 0)
            self.assertEqual(len(r['metrics']), 12 if load == 'variable' else 6)
            self.assertTrue(all(m['remaining'] == m['noise'] == 0 for m in r['metrics']))
            with (out / 'uzun.csv').open(encoding='utf8') as f:
                self.assertEqual(len(list(csv.DictReader(f))), 482 if load == 'variable' else 1442)

    def test_growth_and_log(self):
        r = self.check('variable', series('variable', 2, True), 1)
        entries = json.loads((r / 'uzun.json').read_text(encoding='utf8'))['metrics']
        suspect = [x for x in entries if x['state']=='şüpheli']
        self.assertEqual(len(suspect), 2)
        self.assertTrue(all(x['per_cycle']==2 and x['trend_per_min']==8 for x in suspect))
        rows = series('variable', 2)
        self.check('variable', rows[:-1]+['  log: [E] error']+rows[-1:], 2)

    def test_steady_gap(self):
        rows = series('steady', 2)
        self.check('steady', rows[:30]+rows[31:], 2)

    def test_incomplete(self):
        rows = series('variable', 2)
        for bad in (rows[-1:], rows[:-1], rows[:30]+rows[31:], rows[:2]+rows[1:],
                    rows[:2]+['SAMPLE 500 2']+rows[3:], rows+['FAIL'],
                    [rows[0].replace('pid=2','pid=0')]+rows[1:],
                    rows[:2]+[rows[2].replace('2560','1920')]+rows[3:],
                    rows[:-1]+[rows[-1].replace('ABA=120','ABA=119')],
                    rows[:-1]+[rows[-1].replace('frames=24002','frames=24001')],
                    series('variable', 1), series('steady', 2)):
            self.check('variable', bad, 3)
        self.check('variable', rows, 3, '1')


if __name__ == "__main__":
    unittest.main()
