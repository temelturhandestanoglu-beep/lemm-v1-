import unittest,json
from pathlib import Path
if __package__:
    from . import measure as m
else:
    import measure as m

class LightPairs(unittest.TestCase):
    def setUp(self):
        self.base=Path(__file__).parent
        self.data=json.loads((self.base/'lightgame.json').read_text())
        self.rows=self.data['rows']
    def test_pins(self):
        self.assertEqual(self.data['pins']['models'],m.PINS)
        self.assertEqual({k:m.sha(v) for k,v in m.MODELS.items()},m.PINS)
        self.assertEqual(self.data['plan_sha256'],m.sha(self.base/'plan.md'))
        self.assertEqual(self.data['pins']['game/filter.h'],'fa2dd5795d9cf422fcc9c4418227bea9830da44e683653557f03da00df982f08')
        self.assertEqual(self.data['pins']['runtime/cpu.cpp'],'c8f14044e03d84db6cd9bceea24a0aaeb423886054bba72be3b30928a7db7310')
    def test_protocol(self):
        self.assertEqual(len(self.rows),9)
        for r in self.rows:
            c=r['checks']
            self.assertTrue(c['valid'])
            self.assertTrue(c['alpha_storage_ok'])
            self.assertEqual(c['alpha_bits'],{k:[0,0] for k in 'DLNTUE'})
            self.assertEqual(r['eye_target_fade'][6],0)
            for k in ['XD','XE','DE','XB','TU']:
                self.assertEqual(c[k],[0,0])
                self.assertEqual(r['sha256'][k[0]],r['sha256'][k[1]])
            self.assertEqual(c['XY'][1],0)
            self.assertEqual(c['XD'][0],0)
            self.assertEqual(c['XE'][0],0)
            self.assertLessEqual(c['r32_rgb8_max'],1)
            self.assertGreater(r['metrics']['T-L'],0)
            self.assertGreater(r['metrics']['interior_fraction'],0)
    def test_aggregate(self):
        self.assertIsNotNone(self.data['aggregate'])
        self.assertEqual(m.aggregate(self.rows),self.data['aggregate'])
    def test_missing_invalid(self):
        self.assertIsNone(m.aggregate(self.rows[:-1]))
        self.rows[4]['checks']['valid']=False
        self.assertIsNone(m.aggregate(self.rows))
    def test_wrong_storage(self):
        self.rows[0]['checks']['alpha_bits']['U']=[0,8]
        self.assertIsNone(m.aggregate(self.rows))
    def test_alpha_mismatch(self):
        self.rows[7]['checks']['XD'][1]=128
        self.assertIsNone(m.aggregate(self.rows))
    def test_bad_repeat(self):
        self.rows[5]['sha256']['U']='0'*64
        self.assertIsNone(m.aggregate(self.rows))
    def test_cpu_mismatch(self):
        self.rows[2]['checks']['r32_rgb8_max']=2
        self.assertIsNone(m.aggregate(self.rows))
    def test_repeated_tick(self):
        self.rows[2]['tick']=self.rows[1]['tick']
        self.assertIsNone(m.aggregate(self.rows))
    def test_post(self):
        p=json.loads((self.base/'post.json').read_text())
        self.assertFalse(p['post_hoc'])
        self.assertEqual(p['source'],m.sha(self.base/'lightgame.json'))
        self.assertEqual([(r['level'],r['play']) for r in p['rows']],[(r['level'],r['play']) for r in self.rows])
        for k,v in p['mean'].items():self.assertAlmostEqual(v,sum(r['metrics'][k] for r in p['rows'])/9)
if __name__=='__main__':unittest.main()
