"""Aday modülünü ve ayrılmış pikselleri yüklemeden sentetik kontrolleri çalıştır."""
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
import orchardenergy as s
import numpy as np


class OrchardEnergy(unittest.TestCase):
    def setUp(self):
        self.rgb=tuple(np.random.default_rng(26631).uniform(.2,.8,(3,2,4,6,3)))

    def test_inputs(self):
        damaged=[s.prev.fake(self.rgb,i) for i in (0,1)]
        def spy(*rgb,**kw):
            return rgb,kw
        seen=set()
        for c,live,(images,kw) in s.lock.cases(spy,self.rgb,damaged):
            seen.add(c)
            expected=damaged[int(c[-1])] if c.startswith("fake") else self.rgb
            self.assertIs(live,expected)
            for a,b in zip(images,expected,strict=True):self.assertIs(a,b)
            self.assertEqual(kw,{} if c=="full" else
                             dict(slot=int(c[-1]),gap=.5,past=None,age=0.,change=-1.,usable=False))
        self.assertEqual(seen,set(s.prev.CONDITIONS))

    def test_tail(self):
        for count in (96,288):
            a=np.arange(2*count).reshape(-1,2)
            r=s.tail(a,np.zeros_like(a))
            self.assertEqual(r["n"],2*count)
            self.assertEqual(r["top"],count//4)
            self.assertEqual(r["tail"],(2*count-1+2*count-count//4)/2.)
            self.assertEqual(r["lost"],[count-1,count])
            self.assertEqual(r["at"],[count-1,1])
            k=s.tail(np.full_like(a,7),np.full_like(a,3))
            self.assertEqual(k["tail"],1.)

    def test_stored(self):
        x=self.rgb[0]
        out=s.stored(x,dict(N1=x,N3=1.-x))
        ref=np.rint(255.*x.astype(np.float16).astype(float))
        self.assertEqual(np.shape(out),(2,2))
        for i in range(2):
            self.assertAlmostEqual(out[i][0],np.mean((ref[i]-255.*x[i])**2))
            self.assertAlmostEqual(out[i][1],np.mean((ref[i]-255.*(1.-x[i]))**2))

    def test_blocked(self):
        def predictor(x,p,q,slot,age,past):
            return dict(a=(p-x)+past,b=(q-p)*age+slot)
        kwargs=dict(slot=1,age=.25,past=self.rgb[2])
        z=predictor(*self.rgb,**kwargs)
        t=s.blocked(predictor,1)(*self.rgb,**kwargs)
        self.assertEqual(tuple(z),tuple(t))
        for n in z:np.testing.assert_array_equal(z[n],t[n])

    def test_surface(self):
        count=0
        for c,(live,kw) in s.surface_cases(lambda *args,**kw:(args,kw),self.rgb):
            slot=int(c[-1])
            fresh=not c.startswith("fake")
            expected=self.rgb if fresh else s.prev.fake(self.rgb,slot)
            for x,y in zip(expected,live,strict=True):np.testing.assert_array_equal(x,y)
            past=kw.pop("past")
            if c.startswith("valid"):
                np.testing.assert_array_equal(past,self.rgb[slot+1]-self.rgb[slot])
            else:self.assertIsNone(past)
            self.assertEqual(kw,dict(slot=slot,gap=0. if fresh else .5,age=1. if fresh else .5,
                                   usable=c.startswith("valid"),change=-1.))
            count+=1
        self.assertEqual(count,6)

    def test_surface_independence(self):
        def predictor(x,p,q,slot,gap,age,past,usable,change):
            z=x+(.1 if usable else 0.)
            return dict(olive=x,cherry=z,plum=x,quince=x)
        with self.assertRaises(AssertionError):s.surface(predictor,self.rgb,{},dict(scores={}))
        def invalid(x,p,q,slot,gap,age,past,usable,change):
            z=x+(0. if usable else .1)
            return dict(olive=x,cherry=z,plum=x,quince=x)
        rows={k:{}for k in s.NEW}
        with patch.object(s.e,"rms_by_tile",return_value={}):
            out=s.surface(invalid,self.rgb,{},dict(scores=rows,damaged_tiles=[rows,rows]))
        for c,t in out.items():
            self.assertEqual(t["cherry"]["changed8"],0 if c.startswith("valid")else 48)

    def test_colour(self):
        q=np.array([[[[.1,.2,.3],[.6,.7,.8]]]])
        r=s.colour(np.full_like(q,.3),q,q)
        self.assertEqual(r,dict(exact=2,lower=2,lost_exact=2,stored_lower=2,stored_lost=2))

    def test_angle(self):
        q=np.array([[.5,.4,.4],[.5,.4,.4],[.4,.4,.4],[.4,.4,.5]])
        y=np.array([[.6,.4,.4],[.4,.4,.7],[.6,.4,.4],[.6,.4,.4]])
        n3=q.copy()
        n3[-1]=[.5,.4,.4]
        z=s.angle(y,q,n3)
        self.assertEqual(z["all"],dict(pixels=4,valid=3,higher=4,eligible=3,worse=1,over1=1,better=1))
        self.assertEqual(z["exact"],dict(pixels=3,valid=2,higher=3,eligible=2,worse=1,over1=1,better=0))

    def test_equality(self):
        images={n:self.rgb[i//2].copy()for i,n in enumerate(s.NEW)}
        self.assertTrue(all(not any(z.values())for z in s.pair_delta(images,True).values()))
        images["quince"][0,0,0,2]+=.1
        with self.assertRaises(AssertionError):s.pair_delta(images,True)
        r=s.pair_delta(images,False)
        self.assertEqual(r["cherry"]["bits_differ"],0)
        self.assertEqual(r["quince"]["bits_differ"],1)
        self.assertAlmostEqual(r["quince"]["max_codes"],25.5)
        self.assertEqual(r["quince"]["changed8"],1)

    def test_parts(self):
        a,b,_=self.rgb
        z=s.error_parts(a,b)
        self.assertAlmostEqual(z["light"]+z["colour"],np.mean((255.*(a-b))**2),places=10)
        self.assertAlmostEqual(s.error_parts(a+.025,a)["colour"],0.)
        self.assertAlmostEqual(s.error_parts(a+np.array([.125,0.,-.125]),a)["light"],0.)

    def test_training(self):
        x=dict(styles={k:dict(methods={}) for k in s.STYLES})
        fit={}
        for i,pair in enumerate(s.PAIRS):
            rows=[]
            key=f"group{i}"
            for j,k in enumerate(s.STYLES):
                row=[20*i+5*j+t for t in range(4)]
                rows.append(row)
                for n in pair:
                    x["styles"][k]["methods"][n]=dict(zip(("N1","X","Q","N3"),row,strict=True))
            fit[s.CHOICE[pair[0]]]=dict(source=key,scores=rows)
        out=s.training_delta(x,fit)
        self.assertEqual(tuple(out),s.NEW)
        self.assertEqual(out["olive"],out["cherry"])
        self.assertEqual(out["plum"]["source"],"group1")
        x["styles"]["cinematic"]["methods"]["quince"]["N1"]+=1.e-5
        with self.assertRaises(AssertionError):s.training_delta(x,fit)

    def test_independent_audit(self):
        script=("import sys; from test_orchardenergy import OrchardEnergy; "
                "assert 'orchardmodel' not in sys.modules and 'orchardplan' not in sys.modules; "
                "OrchardEnergy()._audit(); "
                "assert 'orchardmodel' not in sys.modules and 'orchardplan' not in sys.modules")
        subprocess.run([sys.executable,"-B","-c",script],cwd=s.D,check=True)

    def _audit(self):
        import jointaudit
        energy={}
        stills={}
        for part in ("fit","test"):
            rows={n:dict(N1=7.1,N3=3.6,training_bounds=dict(X=True,N1=True,Q=True),
                         paired=dict(X=dict(lower=2),Q=dict(lower=0)))for n in s.NEW}
            energy[part]=dict(all=dict(methods=rows))
            stills[part]={n:dict(N1=7.1,N3=3.6)for n in s.NEW}
        targets={k:dict(all=dict(methods={n:dict(rgb=rows[n][k],paired={},introduced=0)
                                       for n in s.NEW}))for k in ("N1","N3")}
        records={"material_orchard":dict(targets=targets),"stills_orchard":stills}
        with patch.dict(jointaudit.groups,orchard=(""," ".join(s.NEW))),patch.object(jointaudit,"read",records.__getitem__):
            bad={n:{}for n in s.NEW}
            self.assertEqual(tuple(jointaudit.pictures("orchard",bad,energy)),s.NEW)
            self.assertEqual(bad,{n:{"fit/X_lower":2,"test/X_lower":2}for n in s.NEW})
            targets["N1"]["all"]["methods"]["olive"]["rgb"]+=.01
            with self.assertRaises(AssertionError):jointaudit.pictures("orchard",bad,energy)


if __name__=="__main__":
    unittest.main()
