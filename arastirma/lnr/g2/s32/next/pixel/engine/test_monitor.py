"""Artificial records only. Never produce hardware evidence."""
import tempfile,unittest
from pathlib import Path
from audit import test_audit as t
from . import pixel_audit as a

SPEC=dict(t.SPEC,version=20,format='LNG3',fg=False,history=False,precision='FP32',toggle='F3',default_on=False)
def new(kind='speed'):
    return a.make_plan(SPEC,'7'*64,t.SETUP,'test-pixel',kind)

class Meter(unittest.TestCase):
    def test_wrong_model_or_plan(self):
        bad=t.a.make_plan(SPEC,'7'*64,t.SETUP,'test-pixel')
        with self.assertRaises(ValueError):a.validate(bad)
        with self.assertRaises(ValueError):a.make_plan(dict(SPEC,version=14),'7'*64,t.SETUP,'test-pixel')
        speed=new()
        self.assertEqual(''.join(v['role'] for v in speed['sessions']),'ABBAABABBAAB')
        self.assertEqual([v['role'] for v in new('long')['sessions']],['continuous','cycle','restart'])
        speed['settings']['pixel']['allowed_regression']=.01
        with self.assertRaises(ValueError):a.validate(speed)

    def test_strict_pair(self):
        v=dict(fps=60,low1=58,p99_ms=15.9,worst_ms=18,over=1,clusters=1,input_to_display_ms=3)
        self.assertTrue(a.comparison(v,v)['zero_loss'])
        for name in v:
            bad=dict(v,**{name:v[name]+(-1e-6 if name in ('fps','low1') else 1e-6)})
            self.assertFalse(a.comparison(v,bad)['zero_loss'])
        self.assertIsNone(a.comparison(v,dict(v,input_to_display_ms=None))['zero_loss'])

    def test_missing_and_synthetic(self):
        with tempfile.TemporaryDirectory(prefix='Yapay Ölçüm ') as temp:
            root=Path(temp)
            plan=new()
            self.assertFalse(a.audit_suite(root,plan)['targets'])
            for n in range(12):t.mock_session(root,plan,n)
            report=a.audit_suite(root,plan)
            self.assertTrue(report['targets'])
            self.assertFalse(report['native'])
            self.assertIsNone(report['runs'][0]['observed']['queue_ms'])
            self.assertFalse(a.audit_suite(root,plan,report['ledger'])['native'])
            f=root/plan['sessions'][0]['session']/'frames.csv'
            f.write_bytes(f.read_bytes().rstrip().rsplit(b'\n',1)[0])
            self.assertFalse(a.audit_suite(root,plan)['valid'])

    def test_negative(self):
        for kind in ('first_only','wrong_size','slow45','stall'):
            r=t.a.decide(t.a.summarize(t.legacy(kind),'B',2560,1440,legacy=True))
            self.assertFalse(r['targets'])
        self.assertFalse(a.adapter(dict(physical=True,adapter='Radeon RX 7800 XT',vendor_id=0x1002)))
        self.assertTrue(a.adapter(dict(physical=True,adapter='AMD Radeon RX 9070 XT',vendor_id=0x1002)))
        self.assertFalse(a.adapter(dict(physical=True,adapter='AMD Radeon RX 9070 XT',vendor_id=0x10de)))
