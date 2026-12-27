"""Yeni modeli veya gerçek görüntü skorlarını açmadan 19. seri denetimini sınar."""
import sys
import subprocess
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
import groveenergy as g
import numpy as np


class GroveEnergy(unittest.TestCase):
    def setUp(self):
        self.rgb=tuple(np.random.default_rng(12451).uniform(.2,.8,(3,2,6,8,3)))
        self.damaged=[g.prev.fake(self.rgb,i) for i in (0,1)]

    def test_control_equivalence(self):
        import supportmodel,lockmodel
        plans=(supportmodel.PLAN.copy(),lockmodel.PLAN.copy())
        controls=g.controls()
        for c,images,result in g.lock.cases(controls,self.rgb,self.damaged):
            opts={} if c=="full" else dict(slot=int(c[-1]),gap=.5,age=0.,past=None,
                                          change=-1.,usable=False)
            full={**supportmodel.pic(*images,**opts),**lockmodel.pic(*images,**opts)}
            self.assertEqual(tuple(result),("talus","mica","jasper"))
            for n in result:
                self.assertEqual(g.lock.static_delta(result[n],full[n])["bits_differ"],0)
        self.assertEqual((supportmodel.PLAN,lockmodel.PLAN),plans)

    def test_inputs(self):
        def spy(*rgb,**options):
            return rgb,options
        seen=set()
        for c,live,(images,kw) in g.lock.cases(spy,self.rgb,self.damaged):
            seen.add(c)
            src=self.damaged[int(c[-1])] if c.startswith("fake")else self.rgb
            self.assertIs(live,src)
            for u,v in zip(src,images,strict=True):self.assertIs(u,v)
            self.assertEqual(kw,{} if c=="full" else
                dict(slot=int(c[-1]),gap=.5,age=0.,past=None,change=-1.,usable=False))
        self.assertEqual(seen,set(g.prev.CONDITIONS))

    def test_equality(self):
        images={n:self.rgb[i//2].copy()for i,n in enumerate(g.NEW)}
        self.assertTrue(all(not any(y.values())for y in g.pair_delta(images,True).values()))
        images["alder"][0,0,0,1]+=.1
        with self.assertRaises(AssertionError):
            g.pair_delta(images,True)
        rows=g.pair_delta(images,False)
        self.assertEqual(rows["alder"]["bits_differ"],1)
        self.assertEqual(rows["alder"]["changed8"],1)
        self.assertEqual(rows["willow"]["changed8"],0)
        self.assertAlmostEqual(rows["alder"]["max_codes"],25.5)

    def test_projection(self):
        fit={"methods":{}}
        training=dict(all=dict(methods={n:dict(N1=7.35,X=14.04,Q=1.96)for n in g.NEW}),
                      styles={s:dict(methods={})for s in g.STYLES})
        for width,pair in zip((8,16),g.PAIRS,strict=True):
            scores=[]
            for i,s in enumerate(g.STYLES):
                values=[width+j+.01*i for j in range(4)]
                scores.append(values)
                for n in pair:
                    training["styles"][s]["methods"][n]=dict(zip(("N1","X","Q","N3"),values,strict=True))
            last=dict(passed=True,active=list(range(width)),weights=[.125]*(width+1),
                      measures=dict(projected=scores,guarded=[[0.]*4]*3))
            fit["methods"][f"free/{width}/7.38"]=dict(attempts=[dict(passed=False),last])
        rec=g.training_delta(training,fit)
        self.assertEqual(rec["reed"]["alpha"],1.125)
        self.assertEqual(rec["alder"]["key"],"free/16/7.38")
        training["styles"]["natural"]["methods"]["larch"]["N3"]+=1.e-6
        with self.assertRaises(AssertionError):
            g.training_delta(training,fit)

    def test_independent_interface(self):
        script=("import sys; from test_groveenergy import GroveEnergy; "
                "assert 'grovemodel' not in sys.modules; "
                "GroveEnergy()._audit(); assert 'grovemodel' not in sys.modules")
        subprocess.run([sys.executable,"-B","-c",script],cwd=g.D,check=True)

    def _audit(self):
        import jointaudit
        energy={}
        stills={}
        for part in ("fit","test"):
            rows={n:dict(N1=7.1,N3=3.6,training_bounds=dict(X=True,N1=True,Q=True),
                         paired=dict(X=dict(lower=1),Q=dict(lower=0)))for n in g.NEW}
            energy[part]=dict(all=dict(methods=rows))
            stills[part]={n:dict(N1=7.1,N3=3.6)for n in g.NEW}
        targets={k:dict(all=dict(methods={n:dict(rgb=rows[n][k],paired={},introduced=0)
                                       for n in g.NEW}))for k in ("N1","N3")}
        records={"material_grove":dict(targets=targets),"stills_grove":stills}
        with patch.dict(jointaudit.groups,grove=(""," ".join(g.NEW))),patch.object(jointaudit,"read",records.__getitem__):
            bad={n:{}for n in g.NEW}
            self.assertEqual(tuple(jointaudit.pictures("grove",bad,energy)),g.NEW)
            self.assertEqual(bad,{n:{"fit/X_lower":1,"test/X_lower":1}for n in g.NEW})
            targets["N3"]["all"]["methods"]["willow"]["rgb"]+=.01
            with self.assertRaises(AssertionError):
                jointaudit.pictures("grove",bad,energy)


if __name__=="__main__":
    unittest.main()
