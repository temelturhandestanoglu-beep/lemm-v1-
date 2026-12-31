"""No game launch or network. Recheck the numeric archives and local viewer."""
from pathlib import Path
import base64,gzip,json,unittest,zlib
import numpy as np
from screen import analyse,extended,review

HERE=Path(__file__).resolve().parent


class Replay(unittest.TestCase):
    def test_baselines(self):
        for name,n in [('p00.json',9),('p01.json.gz',18),('p06.json.gz',18)]:
            with self.subTest(name=name):
                self.assertEqual(analyse.read_report(HERE/name)['frames'],n)

    def test_mutations(self):
        data=gzip.decompress((HERE/'p06.json.gz').read_bytes())
        for mutate in (lambda r:r.update(tick=-5),lambda r:r.update(cpu_code_max=2),
                       lambda r:r['hashes'].update(X='changed'),
                       lambda r:r['metrics'].update(X_T=33.),lambda r:r.update(presented=False)):
            d=json.loads(data)
            mutate(d['rows'][1])
            with self.assertRaises(ValueError):analyse.validate(d)
        d=json.loads(data)
        d['rows'].pop()
        self.assertRaises(ValueError,analyse.validate,d)

    def test_packing(self):
        im=np.arange(90,dtype='<f4').reshape(3,10,3)[::-1]
        raw=zlib.decompress(base64.b64decode(review.pack(im)))
        self.assertEqual(raw,im.tobytes())
        self.assertRaises(ValueError,review.Movie,Path('public.html'),__file__,'p')
        html=(HERE/'review.html').read_text()
        self.assertEqual(html.count('__BUNDLE__'),1)
        self.assertNotIn('fetch(',html)
        self.assertNotIn('localStorage',html)

    def test_choices(self):
        records=[dict(level='test',lighting='single',play=i,time=i,
                 camera=[0,0,0,i,0,1,0],
                 metrics=dict(X_T=.2,Y_T=y,X_L=.2,Y_L=l))
                 for i,(y,l) in enumerate([(.2,.1),(.3,.35),(.1,.4)])]
        self.assertEqual(review.keyframes(records),dict(best=2,middle=0,worst=1,turn=1,disputed=2))

    def test_tone(self):
        x=np.arange(60,dtype='f').reshape(4,5,3)/100
        row=extended.lumfit(x,.7*x+.15)
        self.assertGreater(row['before'],.01)
        self.assertLess(row['after'],1e-6)


if __name__=='__main__':unittest.main()
