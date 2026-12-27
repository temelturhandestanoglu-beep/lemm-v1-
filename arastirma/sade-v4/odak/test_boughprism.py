"""Bough replay: test exact extension of Prism and regenerate its tables."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"boughprism.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_prism.py")))
G,V,CODE = c.G,c.V,prior.CODE
aggregate,worse,parts = prior.aggregate,prior.worse,prior.parts
report = c.bind(prior.report,c=c)
replay = c.bind(prior.replay,c=c)


class Arithmetic(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(V.sha(c.P.OUT),c.REFERENCE)
        self.assertEqual(c.NAMES,["V3","shield","willow","larch","elm","cedar","ash","birch","beech","maple",
                                  "hazel","holly","aspen","rowan"])
        self.assertEqual(c.MATCH[:10],c.P.MATCH)
        self.assertEqual(c.MATCH[-2:],(("holly","hazel"),("rowan","aspen")))
        self.assertEqual(tuple(c.empty_peaks()),("event","wall","dark","blank"))

    def test_unchanged(self):
        old = dict(outputs="ABC",controls="XYZ",row=dict(sums=[1.,2.],peaks=[[3,2],[5,4]]))
        new = dict(outputs="DEF",controls="XYZ",previous="ABC",row=dict(sums=[1.,2.,3.],peaks=[[3,2],[5,4],[2,1]]))
        c.unchanged(old,new)
        for k in ("previous","controls"):
            with self.assertRaises(AssertionError):
                c.unchanged(old,{**new,k:"?"})
        for v in ([1.],[1.,2.000000000000001,3.]):
            with self.assertRaises(AssertionError):
                c.unchanged(old,{**new,"row":{**new["row"],"sums":v}})
        new["row"]["peaks"][1][1] += 1
        with self.assertRaises(AssertionError):
            c.unchanged(old,new)

    def test_display(self):
        def module(names):
            return SimpleNamespace(batch=lambda t:{n:t[0] for n in names})
        m = SimpleNamespace(shield=module(["shield"]),grove=module(c.BASE[2:4]),crown=module(c.BASE[4:6]),
                            glade=module(c.BASE[6:]),bough=module(c.NEW),q=SimpleNamespace(boost=lambda *z:0.),
                            memo={})
        t = (np.full((2,2,3),.5),)*3+(None,0,np.zeros((2,2,3)),np.zeros((2,2,3)),
             np.ones((2,2)),np.zeros((2,2)),np.zeros((2,2,2)))
        G.freeze(t[:3]+t[5:])
        key,y = c.display(t,m,True)
        self.assertEqual(key,V.digest(t))
        self.assertEqual(y.shape,(2,2,14,3))
        self.assertTrue((y==.5).all())
        self.assertIs(y,c.display(t,m,False)[1])
        m.bough.batch = lambda u:{k:u[0] if u[3] is None else u[3] for k in c.NEW}
        with self.assertRaises(AssertionError):
            c.display(t,m,True)
        m.bough.batch = lambda u:{k:u[0]+.1*(k=="rowan") for k in c.NEW}
        with self.assertRaises(AssertionError):
            c.display(t,m,True)
        partial = (*t[:7],*G.freeze((t[7]*.5,t[7]*.5)),t[9])
        self.assertTrue((c.display(partial,m,True)[1][:,:,-1]==.6).all())

    def test_contrast(self):
        y = np.zeros((2,1,1,len(c.NAMES),3))
        y[0,0,0,-1] = (3.,-3.,0.)
        y[1,0,0,-2] = (1.,1.,1.)
        zones = {k:np.ones((2,1,1),bool) for k in c.P.CONTRAST}
        diff = c.contrast(y,np.zeros((2,1,1,3)),zones,7,1)["all"]
        self.assertEqual(diff["mae"]["sum"][-1],1.)
        self.assertEqual(diff["colour"]["sum"][-1],4.5)
        self.assertEqual([s[-1] for s in diff["mae"]["by_slot"]],[-1.,2.])
        self.assertEqual(diff["mae"]["peaks"][-1],[2.,0.,2.,7,0,0,0])


@unittest.skipUnless(c.OUT.is_file(),"Ölçüm tamamlanınca denetlenecek")
class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(c.OUT.read_text())
        cls.scenes = {(w,h,r):G.layers(w,h,r) for w,h in G.SIZES for r in G.RATES}

    test_isolation = c.bind(prior.Record.test_isolation,c=c)
    test_contrasts = c.bind(prior.Record.test_contrasts,c=c)
    test_integrity = c.bind(prior.Record.test_integrity,c=c)
    test_fields = c.bind(prior.Record.test_fields,c=SimpleNamespace(**vars(c),CONTROL=c.P.CONTROL))
    test_positions = c.bind(prior.Record.test_positions,c=c)

    def test_prior(self):
        c.verify(self.doc)
        for d in parts(self.doc).values():
            self.assertTrue(all(len(bytes.fromhex(r["previous"]))==32 for r in d["cases"].values()))

    def test_report(self):
        text = (D/"BOUGHPRISM.md").read_text()
        for block in report(self.doc):
            self.assertIn(block,text)


if __name__=="__main__":
    if sys.argv[1:2]==["--report"]:
        print("\n\n".join(report(json.loads(c.OUT.read_text()))))
    elif sys.argv[1:2]==["--case"]:
        if not __debug__ or len(sys.argv)<3:
            raise RuntimeError("Koşul anahtarı gerekli")
        doc = json.loads(c.OUT.read_text())
        for key in sys.argv[2:]:
            replay(doc,key)
            print("verified",key)
    else:
        unittest.main()
