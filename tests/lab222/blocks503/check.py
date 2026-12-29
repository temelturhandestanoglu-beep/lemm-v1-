"""Contracts that must hold before comparing measurements."""
import sys
from pathlib import Path
import hashlib
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SOURCE = HERE.parents[2]/'OptiScaler/dlssnr/amd/Ghost503.h'


class Contract(unittest.TestCase):
    def test_unchanged_product(self):
        raw = SOURCE.read_bytes().replace(b'\r\n', b'\n')
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '40eee3fb593f176a2bd3d32cdcef9682697a72570e14cd41caf15ce83b2ba386')

    def test_identity(self):
        from shader import make
        actual = SOURCE.read_text(encoding='utf8').split('GhostShader503[] = R"(', 1)[1].split(')";', 1)[0]
        self.assertEqual(make(1), actual)
        for step in [2, 4]:
            code = make(step)
            self.assertIn(f'#define BLOCK {step}\n', code)
            self.assertNotIn('Previous.Load(int3(q,0))', code)
            self.assertNotIn('Previous.Load(int3(p,0))', code)
            self.assertEqual(code.count('Previous.Load('), 2)
            self.assertEqual(code.count('NextGuide['), 1)
            self.assertIn('float(age)*.15625', code)
        for invalid in [0, 3, 8]:
            with self.assertRaises(ValueError):
                make(invalid)

    def test_exact_reads(self):
        from shader import exact
        for k in (2,4):
            h = exact(k)
            start = h.index('uint2 readExact(')
            end = h.index('uint age503(')
            self.assertEqual(h[start:end].count('readExact('),1)
            self.assertEqual(h[start:end].count('Previous.Load('),2)
            self.assertEqual(h[end:].count('readExact('),2)
            self.assertNotIn('Previous.Load(',h[end:])
            self.assertEqual(h.count('GroupMemoryBarrierWithGroupSync();'),2)

    def test_size(self):
        from shader import memory
        self.assertEqual([memory(2560,1440,k) for k in (1,2,4)], [88473600,44236800,33177600])
        self.assertEqual(memory(131,63,4), 131*63*8 + 33*16*16)
        self.assertEqual(memory(1,1,2), 24)


if __name__ == '__main__':
    unittest.main()
