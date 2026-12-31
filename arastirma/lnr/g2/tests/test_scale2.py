import copy
import unittest
import numpy as np

import fit2
import scale2


class NativeScale(unittest.TestCase):
    def test_crops_follow_seed391(self):
        rng = np.random.default_rng(391)
        data = []
        for i in range(8):
            a = np.arange(3*32*36*3,dtype="f").reshape(3,32,36,3)+i*1e5
            data.append((a,a,a[...,0]>0,a[...,0]<0))
        plan,_ = scale2.plan(32,36,3)
        for row in plan:
            x = fit2.sample(data,rng,False)[0].numpy().transpose(0,2,3,1)
            for q,(i,f,j,k) in enumerate(row):
                np.testing.assert_array_equal(x[q],data[i][0][f,j:j+24,k:k+24])

    def test_rgb8_and_aligned_strips(self):
        rng = np.random.default_rng(391)
        img = rng.integers(0,256,(128,64,3),dtype="u1")
        a = scale2.linear(img,2)
        ref = scale2.floats(img).reshape(64,2,32,2,3).mean((1,3))
        np.testing.assert_array_equal(a,ref)
        def fn(x):
            n,h,w,c=x.shape
            low = x.reshape(n,h//4,4,w//4,4,c).mean((2,4)).repeat(4,1).repeat(4,2)
            y = np.pad(low,((0,0),(1,1),(0,0),(0,0)),mode="edge")
            return (y[:,2:]+y[:,:-2])*.5
        np.testing.assert_array_equal(scale2.roundtrip(fn,a,16),scale2.floats(scale2.codes(fn(a[None])[0])))
        p = np.pad(scale2.target._luma(a),1,mode="edge")
        expected = np.ptp(np.lib.stride_tricks.sliding_window_view(p,(3,3)),(-1,-2))>=.1
        np.testing.assert_array_equal(scale2.edges(a),expected)

    def test_metadata_and_rejection(self):
        frames = [dict(size=[1920,1080],valid=True,frame=i,tick=i+10,pixels=1920*1080,edge_n=80,
                       rgb8_max=dict(duplicate=0,unchanged=0,repeat=0,presented=0),
                       hashes={k:k+str(i) for k in "XTY"}) for i in range(3)]
        info = dict(level="dev",valid=True,model="F",resolution=[1920,1080],frames=frames,
                    sol="file",exit=0,errors=0,inputs=1,counts={"missed":0})
        self.assertEqual(scale2.checked(info,"dev","F")[0],"file")
        for change in (dict(valid=False),dict(level="other"),dict(model="other"),
                       dict(resolution=[320,180]),dict(exit=1)):
            with self.assertRaises(ValueError):
                scale2.checked(dict(info,**change),"dev","F")
        duplicate = copy.deepcopy(info)
        duplicate["frames"][1]["tick"] = duplicate["frames"][0]["tick"]
        with self.assertRaises(ValueError):
            scale2.checked(duplicate,"dev","F")

    def test_paired_direction(self):
        rows = [{"large":{"mae":.1,"texture":.1},"live":{"mae":.2,"texture":.2}}]*8
        row = scale2.summary(rows)["vs_large"]["live"]["mae"]
        self.assertAlmostEqual(row["gain"],.1)
        self.assertGreater(row["ci"][0],0)
        with self.assertRaises(ValueError):
            scale2.summary(rows[:7])
