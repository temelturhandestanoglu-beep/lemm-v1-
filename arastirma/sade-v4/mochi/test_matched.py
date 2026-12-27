import unittest
import numpy as np
from pathlib import Path
from tempfile import TemporaryDirectory
import matched as m
import graph as g


class MatchedTest(unittest.TestCase):
    def test_static(self):
        x,bar=m.pattern()
        self.assertEqual(bar.sum(),8*24*279)
        self.assertEqual(x.shape,(8,320,320,3))
        d=m.measure(x,x)
        self.assertEqual(d['reveal_n'],7*8*279)
        self.assertEqual(d['changed_vs_v3'],0)
        self.assertEqual(d['colour']['new'],0)
        self.assertEqual(d['rgb']['wall_rms_step'],0)

    def test_jump_and_strength(self):
        x,bar=m.pattern()
        a=x.copy()
        a[3,65,256,0]+=4
        a[4,120,58,:]+=9
        d=m.measure(a,x)
        self.assertEqual(d['changed_vs_v3'],2)
        self.assertEqual(d['colour']['new'],2)
        self.assertEqual(d['rgb']['new'],2)
        self.assertEqual(d['reveal_peak_vs_v3'],dict(x=58,y=120,t=4,code=9))
        self.assertGreater(d['wall_edges']['x_boundary']['delta_vs_v3'],0)

    def test_wrong_strengths(self):
        for method,info in g.EXTRA.items():
            self.assertIn(info['strength'],('1','2','3'))
            self.assertEqual(set(info['bindings']),set(g.build.PAIR))
            self.assertTrue(all(len(v)==64 and v not in g.build.PAIRS['v3'] for v in info['bindings'].values()))

    def test_validated_overlays(self):
        with TemporaryDirectory() as t:
            lab=Path(t)
            original=lab/'assets/small/dlssnr-amd/shaders/renodx'
            original.mkdir(parents=True)
            for name in (*g.build.PAIR,*[str(j) for j in range(41)]):(original/name).write_bytes(b'x')
            for method,info in g.EXTRA.items():
                with self.assertRaisesRegex(ValueError,'strength'):
                    g.overlay(lab,lab/'assets/small',method,'switch')
                path=lab/info['path']
                path.mkdir(parents=True)
                for name in g.build.PAIR:(path/name).write_bytes(b'x')
                with self.assertRaisesRegex(ValueError,'wrong research pair'):
                    g.overlay(lab,lab/'assets/small',method,info['strength'])

if __name__=='__main__':unittest.main()
