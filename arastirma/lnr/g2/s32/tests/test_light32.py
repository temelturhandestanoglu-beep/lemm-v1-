import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import light32 as l


class Light32(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=l.recipes("train")[0]
        cls.d=l.render(cls.spec,repeat=True)

    def test_generation_and_corruption(self):
        d=self.d
        self.assertTrue(l.registration(d))
        self.assertEqual(d["x"].shape,(24,64,96,3))
        self.assertLessEqual(d["repeat_max"],1e-6)
        for key in ("x","t","x0","t0"):
            bad=d[key].copy()
            bad[0,0,0,0]=np.nan
            with self.assertRaises(ValueError):
                l.registration({**d,key:bad})
        with self.assertRaises(ValueError):
            l.registration(dict(d,changed=~d["changed"]))
        with self.assertRaises(ValueError):
            l.registration(dict(d,repeat_max=2e-6))
        with self.assertRaises(ValueError):
            l.registration(dict(d,time=d["time"]+.1))

    def test_separate_families_and_materials(self):
        # Never render or read held-out data in a unit test.
        train,dev=l.recipes("train"),l.recipes("dev")
        self.assertEqual(len(set(s["seed"] for s in train+dev)),24)
        self.assertEqual(len(set(s["family"] for s in train+dev)),16)
        for k in range(1,7):
            self.assertGreaterEqual(np.count_nonzero(self.d["material"]==k),64)

    def test_motion_and_age(self):
        d=self.d
        self.assertTrue((d["age"][d["cut"]]==0).all())
        self.assertGreater((d["age"]==1).sum(),64)
        self.assertGreater((d["age"]>=7).sum(),64)
        for k in range(1,l.F):
            j,i=np.where(d["age"][k]>0)
            pu,pv=np.rint(d["mv"][k,j,i]).astype(int).T
            before=d["age"][k-1,j+pv,i+pu]
            reveal=d["age"][k,j,i]==1
            self.assertTrue((d["id"][k-1,j+pv,i+pu][reveal]==1).all())
            np.testing.assert_array_equal(before[~reveal]+1,d["age"][k,j,i][~reveal])
            np.testing.assert_array_equal(d["x"][k-1,j+pv,i+pu][reveal],d["old"][k,j,i][reveal])

    def test_component_control_and_neutral(self):
        a=l.trace(self.spec,0,0)
        np.testing.assert_array_equal(a[...,:3],a[...,3:6])
        b=l.components(self.spec)
        for key in l.NAMES:
            self.assertGreater(np.max(abs(b["x"]-b[key])),1e-6)
        self.assertEqual(l.neutral().shape,(7,l.H,l.W,3))

    def test_modified_scene_wrong_split(self):
        root=Path(".work")
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            folder=Path(tmp)
            rows=[]
            for spec in l.recipes("dev"):
                path=folder/(spec["asset"]+".npz")
                path.write_bytes(b"hash fixture")
                rows.append(dict(**spec,sha256=l.sha(path),repeat_max=0))
            (folder/"manifest.json").write_text(json.dumps(
                dict(split="dev",scenes=rows,source=l.source())))
            with self.assertRaises(ValueError):
                l.verify("train",folder)
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                l.verify("dev",folder)
