"""Read the recorded paired result and locked code. No builds, files or displays."""
from unittest.mock import patch
import json,types,unittest
import numpy as np
if __package__:
    from . import compare52 as c
else:
    import compare52 as c


class R52Pairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=c.source()
        cls.b=types.ModuleType("readonly52")
        exec(compile(cls.source,"<protocol>",'exec'),vars(cls.b))

    def setUp(self):
        self.data=json.loads((c.HERE/'lightgame.json').read_bytes())
        self.rows=self.data['rows']

    def test_identity(self):
        data=self.data
        self.assertEqual(data['protocol'],c.PREV)
        self.assertEqual(data['adapter'],c.digest((c.HERE/'compare52.py').read_bytes()))
        self.assertEqual(data['bound_sha'],c.digest(self.source.encode()))
        self.assertEqual(data['plan_sha256'],c.digest((c.HERE/'plan.md').read_bytes()))
        self.assertEqual(data['pins']['models'],{**self.b.PINS,**c.PINS})
        self.assertEqual(data['live'],'r52')
        self.assertEqual(set(data['offline']),{'r42','r49','r51','s32','g32'})
        self.assertEqual(data['pins']['runtime/cpu.cpp'],'6498fb7f81992827a3df6566c3caf7c8811dc6b85f37c9392be735c1b32e45ef')

    def test_experts(self):
        parts=self.data['components']
        for k,v in c.PINS.items():
            data=(c.ROOT/f's32/next/models/{k}.lnr').read_bytes()
            self.assertEqual(c.digest(data),v)
            self.assertEqual(c.parts(data),parts[k])
        c.checked_components(parts)
        for key in ['film','meter']:
            changed={**parts,'r52':{**parts['r52'],key:'0'*64}}
            with self.assertRaisesRegex(ValueError,key):c.checked_components(changed)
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
            for k in ('fp32','rgb8'):self.assertEqual(set(h[k]),set(self.data['pins']['models']))

    def test_matched_gate(self):
        for row in self.rows:
            h=row['checks']
            for k in ('r51','r52'):
                self.assertEqual(h['meters'][k],h['meters']['r49'])
                if h['meters'][k][1]==0:
                    for t in ('fp32','rgb8'):self.assertEqual(h[t][k],h[t]['r49'])
            if h['meters']['r42'][1]==h['meters']['r49'][1]:
                for t in ('fp32','rgb8'):self.assertEqual(h[t]['r42'],h[t]['r49'])

    def test_unpaired(self):
        self.rows[0]['sha256']['U']='0'*64
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_missing(self):
        self.assertIsNone(self.b.aggregate(self.rows[:-1]))

    def test_cpu_mismatch(self):
        self.rows[0]['checks']['r52_rgb8_max']=2
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_observer_mismatch(self):
        with patch.object(c.subprocess,'check_output',return_value=bytes(9)):
            with self.assertRaisesRegex(ValueError,'observer'):
                c.readings(c.HERE,c.PINS,np.zeros(1),{'r42':np.zeros(1)}, {})

    def test_observer_source(self):
        with self.assertRaises(ValueError):c.observer('bad')
        with self.assertRaisesRegex(ValueError,'source mismatch'):
            c.verify(lambda p,k:{'runtime/model.h':k},c.PINS)


if __name__=='__main__':unittest.main()
