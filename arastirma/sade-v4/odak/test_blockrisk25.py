"""Kaymış ızgara, iki olaysız eş, işaret ve tek kod sınırlarını doğrula."""
import unittest
import blockrisk25 as b
import numpy as np

class Risk(unittest.TestCase):
    def test_pairing(self):
        xyz=np.array([[14,15,2],[15,15,2],[16,15,2],[17,15,4],[16,16,2]])
        i,j=b.cs.neighbours(xyz,"x")
        self.assertEqual(list(zip(i,j)),[(0,1),(1,2)])
        i,j=b.cs.neighbours(xyz,"y")
        self.assertEqual(list(zip(i,j)),[(2,4)])

    def test_seam(self):
        xyz=np.array([[14,15,1],[15,15,1],[16,15,1],[17,15,1]])
        v=np.zeros((2,6,4,3),np.uint8)
        v[:,:,2:]=2
        before={n:v.copy() for n in b.NAMES}
        before["reach"][0,0,2:,1]=0
        d=b.spatial(xyz,before,"x")
        self.assertEqual(d["phase"][0],1)
        for k,g in d["groups"].items():
            self.assertEqual(b.count(g["n"]),6 if k=="seam" else 12)
            self.assertEqual(b.count(g["models"]["V3"]["residual"]),0)
            self.assertEqual(b.count(g["models"]["reach"]["residual"]),4 if k=="seam" else 0)
        t=d["groups"]["seam"]["models"]["reach"]
        self.assertEqual(t["vs_cadence"]["energy"],4)
        self.assertEqual(t["worst"]["change"],[0,-2,0])
        self.assertEqual(t["worst"]["slot"],1)

    def test_stable_masks(self):
        xyz=np.array([[15,15,1]])
        ref=np.zeros((5,1,3),np.int32)
        ref[1]=5
        d=ref.copy()
        d[0]=1
        d[1]=[0,2,0]
        d[2]=[1,0,-1]
        row=b.movement(d,ref,xyz)
        self.assertEqual(b.count(row["rgb"]["stable"]),4)
        self.assertEqual(b.count(row["chroma"]["stable"]),5)
        self.assertEqual(b.count(row["rgb"]["nonzero"]),2)
        self.assertEqual(b.count(row["rgb"]["over"]),0)
        self.assertEqual(b.count(row["chroma"]["over"]),1)
        self.assertEqual(row["chroma"]["worst"]["change"],[-2,-2])
        self.assertEqual(row["chroma"]["worst"]["frame"],3)

    def test_opposed(self):
        xyz=np.array([[15,15,2],[6,6,2]])
        ref=np.zeros((5,2,3),np.int32)
        d=ref.copy()
        d[0]=[1,-1,0]
        prior=ref.copy()
        prior[1,0]=[2,0,0]
        diff=b.movement(d,ref,xyz,prior)["chroma"]["vs_cadence"]
        self.assertEqual(b.count(diff["added"]),2)
        self.assertEqual(b.count(diff["removed"]),1)
        self.assertEqual(b.count(diff["near_added"]),1)
        self.assertEqual(b.count(diff["rgb_one"]),2)

    def test_signed(self):
        v=np.zeros((2,6,1,3),np.uint8)
        v[1,0]=[255,0,255]
        v[0,1]=[255,0,255]
        np.testing.assert_array_equal(np.diff(b.view(v,"residual"),axis=0)[0,0],[510,0,510])
        np.testing.assert_array_equal(np.diff(b.view(v,"event"),axis=0)[0,0],[255,0,255])

    def test_integrity(self):
        with self.assertRaises(ValueError):b.wr.checked(b"broken",b.wr.digest(b"archived"))

    def test_rejection(self):
        d=b.read("blockrisk25")
        self.assertTrue(b.verify(d))
        d["cases"]["base/flat/walk60"]["edges"]["y"]["residual_sse"]["witness"][0]+=1
        with self.assertRaises(AssertionError):b.verify(d)

if __name__=="__main__":unittest.main()
