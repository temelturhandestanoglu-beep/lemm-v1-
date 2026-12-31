"""Validate the 12 same-X P06 checks against the recorded P07m game session."""
from pathlib import Path
import gzip,json,unittest
from screen import analyse,checkpoint

HERE=Path(__file__).resolve().parent


def data(name):
    return json.loads(gzip.decompress((HERE/(name+'.json.gz')).read_bytes()))


class TrackChecks(unittest.TestCase):
    def test_observer(self):
        report=data('p07m')
        self.assertEqual(analyse.validate(report)['valid'],30)
        for level in ('atrium','climb'):
            z=data(level+'06')
            self.assertEqual(z['model'],data('p06')['meta']['models']['Y'])
            self.assertTrue(checkpoint.check(z,report))
            self.assertEqual([r['play'] for r in z['rows']],list(range(26,32)))
            z['rows'][0]['hashes']['X']='tamper'
            self.assertRaises(ValueError,checkpoint.check,z,report)

    def test_unobserved(self):
        d=data('p07m')
        self.assertTrue(all('skin' in r['unavailable'] for r in d['rows']))
        self.assertEqual(analyse.validate(d)['categories']['stone']['count'],0)
        d['rows'][0]['regions']['stone']['enough']=True
        self.assertRaises(ValueError,analyse.validate,d)


if __name__=='__main__':unittest.main()
