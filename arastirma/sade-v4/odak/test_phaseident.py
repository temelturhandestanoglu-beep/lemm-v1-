"""Yerel afin yörünge, kesinlik ve tutarsız komşu sınamaları."""
import json
import unittest
import phaseident as p
import numpy as np

class Ident(unittest.TestCase):
    def test_geometry(self):
        rows=p.clean_cases()
        self.assertEqual([r["rank"] for r in list(rows.values())[:5]],[0,1,2,3,3])
        self.assertTrue(rows["one_aligned"]["known_c"])
        self.assertFalse(rows["line4"]["known_c"])
        self.assertTrue(rows["line4"]["known_b"])
        self.assertFalse(rows["off_plane"]["known_b"])
        self.assertFalse(rows["mean1"]["known_b"])
        self.assertTrue(rows["gradient2"]["known_c"])
        self.assertFalse(rows["gradient_off"]["known_b"])
        self.assertEqual(rows["gradient_mean"]["rank"],3)
        self.assertEqual(rows["cross4"]["rank"],3)
        zero=p.identity(p.cols(),np.eye(3),np.zeros(3))
        self.assertTrue(zero["known_b"] and zero["known_c"])

    def test_radius(self):
        rng=np.random.default_rng(556781)
        for rank in range(4):
            for _ in range(12):
                U=rng.normal(size=(3,rank))@rng.normal(size=(rank,5))
                A=rng.normal(size=(3,3))
                A*=p.L/np.linalg.norm(A,2)
                z=rng.normal(size=3)
                V=A@U
                r,C,D=p.radius(U,V,z)
                B=np.linalg.lstsq(U.T,V.T,rcond=None)[0].T
                np.testing.assert_allclose(C@U,D@U,rtol=0.,atol=1.e-10)
                self.assertAlmostEqual(np.linalg.norm((C-D)@z),2.*r)
                self.assertLessEqual(np.linalg.norm((A-B)@z),r+1.e-10)

    def test_boundary_norm(self):
        # B zaten izin verilen normda. c ve R belirsizliği yine sürebilir.
        U=16.*p.I[:,:2]
        z=8.*p.BLUE
        for B in (np.diag([p.L,p.L,0.]),p.L*p.cols(p.BLUE,p.GREEN,0.*p.RED)):
            _,left,right=p.radius(U,B@U,z)
            seq=[p.orbit(A,z) for A in (left,B,right)]
            for key in ("b","c","R"):
                self.assertGreater(max(np.linalg.norm(t[key]-seq[1][key]) for t in seq),0.)

    def test_no_match(self):
        with self.assertRaises(ValueError):p.radius(p.I,2.*p.I,p.BLUE)
        with self.assertRaises(ValueError):p.radius(np.zeros((3,3)),p.I,p.BLUE)

    def test_coupled(self):
        d=p.equal_worlds()
        for t in d.values():
            x=p.X
            a=np.array(t["a"])
            for w in t["worlds"].values():
                A=np.array(w["A"])
                np.testing.assert_array_equal(A@np.asarray(t["U"]),t["V"])
                y=x
                for expected in (x+a,w["Q"],w["R"]):
                    y=x+a+A@(y-x)
                    np.testing.assert_array_equal(y,expected)
        self.assertEqual(d["unknown_b"]["half_diameter"],dict(b=6.,c=2.25,Q=6.,R=6.))
        self.assertEqual(d["known_b"]["half_diameter"],dict(b=0.,c=3.,Q=0.,R=3.))

    def test_quantisation(self):
        data=p.conditioning()
        z=data["rounded"]
        U=np.array(z["U"])
        self.assertEqual(np.linalg.matrix_rank(U),3)
        self.assertEqual(z["gap"]["R"],12.)
        for w in z["worlds"]:
            signal=(p.X+z["a"])[:,None]+w["A"]@U
            self.assertLess(abs(signal-z["P_neighbours"]).max(),.5)
        self.assertTrue((np.diff([r["error"]["b"] for r in data["rows"]])>0.).all())

    def test_bad_surface(self):
        data=p.wrong_surface()
        self.assertEqual(data["gap"],dict(b=10.,c=2.5,Q=10.,R=12.5))
        self.assertLess(data["invisible"]["residual"],1.e-10)
        self.assertGreater(data["disputed"]["residual"],1.)
        self.assertEqual(list(data["five"]["fits"]),["3"])

    def test_damage(self):
        d=json.loads(p.OUT.read_text())
        self.assertTrue(p.verify(d))
        d["clean"]["one"]["known_c"]=True
        with self.assertRaises(AssertionError):p.verify(d)

if __name__=="__main__":unittest.main()
