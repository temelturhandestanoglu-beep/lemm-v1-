from unittest import TestCase
from unittest.mock import patch
import tempfile
from pathlib import Path
import numpy as np
import pilot as p
import compare as c


class TestPilot(TestCase):
    def test_only_v4(self):
        self.assertEqual([x[0] for x in p.jobs()],["spar"]*2+["aralik"]*2+["chime"]*2)
        for method,power in (("v3","3"),("spar","2"),("aralik","1"),("chime","3")):
            with patch.object(p,"METHODS",[(method,power)]),self.assertRaises(ValueError):
                p.jobs()

    def test_separate_regions(self):
        masks=c.areas()
        self.assertTrue((sum(v.astype(int) for v in masks.values())==1).all())
        self.assertEqual(masks["opened"].sum(),7*8*279)
        self.assertEqual(masks["object"].sum(),8*24*279)
        self.assertFalse(masks["previous"][1].any())

    def test_colour_change(self):
        a=np.zeros((8,320,320,3),np.int32)
        b=a.copy()
        b[3,270,52,1]=7
        m=c.areas()
        d=c.side_effects(a,b,m['opened'])
        self.assertEqual((d['changed'],d['worst_t_y_x_c']),(1,[3,270,52,1]))
        self.assertEqual(c.side_effects(a,b,m['object'])['changed'],0)

    def test_repeat_protection(self):
        with tempfile.TemporaryDirectory() as d:
            paths=[Path(d)/x for x in 'ab']
            for f in paths:
                f.mkdir()
                (f/'job.rgba').write_bytes(b'pixels')
            rec=dict(model='small',blocks={'job':{}},selection={},launch={k:1 for k in
                     'binary model pairs weight driver env jobs overlay'.split()})
            a,b=[(q,dict(rec,trial=q.name)) for q in paths]
            p.check_pair(a,b)
            with self.assertRaises(ValueError):p.check_pair(a,a)
            (paths[1]/'job.rgba').write_bytes(b'Pixels')
            with self.assertRaises(ValueError):p.check_pair(a,b)
