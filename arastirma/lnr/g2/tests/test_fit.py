import tempfile, unittest
from pathlib import Path
import torch,numpy as np
import fit2
class Fit(unittest.TestCase):
    def test_resume(self):
        torch.set_num_threads(1)
        rng=np.random.default_rng(7)
        x=rng.random((6,26,26,3),dtype='f')
        a=np.ones(x.shape[:-1],bool)
        data=[(x,.87*x,a,~a)]
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            f=lambda name,**kw:fit2.train(data,data,'s8',391,root/name,'test',steps=6,**kw)
            f('partial',stop=3)
            row=f('partial',resume=True)
            self.assertEqual(f('direct')['best'],row['best'])
            self.assertNotEqual(row['initial'],row['best'])
    def test_controls(self):
        for kind,n in [('pixel',243),('refit',315),('local',279),('center',315)]:
            model=fit2.make(kind)
            self.assertEqual(sum(p.numel() for p in model.parameters()),n)
            self.assertEqual(tuple(model(torch.rand(1,3,9,13)).shape),(1,3,9,13))
