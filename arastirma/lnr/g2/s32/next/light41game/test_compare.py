import json,tempfile,unittest,math
from pathlib import Path
import numpy as np
if __package__:
    from . import compare as c
else:
    import compare as c

class MatchedLight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent=c.ROOT/'.work/lumen/light41game'
        parent.mkdir(parents=True,exist_ok=True)
        t=tempfile.TemporaryDirectory(dir=parent)
        cls.addClassCleanup(t.cleanup)
        cls.b=c.bind(Path(t.name))

    def setUp(self):
        self.data=json.loads((c.HERE/'lightgame.json').read_text())
        self.rows=self.data['rows']

    def test_identity(self):
        q=self.data
        self.assertEqual(q['protocol'],c.BASE_SHA)
        self.assertEqual(q['adapter'],c.sha(c.HERE/'compare.py'))
        self.assertEqual(q['plan_sha256'],c.sha(c.HERE/'plan.md'))
        self.assertEqual(q['live'],'r41')
        self.assertEqual(q['offline'],['s32','g32','r32','r39'])
        self.assertEqual(q['pins']['models'],self.b.PINS)
        self.assertEqual(q['pins']['game/filter.h'],'f3bde6b1da7c42afbcbfc11469e8bd6110fdc17033242b2a6906a9e0f8eb9424')
        self.assertEqual(q['pins']['game/pin.h'],'a103f84b356e8b2736ae8fe08e3c7cd3a396f6d2620901b5ee3ad87df1111cfa')

    def test_aggregate(self):
        self.assertIsNotNone(self.data['aggregate'])
        self.assertEqual(self.b.aggregate(self.rows),self.data['aggregate'])
        for r in self.rows:
            self.assertEqual(r['checks']['alpha_bits'],{k:[0,0] for k in 'DLNTUE'})
            for name in ('x',*self.b.PINS):
                for target in ('T','L','N','delta_mae'):
                    for suffix in ('','_inside','_neutral'):
                        self.assertTrue(math.isfinite(r['metrics'][name+'_'+target+suffix]))
            self.assertEqual(r['metrics']['x_N_neutral'],0)
            self.assertEqual(r['metrics']['x_T_neutral'],r['metrics']['x_L_neutral'])
            self.assertAlmostEqual(r['metrics']['x_delta_mae'],r['metrics']['T-L'])

    def test_alpha_failure(self):
        self.rows[4]['checks']['XD'][1]=1
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_repeated_target_changes(self):
        self.rows[1]['sha256']['U']='0'*64
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_missing(self):
        self.assertIsNone(self.b.aggregate(self.rows[:-1]))

    def test_cpu_mismatch(self):
        self.rows[2]['checks']['r41_rgb8_max']=2
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_regions(self):
        x=np.zeros((1,2,3),'f')
        n=x.copy()
        n[0,0]=.5
        mask=np.array([[True,False]])
        stats=c.extra({'x':x,'perfect':n},x,x,n,n,mask)
        self.assertEqual(stats['neutral_fraction'],.5)
        self.assertEqual(stats['x_delta_mae_inside'],.5)
        self.assertEqual(stats['perfect_delta_mae_inside'],0)
        self.assertEqual(stats['perfect_share_inside'],1)
        self.assertEqual(stats['perfect_share_neutral'],0)
        with self.assertRaises(ValueError):c.extra({'x':x},x,x,n,n,~mask)

if __name__=='__main__':unittest.main()
