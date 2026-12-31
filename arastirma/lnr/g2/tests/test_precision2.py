import unittest

import numpy as np

from precision2 import paired, transfer, verify_pair


class Precision(unittest.TestCase):
    def test_full_code_range(self):
        from game.proof import floats
        all_codes = np.arange(256,dtype="u1")
        linear = floats(all_codes)
        np.testing.assert_array_equal(transfer(linear),linear)
        endpoints = transfer(np.array([.000001,.99999],dtype="f"))
        np.testing.assert_array_equal(endpoints,[0.,1.])
        for x in [np.nan,np.inf,-1.,1.01]:
            with self.assertRaises(ValueError):
                transfer(np.array([x]))

    def test_pairing(self):
        keys = ("mae","clip","texture")
        def item(x):
            return dict.fromkeys(keys,x)
        data = {"L"+str(k):dict(a=item(k*.125),b=item(k*.125+.125)) for k in range(8)}
        stats = paired(data,"a","b")
        self.assertEqual(stats["clip"]["ci"],[-.125,-.125])
        self.assertEqual(stats["mae"]["n"],8)
        data["L2"]["a"]["mae"] = 0.
        change = paired(data,"a","b")
        self.assertEqual(change["mae"]["worst"],"L2")
        self.assertEqual(change["mae"]["min"],-.375)
        self.assertEqual(change["texture"],stats["texture"])
        data.pop("L2")
        with self.assertRaises(ValueError):
            paired(data,"a","b")

    def test_identity(self):
        x = np.arange(12,dtype="u1").reshape(2,2,3)
        self.assertEqual(verify_pair(x,x,lambda a:a)["changed"],0)
        self.assertEqual(verify_pair(x,x+1,lambda a:a)["changed"],12)
        with self.assertRaises(ValueError):
            verify_pair(x,x+2,lambda a:a)


if __name__ == "__main__":
    unittest.main()
