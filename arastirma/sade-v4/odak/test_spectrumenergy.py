"""Dondurulmuş adaylardan bağımsız matematik ve örneklem testleri."""
import unittest
import sys
sys.dont_write_bytecode = True
import spectrumenergy as s
import numpy as np


class SpectrumEnergy(unittest.TestCase):
    def test_relative(self):
        prior = s.e.read("energy_gap")
        limits = s.levels(prior)
        expected = s.e.read("stylebound")["results"]["common"]["relative"]["limits"]
        v = [[limits[t][k] for k in s.ORDER] for t in s.STYLES]
        self.assertEqual(v,expected)
        np.testing.assert_allclose(np.sqrt(np.mean(np.square(v),axis=0)),[7.46,14.03,1.94])
        prior["test"] = None
        self.assertEqual(s.levels(prior),limits)
        prior["fit"]["styles"]["natural"]["methods"]["Q"]["N1"] = 0.
        with self.assertRaises(ValueError):
            s.levels(prior)

    def test_bounds(self):
        limits = s.e.LIMITS
        self.assertEqual(s.margin(limits,limits),dict.fromkeys(s.ORDER,0.))
        m = s.margin(dict(X=15.,Q=2.,N1=8.),limits)
        self.assertLess(m["N1"],0.)
        self.assertGreater(m["X"],0.)
        self.assertGreater(m["Q"],0.)

    def test_angles(self):
        r = np.random.default_rng(514)
        x,p,q,y,t = r.random((5,7,5,3))
        rms = s.e.s.rms
        obs = dict(X=rms(y-x),P=rms(y-p),Q=rms(y-q),N3=rms(y-t))
        ref = dict(PX=rms(p-x),QP=rms(q-p),QX=rms(q-x),N3Q=rms(t-q))
        def direct(a,b):
            return np.mean(a*b)/(rms(a)*rms(b))
        z = s.alignment(obs,ref)
        np.testing.assert_allclose(list(z.values()),[direct(y-x,p-x),direct(y-x,q-x),direct(y-p,q-p),
                                  direct(y-q,q-p),direct(y-q,t-q)],atol=1.e-14,rtol=0.)
        self.assertIsNone(s.cosine(0.,1.,1.))
        self.assertEqual(s.cosine(1.,1.,2.),-1.)

    def test_cases(self):
        x,p,q = (np.array([n]) for n in (1.,2.,3.))
        def fake(a,b,c,**kw):
            self.assertIs(a,x)
            self.assertIs(c,q)
            if kw:
                self.assertFalse(kw["usable"])
                self.assertIsNone(kw["past"])
                self.assertEqual(kw["gap"],.5)
            return kw.get("slot",-1)
        self.assertEqual(list(s.cases(fake,(x,p,q))),list(zip(s.CONDITIONS,(-1,0,1))))

    def test_measures(self):
        x = np.full((32,108,108,3),.2)
        p,q = x+.1,x+.2
        targets = dict(X=x,Q=q,N1=p,N3=q)
        row,extra = s.measure(q,targets,p,p)
        self.assertEqual(len(row["N3"]),32)
        self.assertAlmostEqual(extra["shift"],25.5)
        self.assertAlmostEqual(extra["P"],25.5)
        self.assertEqual(extra["changed8"],32*108*108)
        for k in ("gradient","N1_colour","N3_colour","N1_detail","N3_detail"):
            self.assertEqual(extra[k],0.)
        z = q.copy()
        z[:,1::2,:,0]+=.05
        _,edge = s.measure(z,targets,p,q)
        self.assertGreater(edge["N3_detail"],0.)
        self.assertGreater(edge["N3_colour"],0.)
        with self.assertRaises(ValueError):
            s.measure(z+1.,targets,p,q)

    def test_pooling(self):
        z=s.pool([dict(Q=0.,changed8=1),dict(Q=2.,changed8=2)])
        self.assertAlmostEqual(z["Q"],np.sqrt(2.))
        self.assertEqual(z["changed8"],3)
        obs = dict(N1=[1.,1.,2.],N3=[1.,0.,1.+1.e-12])
        base = dict(N1=[2.,1.,1.],N3=[1.,1.,1.])
        counts=s.paired(obs,base)
        self.assertEqual(counts["N1"],dict(worse=1,better=1,delta=0.))
        self.assertEqual(counts["N3"]["worse"],0)
        self.assertEqual(counts["N3"]["better"],1)

    def test_no_candidate(self):
        # Test import independence even if an earlier, unrelated test has
        # already used the candidate in the parent process.
        import subprocess
        from pathlib import Path
        code = ("import sys; assert 'spectrummodel' not in sys.modules; "
                "import spectrumenergy; assert 'spectrummodel' not in sys.modules")
        subprocess.run([sys.executable,"-B","-c",code],cwd=Path(__file__).resolve().parent,check=True)


if __name__=="__main__":
    unittest.main()
