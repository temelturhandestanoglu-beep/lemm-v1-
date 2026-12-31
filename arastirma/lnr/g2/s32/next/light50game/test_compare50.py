from pathlib import Path
from unittest.mock import patch
import json,tempfile,unittest
import numpy as np
if __package__:
    from . import compare50 as c
else:
    import compare50 as c


class R50Pairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c.WORK.mkdir(exist_ok=True,parents=True)
        t=tempfile.TemporaryDirectory(dir=c.WORK)
        cls.addClassCleanup(t.cleanup)
        cls.b=c.bind(Path(t.name))

    def setUp(self):
        self.data=json.loads((c.HERE/'lightgame.json').read_bytes())
        self.rows=self.data['rows']

    def test_pins(self):
        for k,v in self.b.identity.items():
            self.assertEqual(self.data[k],v)
        self.assertEqual(self.data['plan_sha256'],c.digest((c.HERE/'plan.md').read_bytes()))
        self.assertEqual(self.data['pins']['models'],self.b.PINS)
        self.assertEqual(self.data['live'],'r50')
        self.assertEqual(set(self.data['offline']),{'r42','r49','s32','g32'})

        self.assertEqual(self.data['pins']['runtime/cpu.cpp'],'6498fb7f81992827a3df6566c3caf7c8811dc6b85f37c9392be735c1b32e45ef')
        self.assertEqual(self.data['pins']['game/filter.h'],'8cf939f7dff9c7940c35d92624692782e6db5629af104f88debc7d32fa2c1a9a')
        self.assertEqual(self.data['pins']['game/pin.h'],'d21c135d72b0516ae77bb311b014da4b01f07706f47b79088de3cda5ee2b71b2')

    def test_recorded_changes(self):
        # Regression check for the saved observation only, never a selection criterion.
        active=[]
        for row in self.rows:
            h=row['checks']
            self.assertEqual(h['meters']['r42'][1],0.)
            self.assertEqual(h['meters']['r49'][1],0.)
            if h['meters']['r50'][1]:
                active.append((row['level'],row['play']))
                for key in ('fp32','rgb8'):
                    self.assertNotEqual(h[key]['r50'],h[key]['r42'])
        self.assertEqual(active,[('fence',34),('fence',52)])

    def test_experts(self):
        parts=self.data['components']
        c.checked_components(parts)
        parts['r50']['film']='0'*64
        with self.assertRaisesRegex(ValueError,'expert'):c.checked_components(parts)
        with self.assertRaisesRegex(ValueError,'layout'):c.parts(bytes(10779))

    def test_pairs(self):
        self.assertIsNotNone(self.data['aggregate'])
        self.assertEqual(self.b.aggregate(self.rows),self.data['aggregate'])
        for r in self.rows:
            h=r['checks']
            self.assertTrue(h['observer_equal'])
            self.assertEqual(set(h['meters']),set(c.PINS))
            self.assertEqual(h['alpha_bits'],{k:[0,0] for k in 'DLNTUE'})
            for raw,gate in h['meters'].values():self.assertEqual(gate,min(1.,max(0.,raw)))
            for k in ('fp32','rgb8'):self.assertEqual(set(h[k]),set(self.b.PINS))
            for k in c.PINS:
                for j in c.PINS:
                    if h['meters'][k][1]==h['meters'][j][1]:
                        for t in ('fp32','rgb8'):self.assertEqual(h[t][k],h[t][j])

    def test_unpaired(self):
        self.rows[0]['sha256']['U']='0'*64
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_missing(self):
        self.assertIsNone(self.b.aggregate(self.rows[:-1]))

    def test_cpu_mismatch(self):
        self.rows[0]['checks']['r50_rgb8_max']=2
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_observer_mismatch(self):
        with patch.object(c.subprocess,'check_output',return_value=bytes(9)):
            with self.assertRaisesRegex(ValueError,'observer'):
                c.readings(Path('.'),self.b.MODELS,np.zeros(1),{'r42':np.zeros(1)}, {})

    def test_observer_source(self):
        with self.assertRaises(ValueError):c.observer('bad')
        with self.assertRaisesRegex(ValueError,'source mismatch'):
            c.verify(lambda p,k:{'runtime/model.h':k},self.b.MODELS)


if __name__=='__main__':unittest.main()
