"""Fail closed on swapped identities and measurements. No implicit display access."""
from pathlib import Path
import copy,unittest,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import check_game as c

class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames=c.read(HERE/'D05.json.gz')
        cls.weight=(HERE.parent/'models/D05.lnr').read_bytes()

    def test_activation(self):
        r=self.frames
        self.assertEqual(r['counts']['toggles'],3)
        self.assertEqual(r['counts']['missed'],0)
        self.assertGreaterEqual(r['counts']['on'],150)
        for row in r['rows']:
            self.assertTrue(row['presented'] and row['alpha'])
            if row['active']:
                self.assertTrue(c.visible(row) and c.geometry(row))
                self.assertEqual(row['geo']['no_history'],row['play'] in (7,53))
            else:self.assertEqual(row['hashes']['X'],row['hashes']['Y'])

    def test_model_and_binary(self):
        r=self.frames
        c.bind(r,self.weight)
        with self.assertRaises(ValueError):c.bind(r,self.weight[:-1])
        for key in ['neverball','cpu','weights.lnr']:
            d=copy.deepcopy(r)
            d['files'][key]='0'*64
            with self.assertRaises(ValueError):c.bind(d,self.weight)
        d=copy.deepcopy(r)
        d['meta']['source']['game/filter.h']='0'*64
        with self.assertRaises(ValueError):c.bind(d,self.weight)

    def test_motion_and_visibility(self):
        ref=next(r for r in self.frames['rows'] if r['play']==24)
        self.assertGreater(ref['interventions']['sign']['changes'],64)
        for k in ('zero','sign','swap','constant','uv','lag'):
            self.assertGreater(ref['geo']['negative'][k]['p95'],.05)
        r=copy.deepcopy(ref)
        r['geo']['endpoint_px']['p95']=1
        self.assertFalse(c.geometry(r))
        self.assertFalse(c.visible(dict(ref,visible_center=63)))
        self.assertFalse(c.visible(dict(ref,cpu_code_max=2)))
        self.assertFalse(c.visible(dict(ref,presented=False)))

    def test_paired(self):
        d=c.read(HERE/'D05paired.json.gz')
        self.assertEqual(len(d['rows']),30)
        self.assertEqual(d['limits']['status'],'KALDI')
        self.assertEqual(len(d['failed']),3)
        self.assertEqual(d['live'],c.digest(self.weight))
        for r in d['rows']:
            for key in ('D','B','E'):self.assertEqual(r['hashes']['X'],r['hashes'][key])
            self.assertEqual(r['hashes']['T'],r['hashes']['U'])

    def test_parity(self):
        r=c.read(HERE/'D05parity.json.gz')
        self.assertEqual(r['model'],c.digest(self.weight))
        self.assertEqual(r['shader'],self.frames['meta']['source']['game/filter.h'])
        self.assertTrue(r['alpha'])
        self.assertLessEqual(r['fp32']['p99'],1.e-5)
        self.assertLessEqual(r['fp32']['peak'],5.e-5)
        self.assertLessEqual(r['rgb8']['peak'],1)

if __name__=='__main__':unittest.main()
