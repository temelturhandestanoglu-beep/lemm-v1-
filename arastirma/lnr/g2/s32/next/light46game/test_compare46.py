from pathlib import Path
import json,tempfile,unittest
from unittest.mock import patch
import numpy as np
if __package__:
    from . import compare46 as c
else:
    import compare46 as c

class MeterPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c.WORK.mkdir(exist_ok=True,parents=True)
        t=tempfile.TemporaryDirectory(dir=c.WORK)
        cls.addClassCleanup(t.cleanup)
        cls.b=c.bind(Path(t.name))

    def setUp(self):
        self.data=json.loads((c.HERE/'lightgame.json').read_text())
        self.rows=self.data['rows']

    def test_pins(self):
        for k,v in self.b.identity.items():
            self.assertEqual(self.data[k],v)
        self.assertEqual(self.data['plan_sha256'],c.digest((c.HERE/'plan.md').read_bytes()))
        h=self.data['pins']
        self.assertEqual(h['models'],self.b.PINS)
        self.assertEqual(h['game/filter.h'],'47184125b5d7215e152517da890e1022947f199a693f0545beba3423ac69803f')
        self.assertEqual(h['game/pin.h'],'8912e8acb5b451ebd47d21cb4ff93e01f2cd93344f5b43bd6a3dd15cbaa05cbc')
        self.assertEqual(h['runtime/cpu.cpp'],'6498fb7f81992827a3df6566c3caf7c8811dc6b85f37c9392be735c1b32e45ef')

    def test_experts(self):
        parts=self.data['components']
        self.assertEqual(len({p['film'] for p in parts.values()}),1)
        for k in ('r43','r44'):
            self.assertEqual(parts[k]['meter'],parts['r42']['meter'])
            self.assertNotEqual(parts[k]['direct'],parts['r42']['direct'])
        for k in ('r45','r46'):
            self.assertEqual(parts[k]['direct'],parts['r42']['direct'])
            self.assertNotEqual(parts[k]['meter'],parts['r42']['meter'])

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
            for k in ('r43','r44'):
                self.assertEqual(h['meters'][k],h['meters']['r42'])
                if h['meters'][k][1]==0:
                    for t in ('fp32','rgb8'):self.assertEqual(h[t][k],h[t]['r42'])

    def test_recorded_meter_and_cpu_equivalence(self):
        # Regression of this specific evidence, not a gate on future captures.
        for r in self.rows:
            checks=r['checks']
            self.assertTrue(all(raw<0 and gate==0 for raw,gate in checks['meters'].values()))
            for t in ('fp32','rgb8'):
                self.assertEqual(len({checks[t][k] for k in c.PINS}),1)

    def test_unpaired(self):
        self.rows[0]['sha256']['U']='0'*64
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_missing(self):
        self.assertIsNone(self.b.aggregate(self.rows[:-1]))

    def test_cpu_mismatch(self):
        self.rows[0]['checks']['r46_rgb8_max']=2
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
