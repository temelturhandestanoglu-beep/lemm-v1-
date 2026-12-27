"""25. seri için küçük, kayıtlardan bağımsız sayısal tanıklar."""
import csv
import io
from pathlib import Path
import tempfile
import unittest
import numpy as np
import replay25 as r


class Replay(unittest.TestCase):
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'sample'
            file.write_bytes(b'1')
            pin = r.digest(b'1')
            self.assertEqual(r.checked(file, pin), b'1')
            file.write_bytes(b'2')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                r.checked(file, pin)
        for size in (-1, 1):
            with self.assertRaises(ValueError):
                list(r.blocks(bytes(36*sum(r.CASES.values()) + size), ('V3',)))

    def test_layout(self):
        n = 36*sum(r.CASES.values())
        data = bytearray(n*2)
        data[36*11172*2 + 36*77044 + 18*77044 + 3] = 213
        blocks = dict(r.blocks(data, ('first', 'second')))
        self.assertEqual(blocks['dark/rise']['second'][1, 0, 1, 0], 213)
        self.assertEqual(len(r.ENTRANTS), 12)
        self.assertEqual(len(set(r.METHODS)), 16)
        self.assertEqual(len(r.JOBS)*len(r.NETS), 12)

    def test_int32_and_sign(self):
        y = np.zeros((2, 6, 1, 3), np.uint8)
        y[0, 0, 0] = (255, 0, 255)
        y[1, 0, 0] = (0, 255, 0)
        y[:, 1] = y[::-1, 0]
        totals = r.totals(r.fields(y))
        self.assertEqual(totals['movement'], [3*510**2, 3*255**2, 0, 0, 0])
        self.assertEqual(totals['chroma'][:2], [2*510**2]*2)
        self.assertEqual(totals['away'][:2], [765, 0])
        self.assertEqual(totals['toward'][:2], [765, 765])
        self.assertEqual(totals['cross'][:2], [765, 0])
        s = r.summary(totals, 1)
        self.assertEqual(s['trail'], 85)
        self.assertEqual(s['temporal'], 255)
        self.assertEqual(s['ages'], [255, 255, 0, 0, 0, 0])

    def test_complete_windows(self):
        xyz = np.array([(x, y, 1 if x == 3 else 2) for y in range(3, 8) for x in range(3, 9)])
        groups = r.windows(xyz)
        self.assertEqual([len(g) for g in groups], [1])
        base = np.ones((5, 30), np.int32)
        other = base.copy()
        other[0, 0] = 900
        other[2, 1] = 20
        hits = r.extremes(base, other, xyz, groups)
        self.assertEqual(hits['pixel']['delta'], 899)
        self.assertEqual(hits['patch'], dict(delta=19, value=44, v3=25, x=6, y=5, frame=5, age=4))
        with self.assertRaises(ValueError):
            r.extremes(base, other, xyz, [])
        for case, n in r.CASES.items():
            self.assertEqual(r.coordinates(case).shape, (n, 3))

    def test_exposure(self):
        pair = np.zeros((2, 6, 1, 3), np.uint8)
        baseline = pair.copy()
        flags = pair.copy()
        flags[0, 1::2, 0, 0] = 32
        xyz = np.array([[1, 2, 6]])
        pair[0, 0, 0, 2] = 7
        for tag in (0, 2, 4, 14):
            flags[0, 0, 0, 0] = tag
            with self.assertRaisesRegex(ValueError, 'maske'):
                r.changes(pair, baseline, flags, xyz)
        flags[0, 0, 0, 0] = 6
        self.assertEqual(r.changes(pair, baseline, flags, xyz)['moved'][0], [1, 0])
        pair[1, 0, 0, 2] = 7
        with self.assertRaisesRegex(ValueError, 'eş'):
            r.changes(pair, baseline, flags, xyz)

    def test_archive_if_present(self):
        root = Path(__file__).resolve().parent
        if (root / 'samples' / 'reach25').is_dir():
            rows = r.collect(root)
            self.assertEqual(len(rows), 128)
            hit = rows['alt', 'dark/rise', 'witness']['local']['chroma']['patch']
            self.assertEqual((hit['delta'], hit['value'], hit['v3']), (623, 728, 105))
            self.assertEqual(rows['alt', 'flat/walk60', 'witness']['movement'], 600)
            buf = io.StringIO()
            r.write_csv(rows, buf)
            table = list(csv.reader(io.StringIO(buf.getvalue())))
            self.assertEqual(len(table), 129)
            self.assertEqual(len({len(row) for row in table}), 1)
            self.assertEqual((root / 'metrics.csv').read_bytes(), buf.getvalue().encode())
        else:
            self.assertEqual(set(r.read_docs(root)), set(r.JOBS))


if __name__ == '__main__':
    unittest.main()
