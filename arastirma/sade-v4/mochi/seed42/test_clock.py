from unittest import TestCase
import clock_trial as c

def lines():
    for k in range(4):
        seeds=[0,0,1,1,2,2,3,3,4] if k<2 else [0,0,1,2,3,4,5,6,7]
        for j,seed in enumerate(seeds):
            t=max(0,j-1)
            slot=j if j<2 else t%2
            feature=slot+1 if k<2 else 1
            yield f'CHAIN frame={t} pass={slot} feature={feature}'
            yield f'SEED pushes=77 index=0 seed={seed} noise_off={0 if seed else 138}'

class Counter(TestCase):
    def test_paired(self):
        a,b,c1,d=c.observed(list(lines()))
        self.assertEqual(a,b)
        self.assertEqual(c1,d)
        self.assertEqual([r['seed'] for r in b],[0,0,1,1,2,2,3,3,4])
        self.assertEqual([r['seed'] for r in d],[0,0,1,2,3,4,5,6,7])

    def test_reject_missing(self):
        seq=list(lines())
        for bad in [seq[2:],seq[:-1],seq+seq[:2],seq[1:]+seq[:1]]:
            with self.assertRaises(ValueError):c.observed(bad)

    def test_wrong_identity(self):
        for i,value in [(0,'CHAIN frame=0 pass=0 feature=2'),(1,'SEED pushes=91 index=91 seed=0 noise_off=0'),
                       (5,'SEED pushes=9 index=0 seed=1 noise_off=13')]:
            l=list(lines());l[i]=value
            with self.assertRaises(ValueError):c.observed(l)

    def test_controls_only(self):
        txt=c.bs.source()
        self.assertIn('taps.start(index%2,job.output);',txt)
        self.assertIn('require(taps.mask==0',txt)
        self.assertEqual(set(q[:2] for q in c.JOBS),{('tekakis','1')})
        self.assertEqual(txt.count('rt.record_engine('),1)
        self.assertEqual(txt.count('seed_begin();'),1)

    def test_wrong_counter_or_table(self):
        for i,raw in [(1,'index=0 seed=0 noise_off=0'),(5,'index=0 seed=2 noise_off=0'),
                      (7,'index=0 seed=2 noise_off=0'),(43,'index=0 seed=1 noise_off=0'),
                      (43,'index=1 seed=2 noise_off=0')]:
            seq=list(lines())
            seq[i]='SEED pushes=77 '+raw
            with self.assertRaises(ValueError): c.observed(seq)

    def test_existing_observations(self):
        import json
        for f in c.D.glob('*-first.json'):
            rows=json.loads(f.read_text())['trials'][0]['rows']
            obs=[]
            seen=[]
            for *_,tag in c.JOBS:
                seen.append(rows[tag]['pushes'])
                for z in seen[-1]:
                    obs.extend(['CHAIN frame={frame} pass={slot} feature={feature}'.format(**z),
                                'SEED pushes={pushes} index={index} seed={seed} noise_off={noise_off}'.format(**z)])
            self.assertEqual(c.observed(obs),seen)
