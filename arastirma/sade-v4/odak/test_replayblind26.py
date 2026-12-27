"""Taşınabilir iz denetimi ve sınır örnekleri."""
import io
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

import numpy as np
import replayblind26 as r


class Replay(unittest.TestCase):
    def test_pin(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'sample'
            pin = sha256(b'\x01').hexdigest()
            path.write_bytes(b'\x01')
            self.assertEqual(r.checked(path, pin), b'\x01')
            path.write_bytes(b'\x00')
            with self.assertRaises(ValueError):
                r.checked(path, pin)

    def test_small(self):
        x = np.zeros((2, 6, 1, 3), np.uint8)
        y = x.copy()
        y[0, 1, 0, 0] = 1
        y[0, 2:, 0, 0] = 3
        pixels = {'V3': x, 'echo': y}
        jumps = {k: {'scene': {c: {'new': [0, int(k == 'echo'), 0, 0, 0]} for c in ('step', 'colour')}}
                 for k in pixels}
        actual = r.small_steps(pixels, jumps)['echo']
        self.assertEqual(actual['step_any'], [1, 1, 0, 0, 0])
        self.assertEqual(actual['colour_any'], [1, 1, 0, 0, 0])
        jumps['echo']['scene']['colour']['new'][1] = 0
        with self.assertRaises(ValueError):
            r.small_steps(pixels, jumps)

    def test_signed(self):
        x = np.zeros((2, 6, 2, 3), np.uint8)
        x[0, ::2, 0] = (0, 255, 0)
        x[0, 1::2, 0] = (255, 0, 0)
        x[1] = x[0, ::-1]
        a = r.effect(x, x[::-1], np.array([True, False]))
        self.assertEqual(a['residual']['peak'], 510)
        self.assertEqual(a['residual']['opponent_peak'], 1020)
        self.assertEqual(a['residual']['moving'], [2*1020**2]*5)
        self.assertEqual(a['crossed'], a['event'])
        self.assertEqual(a['internal']['peak'], 0)

    def test_evidence(self):
        doc, cap, scene, _, _ = r.inputs()
        self.assertEqual(len(doc['records']), 16)
        self.assertEqual(scene['frames_per_method'], 192)
        self.assertEqual(len(cap['methods']), 7)
        rows = [r.csv_row(tag, k, v) for tag, v in doc['records'].items() for k in r.NAMES]
        self.assertEqual(len(rows), 112)
        for column, wins in ((3, 16), (4, 4), (5, 9)):
            self.assertEqual(sum(e[column] < c[column] for c, e in zip(rows[::7], rows[6::7])), wins)
        self.assertEqual(sum(e[8] for e in rows[6::7]), 2315)
        self.assertEqual(max(e[12] for e in rows[6::7]), 70179)

    @unittest.skipUnless((r.D/'samples').is_dir(), 'Tam ham kayıt ZIP içinde')
    def test_archive(self):
        manifest = (r.D/'SHA256SUMS').read_text().splitlines()
        for line in manifest:
            pin, path = line.split('  ', 1)
            r.checked(r.D/path, pin)
        table = io.StringIO()
        r.export(r.replay(r.D/'samples'), table)
        self.assertEqual((r.D/'metrics.csv').read_bytes(), table.getvalue().encode())


if __name__ == '__main__':
    unittest.main()
