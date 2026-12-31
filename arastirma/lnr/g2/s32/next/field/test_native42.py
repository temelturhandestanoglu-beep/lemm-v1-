"""No private captures, native assets or CPU executable needed to test this report."""
from pathlib import Path
import gzip
import json
import unittest
import numpy as np
import torch
if __package__:
    from . import native42_report as report
else:
    import native42_report as report
m=report.m


class Native42Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        with gzip.open(Path(__file__).with_name("native42.json.gz")) as f:
            cls.data=json.load(f)

    def test_numerical_record(self):
        data=self.data
        self.assertFalse(data["acceptance"])
        self.assertEqual(data["setup"]["model"],m.PIN)
        self.assertEqual(data["setup"]["script"],report.sha(m.__file__))
        self.assertEqual(data["report"],report.sha(report.__file__))
        self.assertEqual(len(data["frames"]),16)
        self.assertEqual(len({v["sha"]["x"] for v in data["frames"]}),16)
        for w in m.W:
            rows=[v for v in data["frames"] if v["width"]==w]
            self.assertEqual(len(rows),8)
            for i,row in enumerate(rows):
                report.verify(row,i,w)
            for key,is_sample in [("full",False),("sample",True)]:
                self.assertEqual(report.summarize(rows,is_sample),data["summary"][str(w)][key])

    def test_altered_identity(self):
        row=self.data["frames"][0]
        with self.assertRaises(ValueError):
            report.verify(dict(row,sha=dict(row["sha"],x="0"*64)),0,1920)
        with self.assertRaises(ValueError):
            report.verify(dict(row,paired=dict(row["paired"],all=1.)),0,1920)

    def test_local_controls(self):
        x=np.random.default_rng(391).random((20,30,3),dtype="f")
        yy,xx=np.array([2,9,17]),np.array([2,16,27])
        for name in ("s32","g32"):
            net=m.spatial.decode(m.identity.candidate(name)[1].read_bytes())
            full=m.spatial.predict(net,x[None])[0,yy,xx]
            local=m.spatial.predict(net,m.patches(x,yy,xx))[:,2,2]
            np.testing.assert_allclose(full,local,atol=1e-6,rtol=0)
        with self.assertRaises(ValueError):m.patches(x,yy*0,xx)

    def test_balance(self):
        keys=np.repeat(np.arange(7),[640,64,64,64,64,64,64])
        a=np.repeat((keys>0).astype("f")[:,None],3,axis=1)
        scores=m.scores(a,a*0,keys)
        self.assertAlmostEqual(scores["all"],.375)
        self.assertEqual(scores["balanced"],1.)
        with self.assertRaises(ValueError):m.scores(a[1:],a[1:]*0,keys[1:]*0)


if __name__=="__main__":unittest.main()
