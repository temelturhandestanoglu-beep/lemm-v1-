import unittest
import numpy as np
import cohorts as c

class Cohort(unittest.TestCase):
    def test_identity_and_coverage(self):
        x=np.zeros((8,320,320,3),np.uint8)
        a=c.split((x,x))
        self.assertEqual(sum(t['n'] for t in a),58104)
        self.assertEqual(sum(t['n'] for t in a if t['age']),43040)
        self.assertEqual(len(a),27)
        self.assertTrue(all(t['mae']==0 and not t['trail'] for t in a))
        self.assertEqual(len([t for t in a if t['open']<=2]),12)

    def test_timing(self):
        x=np.zeros((8,320,320,3),np.uint8)
        f=x.copy()
        f[2,26:295,40:48]+=6
        a=c.split((f,x))
        hits=[t for t in a if t['trail']>0]
        self.assertEqual(len(hits),1)
        self.assertEqual((hits[0]['age'],hits[0]['open']),(0,2))
        self.assertIsNone(hits[0]['temporal_rms'])
        self.assertEqual([t['temporal_rms'] for t in a if t['open']==2 and t['age']==1],[6])
        self.assertEqual(sum(t['reverse'] for t in a),0)
        b=c.split((x,f))
        self.assertAlmostEqual(sum(t['reverse'] for t in b),hits[0]['trail'])
        self.assertEqual(sum(t['trail'] for t in b),0)

    def test_joint(self):
        with self.assertRaises(ValueError):
            c.compare([dict(open=1,age=0)],[])
