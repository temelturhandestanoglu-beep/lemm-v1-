import tempfile
import unittest
from pathlib import Path

import numpy as np

import fit2
from rehearsal32 import Alternating,signatures
from rehearsal_eval32 import aggregate,paired,support


class Rehearsal32(unittest.TestCase):
    def test_alternating_domains_without_extra_draws(self):
        def sequence(n,k):
            x=np.full((24,n,n,3),k,dtype="f")
            a=np.zeros(x.shape[:-1],bool)
            return (x,x,a,a)
        new=[sequence(40,1.)]
        old=[sequence(28,0.)]
        mixed=Alternating(new,old)
        a,b=(np.random.default_rng(391) for _ in range(2))
        for _ in range(3):
            x=fit2.sample(mixed,a,False)[0]
            fit2.sample(new,b,False)
            np.testing.assert_array_equal(x[:,0,0,0].numpy(),[1.,0.,1.,0.])
            self.assertEqual(a.bit_generator.state,b.bit_generator.state)
        self.assertEqual(mixed.draws,12)
        with self.assertRaises(ValueError):
            Alternating(new,old*2)

    def test_wrong_split(self):
        Path(".work").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=".work") as folder:
            root=Path(folder)
            (root/"train").mkdir()
            (root/"train/manifest.json").write_text('{"split":"dev"}')
            with self.assertRaises(ValueError):
                signatures(root,root)

    def test_sufficient_paired_families(self):
        a={str(i):.1 for i in range(8)}
        b={k:.102 for k in a}
        self.assertTrue(paired(a,b,0.)["positive"])
        self.assertFalse(paired(b,a,0.)["protected"])
        self.assertFalse(paired(a,b,.003)["positive"])
        del b["0"]
        self.assertIsNone(paired(a,b,0.)["ci"])

    def test_drop_partial_family(self):
        groups={0:"one",1:"one",2:"two"}
        rows={k:{"m":dict(values={"mae":k},support={"mae":64})} for k in groups}
        self.assertEqual(aggregate(rows,groups,"m","mae"),{"one":.5,"two":2})
        rows[1]["m"]["support"]["mae"]=63
        self.assertEqual(aggregate(rows,groups,"m","mae"),{"two":2})
        self.assertEqual(support({"extra_clip_x_n":192},"extra_clip_x"),64)
