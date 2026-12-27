"""Check the separation of shared-code jumps from changes of the target."""
import unittest
import numpy as np
import sprigphase as s


class Shared(unittest.TestCase):
    def test_weights(self):
        a,b,c = s.weights()
        np.testing.assert_array_equal(a,c)
        np.testing.assert_array_equal(np.flatnonzero(a!=b),[3,12,14])
        np.testing.assert_array_equal(a[s.BLUE],2.*b[s.BLUE])
        self.assertEqual([s.sc.gf.c.groveplan.ACTIVE[i] for i in s.BLUE],
                         ["b_curve_b","t_curve_b","a_dark_b"])

    def test_identity(self):
        q = np.random.default_rng(4572).integers(0,1021,(1024,3))/1020.
        m = s.carry.matrix(q,q,q)
        for k,w in zip(s.NAMES,s.weights(),strict=True):
            t,_,_,_ = s.response(q,q,q,m,w,k)
            np.testing.assert_array_equal(t,q)

    def test_secondary(self):
        rng = np.random.default_rng(22)
        x,p,q = rng.integers(0,1021,(3,400,3))/1020.
        e,_,y = s.sc.outputs(s.carry.matrix(x,p,q),x,p,q,"signed",s.weights()[0])
        z = s.phase(q,e,y)
        h = s.sc.code(q,e,"sum")
        desired = s.cell.opp(h)
        base = s.carry.carry(q,e,y,"common")
        def cost(t):
            return np.square(s.cell.opp(s.cell.encode(t))-desired).sum(-1)
        np.testing.assert_array_equal(cost(z),cost(base))
        lo,hi = s.cell.bounds(q)
        self.assertTrue(((q+lo<=z)&(z<=q+hi)).all())
        # Enumerate every legal green, including colour targets outside the box.
        a,b = s.cell.encode(q+lo),s.cell.encode(q+hi)
        ref = 255.*y-.5*(h-(255.*q+255.*e))[:,2:3]
        for i in range(len(q)):
            g = np.arange(a[i,1],b[i,1]+1)
            k = np.clip(g[:,None]+h[i]-h[i,1],a[i],b[i])
            loss = np.square(s.cell.opp(k)-desired[i]).sum(-1)
            rgb = np.square(k-ref[i]).sum(-1)
            j = np.lexsort((g,rgb,loss))[0]
            np.testing.assert_array_equal(s.cell.encode(z[i]),k[j])

    def test_counts(self):
        h = np.zeros((4,2,3),int)
        h[0,1] = [0,0,1]
        h[1,1] = [-1,0,0]
        k = h.copy()
        k[:,1] += np.array([1,-1,2,-2])[:,None]
        split = s.split(h,k,k/255.,np.ones(4,bool))
        self.assertEqual((split["mixed"],split["pure"],split["other"]),(2,2,0))
        self.assertEqual(split["by_channel"],[1,0,1])
        self.assertEqual(split["negative"],[1,1])

    def test_training(self):
        doc = s.read("sprigphase")
        s.verify(doc)
        for key,row in doc["training"].items():
            a = np.array(list(row["measures"].values()))
            self.assertEqual(a.shape,(7,3,4))
            v = (a-doc["ref"])*[1.,-1.,-1.,1.]
            u = (np.sqrt((a**2).mean(1))[:,:3]-doc["goals"])*[1.,-1.,-1.]
            self.assertEqual(row["passed"],bool((v<0.).all() and (u<0.).all()))
            self.assertEqual(row["failed"],np.argwhere(np.column_stack((v.reshape(7,12),u))>=0.).tolist())
        self.assertEqual(doc["training"]["common"]["measures"]["raw"],
                         doc["training"]["phase"]["measures"]["raw"])
        self.assertEqual([len(z["failed"]) for z in doc["training"].values()],[0,49,6])
        self.assertEqual(doc["training"]["phase"]["failed"],[[i,j] for i in (5,6) for j in (3,7,11)])

    def test_motion(self):
        doc = s.read("sprigphase")["motion"]
        self.assertEqual(doc["bank"],s.bank.PIN)
        z = doc["results"]["P"]
        self.assertEqual(z["rgb"]["over"],[388,156,125])
        self.assertEqual(z["rgb"]["same_colour"],[31,0,53])
        self.assertEqual(z["split"]["by_channel"],[10,13,334])
        self.assertEqual(z["split"]["matched"],388)
        self.assertEqual(z["split"]["outside_nearest"],0)
        for row in doc["results"].values():
            self.assertEqual(row["colour"]["over"],[0,0,0])


if __name__=="__main__":
    unittest.main()
