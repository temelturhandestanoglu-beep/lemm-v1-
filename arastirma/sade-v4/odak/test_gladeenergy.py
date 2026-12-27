"""Aday modülünü ve ayrılmış pikselleri yüklemeden sentetik kontrolleri çalıştır."""
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
import gladeenergy as s
import numpy as np


class GladeEnergy(unittest.TestCase):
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
            return dict(ash=x,birch=z,beech=x,maple=x)
        with self.assertRaises(AssertionError):s.surface(predictor,self.rgb,{},dict(scores={}))
        def invalid(x,p,q,slot,gap,age,past,usable,change):
            z=x+(0. if usable else .1)
            return dict(ash=x,birch=z,beech=x,maple=x)
        rows={k:{}for k in s.NEW}
        with patch.object(s.e,"rms_by_tile",return_value={}):
            out=s.surface(invalid,self.rgb,{},dict(scores=rows,damaged_tiles=[rows,rows]))
        for c,t in out.items():
            self.assertEqual(t["birch"]["changed8"],0 if c.startswith("valid")else 48)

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
        images["maple"][0,0,0,2]+=.1
        with self.assertRaises(AssertionError):s.pair_delta(images,True)
        r=s.pair_delta(images,False)
        self.assertEqual(r["birch"]["bits_differ"],0)
        self.assertEqual(r["maple"]["bits_differ"],1)
        self.assertAlmostEqual(r["maple"]["max_codes"],25.5)
        self.assertEqual(r["maple"]["changed8"],1)

    def test_parts(self):
        a,b,_=self.rgb
        z=s.error_parts(a,b)
        self.assertAlmostEqual(z["light"]+z["colour"],np.mean((255.*(a-b))**2),places=10)
        self.assertAlmostEqual(s.error_parts(a+.025,a)["colour"],0.)
        self.assertAlmostEqual(s.error_parts(a+np.array([.125,0.,-.125]),a)["light"],0.)

    def test_training(self):
        x=dict(styles={k:dict(methods={}) for k in s.STYLES})
        fit=dict(phase=0,tiles=96,experiments={},columns=["N1","X","Q","N3"])
        select={}
        for i,pair in enumerate(s.PAIRS):
            rows=[]
            key=f"group{i}"
            for j,k in enumerate(s.STYLES):
                row=[20*i+5*j+t for t in range(4)]
                rows.append(row)
                for n in pair:
                    select[n]=key
                    x["styles"][k]["methods"][n]=dict(zip(("N1","X","Q","N3"),row,strict=True))
            final=dict(passed=True,measures=dict(projected=rows,guarded=[[.1]*4]*3))
            fit["experiments"][key]=dict(history=[dict(passed=False),final])
        out=s.training_delta(x,fit,select)
        self.assertEqual(tuple(out),s.NEW)
        self.assertEqual(out["ash"],out["birch"])
        self.assertEqual(out["beech"]["source"],"group1")
        x["styles"]["cinematic"]["methods"]["maple"]["N1"]+=1.e-5
        with self.assertRaises(AssertionError):s.training_delta(x,fit,select)

    def test_independent_audit(self):
        script=("import sys; from test_gladeenergy import GladeEnergy; "
                "assert 'glademodel' not in sys.modules and 'gladeplan' not in sys.modules; "
                "GladeEnergy()._audit(); "
                "assert 'glademodel' not in sys.modules and 'gladeplan' not in sys.modules")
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
        records={"material_glade":dict(targets=targets),"stills_glade":stills}
        with patch.dict(jointaudit.groups,glade=(""," ".join(s.NEW))),patch.object(jointaudit,"read",records.__getitem__):
            bad={n:{}for n in s.NEW}
            self.assertEqual(tuple(jointaudit.pictures("glade",bad,energy)),s.NEW)
            self.assertEqual(bad,{n:{"fit/X_lower":2,"test/X_lower":2}for n in s.NEW})
            targets["N1"]["all"]["methods"]["ash"]["rgb"]+=.01
            with self.assertRaises(AssertionError):jointaudit.pictures("glade",bad,energy)


if __name__=="__main__":
    unittest.main()
