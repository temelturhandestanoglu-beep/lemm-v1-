from pathlib import Path
import sys
import unittest
import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from temporal import stage_probe as s


class Stage(unittest.TestCase):
    def test_equal_inputs(self):
        pair,areas=s.inputs("fp32")
        for mask in areas.values():
            np.testing.assert_array_equal(pair[:,0][mask],pair[:,1][mask])
        self.assertTrue(areas["reveal"].any())
        self.assertTrue(areas["far"].any())

    def test_missing_support(self):
        torch.set_num_threads(1)
        model=s.contextnet.Context(7).eval()
        result=s.inspect(model,lambda x:x.copy(),"fp32")
        self.assertEqual(result["forward_error"],0)
        for row in result["regions"].values():
            for field in row["by_family"].values():
                self.assertEqual([v is None for v in field],[n==0 for n in row["n"]])
        self.assertGreater(result["regions"]["reveal"]["peaks"]["neighborhood"],0)
        self.assertEqual(result["regions"]["far"]["peaks"]["neighborhood"],0)

    def test_wrong_output(self):
        model=s.contextnet.Context(7).eval()
        with self.assertRaises(ValueError):
            s.inspect(model,lambda x:x*.5,"fp32")
