"""No native decoder or game assets in CI."""
from hashlib import sha256
import unittest

import ue_select
import cooked
from test_release_bind import envelope, sample


class BoundedSelection(unittest.TestCase):
    def test_map_count_and_decode_gate(self):
        pins,cache,entries,root=sample()
        for compressed in (True,False):
            raw,meta,decode=envelope(entries,compressed)
            expected=cooked.inspect(raw,meta,decode)[1]
            decode.reset_mock()
            partial=ue_select.subset(raw,meta,decode,2)
            self.assertEqual(partial,{k:expected[k] for k,_,_ in entries[:2]})
            self.assertEqual(decode.call_count,2 if compressed else 0)
            self.assertEqual(ue_select.subset(raw,meta,decode,4),expected)
            decode.reset_mock()
            for count in (0,5,True,1.0):
                with self.assertRaises(ValueError):
                    ue_select.subset(raw,meta,decode,count)
            with self.assertRaises(ValueError):
                ue_select.subset(raw,meta[:-1],decode,2)
            with self.assertRaises(ValueError):
                ue_select.subset(raw[:-1],meta,decode,2)
            decode.assert_not_called()
