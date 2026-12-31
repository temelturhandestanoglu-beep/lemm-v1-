"""Evidence, fixed inputs, precision checks and CPU routing."""
from pathlib import Path
import json,tempfile,unittest,math
if __package__:
    from . import compare42 as c
else:
    import compare42 as c

class TestPairs42(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c.WORK.mkdir(exist_ok=True,parents=True)
        t=tempfile.TemporaryDirectory(dir=c.WORK)
        cls.addClassCleanup(t.cleanup)
        cls.b=c.bind(Path(t.name))

    def setUp(self):
        self.data=json.loads((c.HERE/'lightgame.json').read_text())
        self.rows=self.data['rows']

    def test_identity(self):
        d=self.data
        for key,value in self.b.identity.items():
            self.assertEqual(d[key],value)
        self.assertEqual(d['plan_sha256'],c.sha(c.HERE/'plan.md'))
        self.assertEqual(d['pins']['models'],self.b.PINS)
        self.assertEqual(d['pins']['game/filter.h'],'31756e09dbd309eac1948d430888fc987a4d1fce81e22d3ebef018e736116089')
        self.assertEqual(d['pins']['game/pin.h'],'f6169d3cebf0a6bb26c7eb9362402594c3e5b44877847a6a68c762c6ec136a07')

    def test_cpu_route(self):
        route=self.data['cpu_route']
        self.assertEqual(route,{'r39':'cpu39','r32':'cpu39','r42':'cpu','s32':'control','g32':'control'})
        h=self.data['pins']
        self.assertNotEqual(h['cpu'],h['cpu39'])
        self.assertNotEqual(h['runtime/cpu.cpp'],h['runtime39/cpu.cpp'])
        self.assertNotEqual(h['runtime/model.h'],h['runtime39/model.h'])

    def test_reject_incompatible_baseline(self):
        def export(path,k):
            return {'runtime/model.h':str(c.VERSIONS[k]),'runtime/cpu.cpp':k}
        with self.assertRaisesRegex(ValueError,'v13 source mismatch'):
            c.verify_cpu(export,self.b.MODELS)

    def test_reject_shared_header(self):
        with self.assertRaisesRegex(ValueError,'shared model'):
            c.verify_cpu(lambda p,k:{'runtime/model.h':'same','runtime/cpu.cpp':'same'},self.b.MODELS)

    def test_aggregate(self):
        self.assertIsNotNone(self.data['aggregate'])
        self.assertEqual(self.b.aggregate(self.rows),self.data['aggregate'])
        for r in self.rows:
            self.assertTrue(r['checks']['alpha_storage_ok'])
            self.assertEqual(r['checks']['alpha_bits'],{k:[0,0] for k in 'DLNTUE'})
            for name in ('x',*self.b.PINS):
                for target in ('T','N','L','delta_mae'):
                    for suffix in ('','_inside','_neutral'):
                        self.assertTrue(math.isfinite(r['metrics'][name+'_'+target+suffix]))
            self.assertEqual(r['metrics']['x_N_neutral'],0)
            self.assertEqual(r['metrics']['x_T_neutral'],r['metrics']['x_L_neutral'])
            self.assertAlmostEqual(r['metrics']['x_delta_mae'],r['metrics']['T-L'])

    def test_alpha_failure(self):
        self.rows[4]['checks']['XD'][1]=128
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_repeated_target_changes(self):
        self.rows[1]['sha256']['U']='0'*64
        self.assertIsNone(self.b.aggregate(self.rows))

    def test_missing(self):
        self.assertIsNone(self.b.aggregate(self.rows[:-1]))

    def test_cpu_mismatch(self):
        self.rows[2]['checks']['r42_rgb8_max']=2
        self.assertIsNone(self.b.aggregate(self.rows))

if __name__=='__main__':unittest.main()
