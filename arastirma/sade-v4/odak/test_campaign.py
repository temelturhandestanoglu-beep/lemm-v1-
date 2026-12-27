"""All data are invented. Exercise the existing crossover validator end to end."""
import unittest,hashlib,json,tempfile
from pathlib import Path
from copy import deepcopy
import campaign as c

def fixture():
    return c.load('test_crosscheck.py')['fixture']()

def sample():
    p,a=fixture()
    v=deepcopy(p)
    v['settings']['scene']='halt'
    b=a.replace(b',curve,',b',halt,')
    for n in range(1,4):
        for leg in c.cross['FORWARD']+c.cross['REVERSE']:
            before=hashlib.sha256(f'synthetic {n}-{leg}'.encode()).hexdigest().encode()
            b=b.replace(before,hashlib.sha256(before).hexdigest().encode())
    v['trace_sha256']=hashlib.sha256(b).hexdigest()
    data=[(p,a),(v,b)]
    return [c.design(k) for k,_ in data],data

class Campaign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design,cls.rows=sample()
    def setUp(self):
        self.p,self.r=deepcopy((self.design,self.rows))

    def test_rounds(self):
        out=c.check(self.p,self.r)
        self.assertEqual(out['captures'],36)
        self.assertEqual(out['contrasts'],32)
        self.assertEqual(out['signal'],'inconclusive')
        self.assertFalse(out['verified'])
        self.assertEqual(out['kind'],'synthetic_control')

    def test_loss(self):
        p,raw=self.r[1]
        data=raw.replace(b',16,8.0,32,',b',64,32.0,128,',1)
        self.assertNotEqual(data,raw)
        self.r[1]=(dict(p,trace_sha256=hashlib.sha256(data).hexdigest()),data)
        out=c.check(self.p,self.r)
        self.assertEqual(out['signal'],'adverse_sample')
        self.assertEqual(out['worst']['render_max']['experiment'],2)

    def test_variants(self):
        for key,bad in [('candidate','different'),('v4_sha256','3'*64),('v3_sha256','b'*64),
                        ('queue','extra'),('kind','physical_game'),('vsync','on')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                c.check([self.p[0],dict(self.p[1],**{key:bad})],self.r)

    def test_missing_and_extra(self):
        for invalid in (self.r[1:],self.r[::-1],self.r+self.r[1:]):
            with self.assertRaises(ValueError):c.check(self.p,invalid)
        with self.assertRaises(ValueError):c.check([],[])
        with self.assertRaises(ValueError):c.check([self.p[0]]*2,[self.r[0]]*2)

    def test_duplicate_capture(self):
        q,b=self.r[1]
        src=self.r[0][1].splitlines()[1].split(b',')[-3]
        dst=b.splitlines()[1].split(b',')[-3]
        b=b.replace(dst,src)
        self.r[1]=(dict(q,trace_sha256=hashlib.sha256(b).hexdigest()),b)
        with self.assertRaisesRegex(ValueError,'shared capture'):c.check(self.p,self.r)

    def test_changed_settings(self):
        self.p[1]['settings']['fg']='1x'
        with self.assertRaises(ValueError):c.check(self.p,self.r)

    def test_folder(self):
        with tempfile.TemporaryDirectory() as work:
            d=Path(work)
            (d/'plan.json').write_text(json.dumps(self.p))
            for i,(manifest,raw) in enumerate(self.r,1):
                (d/f'{i:03}.json').write_text(json.dumps(manifest))
                (d/f'{i:03}.csv').write_bytes(raw)
            self.assertEqual(c.run(d)['captures'],36)
            (d/'003.csv').write_text('unplanned')
            with self.assertRaisesRegex(ValueError,'file set'):c.run(d)
            (d/'plan.json').write_text('[{"kind":"physical_game","kind":"synthetic_control"}]')
            with self.assertRaisesRegex(ValueError,'duplicate key'):c.run(d)

    def test_batch_rank(self):
        self.assertIsNotNone(c.cross['rank'](9,16))
        self.assertIsNone(c.cross['rank'](9,32))

if __name__=='__main__':unittest.main()
