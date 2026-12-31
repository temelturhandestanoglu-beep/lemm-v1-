"""Check the intervention, unchanged normal program and paired evidence read-only."""
import json,struct,types,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
if __package__:
    from . import force52 as c
else:
    import force52 as c


class ForcedCPU(unittest.TestCase):
    def setUp(self):
        self.d=json.loads((c.HERE/'forced.json').read_bytes())
        self.rows=self.d['rows']

    def test_isolated_intervention(self):
        prev=json.loads((c.ROOT/'s32/next/light52game/lightgame.json').read_bytes())
        self.assertEqual(self.d['adapter'],c.PIN)
        self.assertEqual(self.d['live'],'r52')
        self.assertEqual(self.d['force_source'],c.base.digest((c.HERE/'force52.py').read_bytes()))
        self.assertEqual(self.d['plan_sha256'],c.base.digest((c.HERE/'plan.md').read_bytes()))
        self.assertEqual(self.d['components'],prev['components'])
        self.assertTrue(self.d['control_only'])
        self.assertFalse(self.d['acceptance'])
        for name in ('game/bridge.cpp','game/pin.h','game/filter.h','runtime/cpu.cpp',
                     'runtime/model.h','models','stage/ball/game_draw.c','stage/ball/game_client.c'):
            self.assertEqual(self.d['pins'][name],prev['pins'][name])
        self.assertNotEqual(self.d['pins']['runtime51/cpu.cpp'],prev['pins']['runtime51/cpu.cpp'])

    def test_gate_readouts(self):
        for row in self.rows:
            a=row['checks']
            self.assertTrue(a['observer_equal'])
            self.assertEqual(a['meters']['r49'],a['meters']['r52'])
            for name in c.FORCE:
                k=name+'_one'
                v=a['forced_cpu_only'][k]
                self.assertEqual(v['gate'],1.)
                self.assertEqual(v['raw'],a['meters'][name][0])
                self.assertNotEqual(v['fp32'],a['fp32'][name])
                self.assertTrue(v['effect']>0)
                for t in ('T','N','L','delta_mae'):
                    self.assertTrue(0<=row['metrics'][k+'_'+t]<=2)
            self.assertNotEqual(a['forced_cpu_only']['r49_one']['rgb8'],
                                a['forced_cpu_only']['r52_one']['rgb8'])

    def test_pairs(self):
        b=types.ModuleType('force52_read_only')
        exec(compile(c.base.source(),'<replay>','exec'),vars(b))
        self.assertIsNotNone(self.d['aggregate'])
        self.assertEqual(b.aggregate(self.rows),self.d['aggregate'])
        self.assertIsNone(b.aggregate(self.rows[:-1]))
        self.rows[0]['sha256']['U']='0'*64
        self.assertIsNone(b.aggregate(self.rows))

    def test_refuse_missing_meter(self):
        with self.assertRaises(ValueError):c.observer('missing')

    def test_reject_misrouted(self):
        ctx={'meters':{'r49':[.1,.6]}}
        with patch.object(c.base,'readings',return_value=ctx):
            for values in ((0.,0.),(.5,1.)):
                with patch.object(c.subprocess,'check_output',return_value=struct.pack('<ff',*values)):
                    with self.assertRaisesRegex(ValueError,'forced gate'):
                        c.readings(Path('.'),c.base.PINS,np.zeros(1),{},{})


if __name__=='__main__':unittest.main()
