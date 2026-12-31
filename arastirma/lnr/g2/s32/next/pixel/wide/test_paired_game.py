"""Read-only validation of the 18 P17 frames, references and P20 intervention."""
from pathlib import Path
import gzip,json,unittest
import numpy as np
import torch
if __package__:
    from . import paired_game as g
else:
    import paired_game as g


class ReplayTests(unittest.TestCase):
    def test_controls(self):
        folder=Path(__file__).resolve().parent
        d=json.loads(gzip.decompress((folder/'paired_game.json.gz').read_bytes()))
        self.assertEqual(d['gate'],g.GATE)
        self.assertEqual(d['source'],g.sha(g.__file__))
        self.assertEqual(d['meta']['models'],dict(g.a.PINS,Y=g.BODY))
        self.assertFalse(d['p20_live'] or d['acceptance'])
        self.assertEqual(d['live'],'p17')
        self.assertEqual(g.aggregate(d['rows']),(d['summary'],d['limits']))
        for r in d['rows']:
            self.assertEqual(sum(r['gate']['histogram']),180*320)
            self.assertLessEqual(r['cpu_diff']['max'],5.e-5)
            self.assertLessEqual(r['cpu_diff']['p99'],1.e-5)
            self.assertEqual(r['outputs']['mean']==r['outputs']['p20'],r['changed']['mean']==0)
        self.assertRaises(ValueError,g.aggregate,d['rows'][1:])
        d['rows'][0]['hashes']['X']='changed'
        self.assertRaises(ValueError,g.aggregate,d['rows'])

    def test_zero_weight(self):
        torch.set_num_threads(1)
        x=np.random.default_rng(2027).uniform(0,1,(33,49,3)).astype('f')
        z,w=g.predictions(g.learn.load(g.learn.P17),x,[0.]*5)
        self.assertTrue(np.array_equal(z['mean'],z['p20']))
        self.assertTrue(np.array_equal(z['p17_py'],z['p20']))
        self.assertFalse(w.any())


if __name__=='__main__':unittest.main()
