"""18. seri denetimi. Yeni modeli yüklemeden ölçüm ve yalıtım sınamaları."""
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
import lockenergy as s
import numpy as np


class LockEnergy(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(861233)
        x=rng.uniform(.25,.75,(2,4,5,3))
        self.a,self.b=rng.uniform(-.1,.1,(2,*x.shape))
        self.rgb=(x,x+self.a,x+self.a+self.b)
        self.damaged=[s.prev.fake(self.rgb,i) for i in (0,1)]

    def test_delivered_inputs(self):
        x,p,q=self.rgb
        a,b=self.a,self.b
        for i,first,second in ((0,a,.5*b+.3*a),(1,.5*a+.3*b,b)):
            _,u,v=self.damaged[i]
            np.testing.assert_allclose(u,x+first,rtol=0.,atol=4.e-16)
            np.testing.assert_allclose(v,u+second,rtol=0.,atol=4.e-16)
        def spy(*rgb,**kwargs):
            return rgb,kwargs
        observed={c:(live,values) for c,live,values in s.cases(spy,self.rgb,self.damaged)}
        self.assertEqual(set(observed),set(s.prev.CONDITIONS))
        for c,(live,(given,kw)) in observed.items():
            expected=self.damaged[int(c[-1])] if c.startswith("fake") else self.rgb
            self.assertIs(live,expected)
            for x,y in zip(expected,given,strict=True):
                self.assertIs(x,y)
            self.assertEqual(kw,{} if c=="full" else
                             dict(slot=int(c[-1]),gap=.5,past=None,age=0.,usable=False,change=-1.))

    def test_controls(self):
        import supportmodel
        plan=supportmodel.PLAN.copy()
        reduced=s.controls()
        normal=s.cases(supportmodel.pic,self.rgb,self.damaged)
        for (case,_,y),(orig,_,t) in zip(s.cases(reduced,self.rgb,self.damaged),normal,strict=True):
            self.assertEqual(case,orig)
            self.assertEqual(tuple(y),("talus","mica"))
            self.assertEqual(tuple(t),tuple(plan))
            for n in s.REPLAY:
                self.assertEqual(s.static_delta(y[n],t[n])["bits_differ"],0)
        self.assertEqual(supportmodel.PLAN,plan)

    def test_static_delta(self):
        a=np.zeros_like(self.a)
        b=a.copy()
        b.flat[0]=-0.
        self.assertEqual(s.static_delta(a,b),dict(bits_differ=1,max_codes=0.,rms=0.))
        b.flat[1]=.5
        d=s.static_delta(a,b)
        self.assertEqual(d["bits_differ"],2)
        self.assertEqual(d["max_codes"],127.5)
        self.assertAlmostEqual(d["rms"],127.5/np.sqrt(a.size))
        with self.assertRaises(AssertionError):
            s.static_delta(a,b.astype(np.float32))

    def test_different_denominators(self):
        x=np.full((32,108,108,3),.5)
        p=x+.0625
        q=p+.125
        targets=dict(X=x,Q=q,N3=q,N1=p)
        live=(x,p,p+.03125)
        y=live[2]
        tiles,r=s.prev.measured(y,targets,p,q,live)
        self.assertEqual(r["live_Q"],0.)
        self.assertEqual(r["Q"],.09375*255.)
        self.assertEqual(r["shift"],r["Q"])
        self.assertEqual(r["N3"],r["Q"])
        self.assertEqual(r["N1"],.03125*255.)
        np.testing.assert_array_equal(tiles["shift"],np.full(32,r["shift"]))

    def test_training_stage(self):
        columns=["N1","X","Q","N3"]
        modes=("pooled","relative")
        doc=dict(columns=columns,chosen=dict(pooled="7.38",relative="7.46"),history={})
        rows={style:dict(methods={}) for style in s.STYLES}
        for i,(mode,names) in enumerate(zip(modes,(s.NEW[:2],s.NEW[2:]),strict=True)):
            scores={}
            for j,(stage,n) in enumerate(zip(("projected","guarded"),names,strict=True)):
                scores[stage]=[]
                for z,style in enumerate(s.STYLES):
                    values=[1000*i+100*j+10*z+k for k in range(4)]
                    scores[stage].append(values)
                    rows[style]["methods"][n]=dict(zip(columns,values,strict=True))
            doc["history"][mode]={doc["chosen"][mode]:[dict(passed=True,measures=scores)]}
        rows[s.STYLES[-1]]["methods"]["jasper"]["N3"]+=.125
        result=s.training_delta(dict(styles=rows),doc)
        self.assertEqual(result["jasper"]["styles"][s.STYLES[-1]]["N3"],.125)
        self.assertEqual(sum(abs(v)for n in result.values()for r in n["styles"].values()
                             for v in r.values()),.125)

    def test_independent_audit(self):
        script=("import sys; from test_lockenergy import LockEnergy; "
                "assert 'lockmodel' not in sys.modules; "
                "LockEnergy()._check_interface(); "
                "assert 'lockmodel' not in sys.modules")
        subprocess.run([sys.executable,"-B","-c",script],cwd=s.D,check=True)

    def _check_interface(self):
        import jointaudit
        old=s.e.read("energy_support")
        stills=s.e.read("stills_nullspace")
        bad={n:{} for n in s.NEW}
        expected={n:{} for n in s.NEW}
        for part in ("fit","test"):
            rows=old[part]["all"]["methods"]
            for n in s.NEW:
                rows[n]=rows["helium"]
                stills[part][n]=stills[part]["helium"]
                for k in ("X","Q"):
                    lower=rows[n]["paired"][k]["lower"]
                    if lower:
                        expected[n][part+"/"+k+"_lower"]=lower
        mat={k:dict(all=dict(methods={n:dict(rgb=rows[n][k],paired={},introduced=0)
                                    for n in s.NEW})) for k in ("N1","N3")}
        fake={"material_lock":dict(targets=mat),"stills_lock":stills}
        with patch.dict(jointaudit.groups,lock=(""," ".join(s.NEW))),patch.object(jointaudit,"read",fake.__getitem__):
            out=jointaudit.pictures("lock",bad,old)
            self.assertEqual(tuple(out),s.NEW)
            self.assertEqual(bad,expected)
            mat["N3"]["all"]["methods"][s.NEW[0]]["rgb"]+=1.
            with self.assertRaises(AssertionError):
                jointaudit.pictures("lock",bad,old)


if __name__=="__main__":
    unittest.main()
