"""Common real shifts: independent endpoint, identity, nearest and record checks."""
from fractions import Fraction
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
m = SimpleNamespace(**runpy.run_path(str(D/"integerlock.py")))
U = m.U


class IntegerLock(unittest.TestCase):
    def test_every_half_boundary(self):
        halves = np.arange(0x3c01,dtype=np.uint16).view(np.float16).astype(float)
        mid = (halves[1:]+halves[:-1])*.5
        active = np.arange(len(mid))
        np.testing.assert_array_equal(np.nextafter(mid,0.).astype(np.float16),halves[:-1])
        np.testing.assert_array_equal(np.nextafter(mid,1.).astype(np.float16),halves[1:])
        np.testing.assert_array_equal(mid.astype(np.float16),halves[active+(active%2)])
        x = m.EDGE[1:-1]/(255*U)
        np.testing.assert_array_equal(m.encode(np.nextafter(x,0.)),np.arange(255))
        np.testing.assert_array_equal(m.encode(np.nextafter(x,1.)),np.arange(1,256))
        np.testing.assert_array_equal(m.encode(x),np.arange(255)+m.LC[1:])
        np.testing.assert_array_equal(~m.LC[1:],m.HC[:-1])
        self.assertEqual(m.encode(.5),128)
        self.assertTrue(m.LC[0] and m.HC[-1])

    def test_fraction_and_vectorized(self):
        rng = np.random.default_rng(337)
        q4 = np.vstack((rng.integers(0,1021,(180,3)),[[0,7,8],[12,1020,692],[514,574,958],
                         [2,510,1018],[400,254,394],[400,254,390]]))
        s = m.regions(q4)
        for i,q in enumerate(q4):
            got = list(m.real_intervals([Fraction(int(v),4) for v in q]))
            expected = [(int(m.K[j]),Fraction(int(s.l[i,j]),U),Fraction(int(s.r[i,j]),U),
                         bool(s.lc[i,j]),bool(s.hc[i,j])) for j in np.flatnonzero(s.ok[i])]
            self.assertEqual(got,expected)
        self.assertEqual(list(m.real_intervals([0,127,255])),[(0,0,0,True,True)])
        # Values off the quarter-code grid also yield a complete rational partition.
        a = (Fraction(43,7),Fraction(443,11),Fraction(901,13))
        cells = list(m.real_intervals(a))
        self.assertTrue(any(k==0 and l<=0<=r for k,l,r,_,_ in cells))
        q = np.array(list(map(float,a)))
        for k,l,r,_,_ in cells:
            y = np.array([float(v+(l+r)/2) for v in a])
            np.testing.assert_array_equal(m.encode(y/255.),m.encode(q/255.)+k)
        with self.assertRaises(ValueError):
            list(m.real_intervals([1,2,256]))
        with self.assertRaises(ValueError):
            m.regions(np.full((3,3),.5))

    def test_identity(self):
        q = np.arange(1021)
        all_rgb = np.vstack([np.column_stack((q,q,q)),np.column_stack((q,1020-q,(q*71)%1021))])
        s = m.prepare(m.regions(all_rgb))
        z = np.zeros(len(q)*2,dtype=int)
        for requested in (z,z+8*U,z-9*U):
            same = m.flat(all_rgb,all_rgb,all_rgb)
            g,byte = m.project(s,requested,same)
            np.testing.assert_array_equal(g,z)
            np.testing.assert_array_equal((s.q+g[:,None])/(255*U),all_rgb/1020.)
            np.testing.assert_array_equal(byte,m.encode(all_rgb/1020.))

    def test_all_intervals(self):
        # Directly test every endpoint in a mixed grid of colours, including
        # open ends. This test concerns exact rational box limits.
        q4 = np.random.default_rng(8).integers(0,1021,(2500,3))
        s = m.regions(q4)
        i,j = np.where(s.ok)
        goal = s.base[i]+m.K[j,None]
        for value,closed,offset in ((s.l,s.lc,-1),(s.r,s.hc,1)):
            g = value[i,j]
            def valid(u):
                rgb = m.encode((s.q[i]+u[:,None])/(255*U))
                return (u>=s.low[i])&(u<=s.high[i])&(rgb==goal).all(-1)
            np.testing.assert_array_equal(valid(g),closed[i,j])
            self.assertFalse(valid(g+offset).any())
        # Independent membership by storage at random sub-code requests.
        for _ in range(24):
            g = np.random.default_rng(24+_).integers(-14*U,14*U+1,len(q4))
            byte = m.encode((s.q+g[:,None])/(255*U))
            ok = (g>=s.low)&(g<=s.high)&(m.opp(byte)==m.opp(s.base)).all(-1)
            inside = ((g[:,None]>s.l)|((g[:,None]==s.l)&s.lc))&((g[:,None]<s.r)|((g[:,None]==s.r)&s.hc))
            np.testing.assert_array_equal((inside&s.ok).sum(1),ok.astype(int))

    def test_closest(self):
        rng = np.random.default_rng(13)
        s = m.prepare(m.regions(rng.integers(0,1021,(2000,3))))
        for n in range(9):
            want = rng.integers(-25*U,25*U+1,len(s.q))
            for method,a,b,ok in ((s.closest,s.i,s.j,s.ok),(s.closure,s.l,s.r,s.ok),
                                   (s.integer,-((-s.i)//U)*U,(s.j//U)*U,s.ok)):
                g,_ = method(want)
                choice = np.clip(want[:,None],a,b)
                dist = np.where(ok&(a<=b),abs(choice-want[:,None]),100*U)
                winner = dist.argmin(1)
                np.testing.assert_array_equal(g,choice[np.arange(len(g)),winner])
            out,lower = m.evaluate(s,want)
            av = abs(out["locked"][0]-want)
            self.assertTrue((av<=abs(lower-want)+1).all())
            self.assertTrue((av<=abs(out["whole"][0]-want)).all())

    def test_counterexamples(self):
        intervals = list(m.real_intervals([128.5,143.5,239.5]))
        self.assertEqual(intervals[0],(0,Fraction(-1,4096),Fraction(239,4096),False,True))
        q = np.array([[18,61,191],[14,61,191]])
        s = m.prepare(m.regions(q))
        for g in (-10*U,-U,0,U,10*U):
            _,y = m.project(s,np.full(len(q),g))
            self.assertEqual(m.step(y[0],y[1]),2)
        self.assertEqual(m.encode(np.array([3.5,4.5])/255.).tolist(),[3,5])
        a,b = np.arange(1021)/1020.,np.arange(1021)
        diff = np.diff(m.encode(a)[b%4==2])
        self.assertEqual(int((diff==2).sum()),21)

    def test_record(self):
        doc = json.loads(m.OUT.read_text())
        self.assertEqual(doc["inputs"],m.sources())
        self.assertEqual((doc["centres"],doc["bank"],doc["flat"]),(32768,m.START,0))
        z = doc["intervals"]
        self.assertEqual(sum(z["count"].values()),32768)
        self.assertEqual(sum(int(k)*n for k,n in z["count"].items()),z["cells"])
        self.assertEqual(z["cells"]+z["missing_codes"],z["separate_codes"])
        for result in (doc["requested"],doc["sweep"]["summary"]):
            self.assertEqual(result["locked"]["difference"],0)
            self.assertEqual(result["whole"]["difference"],0)
            self.assertLess(result["locked"]["total"]["rms"],result["whole"]["total"]["rms"])
        steps = doc["steps"]
        self.assertEqual((steps["all"]["n"],steps["stable"]["n"]),(196608,2424))
        for key in ("all","stable","dark","light","fixed_colour"):
            r = steps[key]["methods"]
            self.assertEqual(r["locked"],r["Q"])
            self.assertEqual(r["whole"],r["Q"])
            for d in r.values():
                self.assertEqual(d["over"],d["added"]+d["kept"])
                self.assertEqual(r["plain"]["over"],d["removed"]+d["kept"])
                self.assertEqual(sum(d["hist"].values()),steps[key]["n"])
        self.assertEqual((steps["stable"]["methods"]["locked"]["over"],steps["peak_rgb"]["peak"]),(40,15))


if __name__=="__main__":
    unittest.main()
