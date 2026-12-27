"""Tek kanallı minimaks çözümü ve önceden açılmış CPU kanıtı."""
from pathlib import Path
from random import Random
import runpy
from types import SimpleNamespace
import unittest

M=SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("model36.py"))))


class Model36(unittest.TestCase):
    def test_range(self):
        for a in ((1.1,.5,0.),(.4,0.,-.01),(.4,1.,.1),(.5,.6,float("nan"))):
            with self.assertRaises(ValueError):
                M.solve(*a)
        for x,i in ((0.,1.),(1.,0.),(.184,.37)):
            self.assertEqual(M.solve(x,i,0.),(x,x,0.))

    def test_consistency(self):
        # İki aralığın çıplak orta noktaları aynı cevap eğrisinden gelemiyor.
        self.assertFalse(M.allowed(.2,.4,.3,.4,.65))
        p,q,r=M.solve(.2,.4,.3)
        self.assertTrue(M.allowed(.2,.4,.3,p,q))
        self.assertAlmostEqual(p,.375)
        self.assertAlmostEqual(q,.65)
        self.assertAlmostEqual(r,.15)
        p,q,r=M.solve(.5,.75,.25)
        self.assertAlmostEqual(r,.25)
        # Tutarlılık koşulu kutunun yarı genişliğinden daha büyük hata gerektirebilir.
        p,q,r=M.solve(.25,.5,.4)
        self.assertAlmostEqual(r,1/6)
        self.assertTrue(M.allowed(.25,.5,.4,p,q))

    def test_minimax_certificate(self):
        # Her kanalda iki uç tanığı gerçekler. Daha küçük yarıçap boş ya da tutarsız.
        for n in (8,13):
            for X in range(n+1):
                for I in range(n+1):
                    for F in range(n+1-I):
                        x,i,m=X/n,I/n,F/n
                        p,q,r=M.solve(x,i,m)
                        self.assertTrue(M.allowed(x,i,m,p,q),(x,i,m,p,q))
                        a=x+max(0,m-abs(x-i))
                        b=min(1.,x+m)
                        c=a+max(0,m-abs(a-i))
                        d=min(1.,b+m)
                        self.assertTrue(M.allowed(x,i,m,a,c))
                        self.assertTrue(M.allowed(x,i,m,b,d))
                        self.assertAlmostEqual(max(p-a,b-p,q-c,d-q),r)
                        self.assertLessEqual(r,m+1e-12)
                        tight=r-1e-7
                        left=max(a,b-tight)
                        self.assertTrue(left>min(b,a+tight) or d-tight>c+tight
                                        or left+max(0,m-abs(left-i))>c+tight)
                        pr,qr,rr=M.solve((n-X)/n,(n-I)/n,-m)
                        for u,v in ((p,1-pr),(q,1-qr),(r,rr)):
                            self.assertAlmostEqual(u,v)

    def test_counterexample(self):
        # Aynı gözlem, uyumlu iki farklı doğru cevap. Düz F sadece ikincisini yakalar.
        p,q,r=M.solve(.2,.6,.2)
        self.assertTrue(M.allowed(.2,.6,.2,.2,.2))
        self.assertTrue(M.allowed(.2,.6,.2,.4,.6))
        self.assertAlmostEqual(q,.4)
        self.assertAlmostEqual(r,.2)
        self.assertAlmostEqual(M.constant(.2,.6,.2)[1],.6)

    def test_reflection(self):
        rng=Random(196118)
        for _ in range(10000):
            x,i=rng.random(),rng.random()
            f=rng.random()-i
            p,q,r=M.solve(x,i,f)
            a,b,s=M.solve(1-x,1-i,-f)
            self.assertTrue(M.allowed(x,i,f,p,q))
            self.assertLessEqual(r,abs(f)+1.e-12)
            self.assertLess(abs(1-p-a)+abs(1-q-b)+abs(r-s),1.e-10)

    def test_recorded(self):
        rows=[M.evaluate(*u) for u in M.eligible("wiretrace35")]
        odd=[v for v in rows if v["slot"]]
        even=[v for v in rows if not v["slot"]]
        self.assertEqual((len(odd),len(even)),(26,38))
        self.assertEqual(M.totals(odd)["compatible"],[26,0,14])
        self.assertTrue(all(abs(v["target"][1][0]-v["args"][1][0])>abs(v["args"][1][2]) for v in odd))
        self.assertEqual(M.totals(odd)["vs_F"]["worse"],26)
        for r in rows:
            for args,pq in zip(r["args"],r["model"]):
                self.assertTrue(M.allowed(*args,*pq[:2]))
                if r["slot"]==0:
                    self.assertAlmostEqual(args[0]+args[2],pq[0])
        self.assertEqual(len(list(M.eligible("shadeprobe30"))),8)


if __name__=="__main__":
    unittest.main()
