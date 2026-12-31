import copy
import unittest

from shape_diff import compare, FAMILIES, ORIGINAL


def example():
    record = dict(model=ORIGINAL,script="synthetic",dependencies={},families={})
    for name in FAMILIES:
        d = {}
        for distance in ("near","far"):
            row = dict(edge_n=200,lines=100,position=dict(n=180,mean=.2),
                       width=dict(n=86,mean=.3),lost=20,extra=1,doubled=1,vanished=10)
            d[distance] = dict(**row,screen=copy.deepcopy(row),sha256=name+distance)
        record["families"][name] = dict(scales=d)
    return record


class ShapePairs(unittest.TestCase):
    def test_identity_and_single_regression(self):
        base = example()
        candidate = copy.deepcopy(base)
        self.assertEqual(compare(base,candidate)["fp32"]["lost"]["ci"],[0.,0.])
        candidate["families"]["type"]["scales"]["near"]["lost"] += 4
        vals = compare(base,candidate)
        self.assertEqual(vals["fp32"]["lost"]["worst"],"type")
        self.assertEqual(vals["fp32"]["lost"]["min"],-.01)
        self.assertEqual(vals["srgb8"]["lost"]["mean"],0.)

    def test_missing_geometry_or_mismatch(self):
        base = example()
        changed = copy.deepcopy(base)
        one = changed["families"]["leaf"]["scales"]["near"]
        one["position"]["n"] = 0
        self.assertEqual(compare(base,changed)["fp32"]["position"]["n"],7)
        one["sha256"] = "unpaired"
        with self.assertRaises(ValueError):
            compare(base,changed)
        with self.assertRaises(ValueError):
            compare(base,dict(base,script="different"))
