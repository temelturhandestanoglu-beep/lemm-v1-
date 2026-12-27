from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import graph as g

def log():
    lines = list(g.load(g.EVIDENCE/'wave40b.json')['probe1'])
    lines.extend(['[nr] network CC_SMALL_FP8 (caller)', '76 of 76 layers have a kernel',
                  'model=Small steps=77 extent=320x320','Sade slot=3 strength=3','scene=stripe'])
    for t in range(4):
        calls=2 if not t else 1
        lines.append(f'frame={t} calls={calls} dispatches={77*calls} cumulative_history={t} changed=12 R=0..255')
    return '\n'.join(lines+['TRAINED_SMOKE_PASS',''])

class TestGraph(unittest.TestCase):
    def test_synthetic(self):
        self.assertEqual(g.validate_log(log(),0,'small','stripe',4)[:2],(320,320))

    def test_bad_log(self):
        for old,new in [('strength=3','strength=2'),('calls=2','calls=1'),('TRAINED_SMOKE_PASS',''),
                        ('frame=3','frame=2'),('dispatches=154','dispatches=153'),('scene=stripe','scene=bare'),
                        ('frame=0','VUID-A\nframe=0'),('frame=1','SYNC-HAZARD\nframe=1'),('steps=77','steps=76'),
                        ('cumulative_history=3','cumulative_history=0'),('steps=77','fallback steps=77')]:
            with self.subTest(old=old,new=new),self.assertRaises(ValueError):
                g.validate_log(log().replace(old,new),0,'small','stripe',4)

    def test_bad_identity(self):
        for arg in [(77,'small','stripe',4),(0,'silver','stripe',4),(0,'small','bare',4),(0,'small','stripe',5)]:
            with self.assertRaises(ValueError):g.validate_log(log(),*arg)

    def test_raw(self):
        with TemporaryDirectory() as t:
            p=Path(t)/'file'
            pair=bytes([0,5,4,255,254,3,2,255])
            p.write_bytes(pair*2)
            info=[[0,254]]*2
            self.assertEqual(len(g.check_pixels(p,2,1,info)),2)
            for bad in (pair,pair*3,pair+pair[:-1]+bytes([1]),pair+bytes([5])+pair[1:]):
                p.write_bytes(bad)
                with self.assertRaises(ValueError):g.check_pixels(p,2,1,info)

if __name__=='__main__':unittest.main()
