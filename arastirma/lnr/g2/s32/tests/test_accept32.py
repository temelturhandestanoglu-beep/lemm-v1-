import copy,unittest
from identity import EV,read,candidate
import accept32 as a
class Evidence(unittest.TestCase):
    def test_play(self):
        r=read(EV/'play-g32-easy.json')
        model=candidate('g32')[0]['sha256']
        pkg=r['identity']['package']
        a.play(r,model,pkg,'easy')
        for k in ('loaded','selected','installed','evaluated','package'):
            with self.assertRaises(ValueError):a.play(dict(r,identity=dict(r['identity'],**{k:'a'*64})),model,pkg,'easy')
        for v in (dict(samples=r['samples'][:-1]),dict(captures=62),dict(all_play=dict(seconds=7.99)),dict(errors=1)):
            with self.assertRaises(ValueError):a.play(dict(r,**v),model,pkg,'easy')
    def test_appearance_missing_reference(self):
        m=candidate('g32')[0]['sha256']
        self.assertEqual(a.appearance(read(EV/'silver-g32.json'),m),a.NA)
        with self.assertRaises(ValueError):a.appearance(dict(model='other',accepted=[]),m)
    def test_negative_cases(self):
        v=read(EV/'controls-s32.json')
        a.controls(v,v['model'],v['package'])
        v['cases'].pop('zero')
        with self.assertRaises(ValueError):a.controls(v,v['model'],v['package'])
    def test_unsupported_results(self):
        self.assertEqual(a.hardware_status([],None),a.NA)
        self.assertEqual(a.hardware_status([None]*11,None),a.UNKNOWN)
        with self.assertRaises((ValueError,KeyError)):a.learning('g32',{'split':'exam'},{'split':'dev'})
        self.assertEqual(a.image('g32',{}),a.FAIL)
    def test_unowned_file(self):
        v=read(EV/'install-g32.json')
        a.install(v,v['spec'])
        v['files']['weights.g2']='b'*64
        with self.assertRaises(ValueError):a.install(v,v['spec'])
