import unittest
from summary import D,read,sha


class FixCheck(unittest.TestCase):
    def test_regenerated(self):
        new=read('fix26stats')['capture']
        old=read('local26stats')['capture']
        self.assertEqual({k:v for k,v in new['generated'].items()if k.startswith('echo/')},
                         {k:v for k,v in old['generated'].items()if k.startswith('echo/')})
        for k in ('local26.py','test_local26.py'):
            self.assertNotEqual(new['sources'][k],old['sources'][k])
            self.assertEqual(sha(D/k),new['sources'][k])
        self.assertEqual(read('fix26_camera')['record_sha256'],sha(D/'evidence/fix26_record.json'))

    def test_complete_echo(self):
        for suffix,n in (('old',8),('camera',12)):
            a,b=[read(m+'_'+suffix)['records']for m in ('local26','fix26')]
            self.assertEqual(len(a),n)
            self.assertEqual(a.keys(),b.keys())
            for k,r in a.items():
                self.assertFalse({'domain','accord'}&b[k]['sha'].keys())
                self.assertTrue({'domainfix','accordfix'}<=b[k]['sha'].keys())
                for m in ('V3','echo','variance','witness','cadence','bridge'):
                    for q in ('sha','means','scores'):
                        self.assertEqual(r[q][m],b[k][q][m],(k,m,q))

    def test_held_out(self):
        d=read('scoreblind26')
        self.assertEqual(d['record_sha256'],sha(D/'evidence/blind26_capture.json'))
        self.assertEqual(len(d['records']),16)
        self.assertEqual(d['frames'],2688)
        self.assertEqual(d['names'],['V3','aspen','plum','variance','bridge','witness','echo'])
        for field,n in [('mae',16),('temporal',4),('chroma',9)]:
            self.assertEqual(sum(r['means']['echo'][field]<r['means']['V3'][field]for r in d['records'].values()),n)
        for field,n in [('scene_colour',2315),('halo',1373)]:
            self.assertEqual(sum(r['regressions']['echo']['new'][field]for r in d['records'].values()),n)

if __name__=='__main__':unittest.main()
