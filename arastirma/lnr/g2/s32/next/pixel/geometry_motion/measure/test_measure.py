import unittest
import numpy as np
from measure import fault

class Sign(unittest.TestCase):
    def test_target_and_sign(self):
        v=np.array([[1.,0.,0.],[1.,0.,0.],[0.,0.,0.]])
        y=np.array([[.3,.1,0],[.1,.1,0],[.8,0,0]])
        t=np.array([[.2,.1,0]]*3)
        d=fault.residual(y,0,t,0,v)
        self.assertEqual(d['n'],3)
        self.assertEqual(d['defined'],2)
        self.assertAlmostEqual(d['forward'],.05)
        self.assertAlmostEqual(d['reverse'],.05)
        self.assertAlmostEqual(d['absolute'],(.1+.1+.6+.1)/9.)
        self.assertIsNone(fault.residual(y,0,t,0,v*0)['forward'])

class Projection(unittest.TestCase):
    def test_light_camera_and_twin(self):
        from measure.inputs import geometry
        n,h,w=3,3,7
        d=dict(camera=np.array([[.1,0,0],[0,0,0],[0,0,0]]),cut=np.array([False,False,True]),
               depth=np.full((n,h,w),115.),depth0=np.full((n,h,w),118.),
               mv=np.zeros((n,h,w,2)),mv0=np.zeros((n,h,w,2)),hud=np.zeros((n,h,w),bool))
        d["mv"][1,...,0]=-1.25
        d["hud"][1,2,3]=True
        z,v,prev,expected=geometry(d)
        self.assertTrue(np.isnan(v[[0,2]]).all())
        self.assertTrue(np.isnan(v[1,:,0]).all())
        self.assertTrue(np.isnan(z[1,2,3]))
        self.assertTrue(np.isnan(prev[[0,2]]).all())
        self.assertEqual(prev[1,1,3],115.)
        self.assertAlmostEqual(expected[1,1,3],120-(5-1.25*np.sin(.1))/np.cos(.1),places=4)
        z,v,prev,expected=geometry(d,twin=True,camera=True)
        self.assertEqual(z[1,1,3],118)
        self.assertAlmostEqual(v[1,1,3,0],-2*np.sin(.1),places=5)
        self.assertAlmostEqual(expected[1,1,3],120-2*np.cos(.1),places=4)
        self.assertFalse(d["cut"][0])

    def test_ray_valid_zero_and_analytic_motion(self):
        from measure.inputs import geometry
        d=dict(pose=np.array([[1,0,1],[1,0,0]]),depth=np.ones((2,1,5)),
               mv=np.zeros((2,1,5,2)),hud=np.zeros((2,1,5),bool),cut=np.array([True,False]))
        self.assertTrue(np.all(geometry(d)[1][1]==0))
        self.assertTrue(np.all(geometry(d,camera=True)[1][1,:,1:,0]==-1))
        self.assertTrue(np.isnan(geometry(d,camera=True)[1][1,:,0]).all())

class Diagnostics(unittest.TestCase):
    def test_card_flow(self):
        from measure.motion import inputs,t
        d=t.episode(5)
        depth,v,p,z=inputs(d)
        bg,cam,prev,e=inputs(d,True)
        self.assertTrue(np.isnan(v[0]).all() and np.isnan(cam[0]).all())
        self.assertTrue(np.allclose(bg,.8))
        self.assertTrue(np.nanmax(abs(v-cam))>1)
        self.assertLess(np.nanmax(abs(prev[2:]-.8)),1e-6)
        keep=(d["id"]!=7) & np.isfinite(v).all(-1) & np.isfinite(cam).all(-1)
        self.assertTrue(np.array_equal(v[keep],cam[keep]))

    def test_filter_missing_motion_and_silhouette(self):
        from measure.baseline import spatial
        x=np.zeros((1,3,5,3),"f")
        x[:,:,2:]=1.
        d=np.where(x[...,0]>0.,1.,2.).astype("f")
        v=np.zeros((*d.shape,2),"f")
        self.assertTrue(np.allclose(spatial(x,d,v),x))
        self.assertFalse(np.array_equal(spatial(x,d*0+1,v),x))
        v[:,:,2:,0]=-.5
        self.assertTrue(np.allclose(spatial(x,d*0+1,v),x))
        self.assertTrue(np.array_equal(spatial(x,d*0+1,v*np.nan),x))

    def test_incomplete_review(self):
        from measure import regress
        with self.assertRaises(ValueError):
            regress.checks({"missing":{}},"ray2",0.)
        from measure.borders import summarize
        with self.assertRaises(ValueError):
            summarize("srgb8",{}, {}, {})

    def test_dark_registration(self):
        from measure.motion import inputs,exposure
        for mode in ("fp32","srgb8"):
            d=exposure.case(.0625,mode,False)
            i=exposure.case(.0625,mode,True)
            self.assertTrue(np.array_equal(d["x0"],i["x0"]))
            for a,b in zip(inputs(d,True),inputs(i,True)):
                self.assertTrue(np.array_equal(a,b,equal_nan=True))

    def test_disjoint_taps_parity(self):
        from measure import context
        from measure.inputs import geometry
        import gmnet
        x=np.random.default_rng(91).uniform(0.,1.,(2,9,17,3)).astype("f")
        d=dict(x=x,depth=np.ones((2,9,17),"f"),mv=np.zeros((2,9,17,2),"f"),
               cut=np.array([True,False]),pose=np.tile([1,0,0],(2,1)),hud=np.zeros((2,9,17),bool))
        at=np.where(d["depth"]>0)
        f=dict(context.gather(d,False,at))
        self.assertTrue(np.array_equal(f["original"],f["joint"]))
        self.assertTrue(np.allclose(f["original"],gmnet.features(x).numpy()[at],atol=5e-5))
        x[1,0,0]=.75
        self.assertTrue(np.isnan(geometry(d)[1][0]).all())

    def test_control_archive(self):
        from measure import baseline
        from pathlib import Path
        p=Path(__file__).parent
        r=baseline.base.load(p/"plain.json.gz")
        self.assertEqual(set(r["sets"]),{"ray2_fp32","light32_fp32","ray2_srgb8","light32_srgb8"})
        self.assertTrue(all(len(v["rows"])==8 for v in r["sets"].values()))
        self.assertEqual(r["training"]["parameters"],1823)
        model=baseline.load(p/"plain.f32",r["training"])
        self.assertEqual(sum(a.numel() for a in model.parameters()),1823)

class Openings(unittest.TestCase):
    def test_prev_camera_and_subpixel_vote(self):
        from measure.disocclusion import hypothesis
        d=np.full((1,5,7),6.,"f")
        v=np.zeros((*d.shape,2),"f")
        v[...,0]=.25
        expected=d*0+8.
        old=expected.copy()
        old[...,4]=2.
        seen={k:(score,observed) for k,score,observed in hypothesis((d,v,old,expected))}
        self.assertEqual(len(seen),80)
        binary,support=seen["0.0075-0-0.5"]
        self.assertTrue(binary[...,4].all())
        self.assertFalse(binary[...,3].any())
        self.assertFalse(binary[...,0].any())
        self.assertFalse(support[...,-1].any())

    def test_zero_positives_not_success(self):
        from measure.disocclusion import combine
        counts=dict(tp=0,tn=1000,fp=0,fn=8,observable=1008,support=1008)
        result=combine([dict(groups=dict(all=counts))],"all")
        self.assertIsNone(result["rates"]["precision"])
        self.assertFalse(result["passed"])

    def test_opening_input_causality(self):
        from measure.learn_visibility import features
        d=np.full((4,12,15),8.,"f")
        v=np.zeros((*d.shape,2),"f")
        p=d.copy()
        z=d.copy()
        p[...,5:7]=1.
        p[0]=v[0]=z[0]=np.nan
        x,rows,support=features((d,v,p,z))
        self.assertFalse(support[0].any())
        self.assertTrue(np.array_equal(x[:,2],np.ones(len(x))))
        self.assertTrue(np.isfinite(x).all())
        self.assertTrue(np.all((rows[-1]>=5)&(rows[-1]<7)))
        v[3,...,1]=3.
        y,later,_=features((d,v,p,z))
        self.assertTrue(np.array_equal(x[rows[0]<3],y[later[0]<3]))

    def test_reference_alignment(self):
        from pathlib import Path
        from benefit import base
        p=Path(__file__).parent
        fixed=base.load(p/"disocclusion.json.gz")
        import json
        direct=json.loads((p.parent/"experiments"/"visibility.json").read_bytes())["summary"]
        for kind in ("ray","light","field"):
            a=fixed["summary"][kind]["0.0075-0-0.5"]
            for group,ref in direct[kind]["direct"].items():
                self.assertEqual(ref,a[group])

    def test_matching_budget_and_banks(self):
        from pathlib import Path
        from benefit import base
        p=Path(__file__).parent
        candidate=base.load(p.parent/"experiments"/"D16.json.gz")
        replay=base.load(p/"open.json.gz")
        self.assertEqual(candidate["model"],replay["model"])
        for name,steps in (("plain",candidate["recipe"]["args"]["steps"]),("plain1200",1200)):
            control=base.load(p/(name+".json.gz"))
            self.assertEqual(control["files"],replay["files"])
            metadata=control["training"]
            self.assertEqual(metadata["config"]["steps"],steps)
            self.assertEqual(metadata["config"]["seed"],candidate["recipe"]["args"]["seed"])
            for split in ("train","dev"):
                self.assertEqual(candidate["recipe"][split],metadata[split])

    def test_learned_denominators(self):
        from pathlib import Path
        from benefit import base
        from measure import learn_visibility as a
        p=Path(__file__).parent
        fixed=base.load(p/"disocclusion.json.gz")
        new=base.load(p/"learn-visibility.json.gz")
        self.assertTrue(new["dev_only"])
        self.assertEqual(new["source"]["learn_visibility.py"],a.sha(a.__file__))
        for spec in new["models"].values():
            self.assertEqual(a.gmbank.digest(np.asarray(spec["weights"],"<f4").tobytes()),spec["sha"])
        for domain,families in new["rows"].items():
            for name,entry in families.items():
                self.assertNotIn(domain+"/"+name,new["train"])
                self.assertEqual(entry["direct"]["groups"]["all"],
                                 fixed["rows"][domain][name]["0.0075-0-0.5"]["groups"]["all"])
                for group,b in entry["direct"]["groups"].items():
                    for model in new["models"]:
                        c=entry[model]["groups"][group]
                        self.assertEqual(c["support"],b["support"])
                        self.assertEqual(c["observable"],b["observable"])
                        self.assertEqual(c["tp"]+c["fn"],b["tp"]+b["fn"])
                        self.assertEqual(c["tn"]+c["fp"],b["tn"]+b["fp"])
