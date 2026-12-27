"""Check the exact earlier Latticewall or Prism prefix, tables and replay."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent


def setup(c,prior,reference,markdown):
    report = c.bind(prior.report,c=c)
    replay = c.bind(prior.replay,c=c)
    G = c.G

    class Arithmetic(unittest.TestCase):
        def test_reference(self):
            self.assertEqual(c.V.sha(reference.OUT),c.REFERENCE)
            self.assertEqual(c.NAMES,reference.NAMES+["olive","cherry","plum","quince"])
            self.assertEqual(c.MATCH[:len(reference.MATCH)],reference.MATCH)
            self.assertEqual(c.MATCH[-2:],(("cherry","olive"),("quince","plum")))

        def test_display(self):
            # No method is needed for the sentinel and confidence checks.
            def old(t,m,check):
                return c.V.digest(t),np.stack([t[0]]*len(c.BASE),axis=2)
            show = c.bind(c.display,previous=old)
            m = SimpleNamespace(memo={},orchard=SimpleNamespace(batch=lambda t:{k:t[0] for k in c.NEW}))
            t = (np.full((2,2,3),.5),)*3+(None,0,np.zeros((2,2,3)),np.zeros((2,2,3)),
                 np.ones((2,2)),np.zeros((2,2)),np.zeros((2,2,2)))
            G.freeze(t[:3]+t[5:])
            key,y = show(t,m,True)
            self.assertEqual(y.shape,(2,2,len(c.NAMES),3))
            self.assertIs(y,show(t,m,False)[1])
            m.orchard.batch = lambda u:{k:u[0] if u[3] is None else u[3] for k in c.NEW}
            with self.assertRaises(AssertionError):
                show(t,m,True)
            m.orchard.batch = lambda u:{k:u[0]+.1*(k=="quince") for k in c.NEW}
            with self.assertRaises(AssertionError):
                show(t,m,True)

        def test_prefix(self):
            old = dict(baseline="abc",peaks=[[2,3],[1,4]],n=3)
            fresh = dict(baseline="abc",peaks=[[2,3],[1,4],[5,0]],n=3)
            c.B.unchanged(old,fresh)
            with self.assertRaises(AssertionError):
                c.B.unchanged(old,dict(**{**fresh,"baseline":"bad"}))
            fresh["peaks"][1][1] += 1
            with self.assertRaises(AssertionError):
                c.B.unchanged(old,fresh)

        def test_event_ties(self):
            # New method first fires in case 0, old method in case 1. A later
            # tie must keep both method groups' original first event address.
            score = (c if hasattr(c,"stable_events") else c.A).stable_events(2)
            mask = np.array([False,True]).reshape(2,1,1)
            top,old,expanded = {},{},{}
            for i,j in enumerate((2,1,1,2)):
                x = np.zeros((2,1,1,3,3))
                x[1,0,0,j,0] = 2.
                score({},x,mask,top,i)
                c.V.events({},x[...,:2,:],mask,old,i)
                c.V.events({},x,mask,expanded,i)
            for field in top:
                np.testing.assert_array_equal(top[field][:2],old[field])
                np.testing.assert_array_equal(top[field][2:],expanded[field][2:])
            self.assertEqual(top["new_step"][:,3].tolist(),[1.,1.,0.])
            self.assertEqual(top["new_colour_growth"][:,3].tolist(),[1.,1.,0.])

    @unittest.skipUnless(c.OUT.is_file(),"Ölçüm tamamlanınca denetlenecek")
    class Record(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.doc = json.loads(c.OUT.read_text())
            cls.scenes = {(w,h,r):G.layers(w,h,r) for w,h in G.SIZES for r in G.RATES}

        test_isolation = c.bind(prior.Record.test_isolation,c=c)
        test_contrasts = c.bind(prior.Record.test_contrasts,c=c)
        test_integrity = c.bind(prior.Record.test_integrity,c=c)
        test_fields = c.bind(prior.Record.test_fields,c=c)
        test_positions = c.bind(prior.Record.test_positions,c=c)

        def test_previous(self):
            c.verify(self.doc)
            for d in prior.parts(self.doc).values():
                self.assertTrue(all(len(bytes.fromhex(r["baseline"]))==32 for r in d["cases"].values()))

        def test_report(self):
            text = (D/markdown).read_text()
            for block in report(self.doc):
                self.assertIn(block,text)

    return SimpleNamespace(c=c,prior=prior,Arithmetic=Arithmetic,Record=Record,report=report,replay=replay,
                           G=G,CODE=prior.CODE,aggregate=prior.aggregate,worse=prior.worse,parts=prior.parts)


def main(api):
    if sys.argv[1:2]==["--report"]:
        print("\n\n".join(api.report(json.loads(api.c.OUT.read_text()))))
    elif sys.argv[1:2]==["--case"]:
        if not __debug__ or len(sys.argv)<3:
            raise RuntimeError("Koşul anahtarı gerekli")
        doc = json.loads(api.c.OUT.read_text())
        for key in sys.argv[2:]:
            api.replay(doc,key)
            print("verified",key)
    else:
        unittest.main()


c = SimpleNamespace(**runpy.run_path(str(D/"orchardlattice.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_latticewall.py")))
api = setup(c,prior,c.L,"ORCHARDLATTICE.md")
globals().update(vars(api))

if __name__=="__main__":
    main(api)
