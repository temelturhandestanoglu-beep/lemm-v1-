from pathlib import Path
import json,tempfile,unittest
if __package__:
    from . import compare48 as c
else:
    import compare48 as c

class FilmPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c.WORK.mkdir(exist_ok=True,parents=True)
        t=tempfile.TemporaryDirectory(dir=c.WORK)
        cls.addClassCleanup(t.cleanup)
        cls.b=c.adapter(Path(t.name))

    def setUp(self):
        self.data=json.loads((c.HERE/'lightgame.json').read_text())
        self.rows=self.data['rows']

    def test_identity(self):
        for k,v in self.b.identity.items():self.assertEqual(self.data[k],v)
        self.assertEqual(self.data['pins']['models'],c.PINS)
        self.assertEqual(self.data['pins']['game/filter.h'],'fb6a863831366b53690629f6a86063a47215d06b51b202720bb92913f944abaa')
        self.assertEqual(self.data['plan_sha256'],self.b.sha(c.HERE/'plan.md'))

    def test_matched(self):
        self.assertIsNotNone(self.data['aggregate'])
        self.assertEqual(self.b.aggregate(self.rows),self.data['aggregate'])
        for r in self.rows:
            h=r['checks']
            self.assertTrue(h['observer_equal'])
            self.assertEqual(set(h['meters']),set(c.PINS))
            self.assertEqual(len({tuple(x) for x in h['meters'].values()}),1)
            for key in ('fp32','rgb8'):self.assertEqual(set(h[key]),set(c.PINS))
            self.assertEqual(h['alpha_bits'],{k:[0,0] for k in 'DLNTUE'})

    def test_recorded_outputs(self):
        # Evidence from this capture only, no gate on future results.
        for r in self.rows:
            h=r['checks']
            for raw,gate in h['meters'].values():
                self.assertLess(raw,0)
                self.assertEqual(gate,0)
            for key in ('fp32','rgb8'):
                self.assertEqual(len(set(h[key].values())),3)

    def test_cpu_mismatch(self):
        self.rows[0]['checks']['r48_rgb8_max']=2
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_missing(self):
        self.assertIsNone(self.b.aggregate(self.rows[:-1]))

    def test_bad_repeat(self):
        self.rows[2]['sha256']['U']='0'*64
        self.assertIsNone(self.b.aggregate(self.rows))

if __name__=='__main__':unittest.main()
