"""Offline fixtures only. Neither public captures nor a driver are needed."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from struct import pack_into
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ue_order import capture
import rogue_pair as rp
import ue_index


def sample(entries, shared=True):
    blob = bytearray(capture(entries, shared=shared))
    pack_into('<IIB', blob, 8, 25, 28051148, 49)
    ids = {n.to_bytes(4,'little')+bytes(16) for *_,n in entries} | {b'P'*20}
    return bytes(blob), ids


class PairedAudit(unittest.TestCase):
    def test_identity_excludes_history_requires_key_kind_and_full_body(self):
        entries = [(9, 1, 0, 10, 7, 2)]
        blob, ids = sample(entries)
        row, = rp.parse(blob, ids)
        same, = rp.parse(*sample([(9, 1, 4, 8, 1, 2)], False))
        self.assertEqual(same.identity, row.identity)
        altered = bytearray(blob)
        altered[ue_index._HEADER.unpack_from(blob)[5]-1] ^= 1
        other, = rp.parse(bytes(altered), ids)
        for bad in (other, replace(row, key=8), replace(row, kind='compute')):
            self.assertNotEqual(row.identity, bad.identity)
        self.assertEqual(row.ids, frozenset(ids))
        with self.assertRaises(ue_index.UnsupportedLayout):
            ue_index.rank(blob, {}, 0)

    def test_reject_unknown_incomplete_and_mismatched(self):
        blob, ids = sample([(6, 1, 2, 3, 2, 2)])
        for damaged in (blob[:-1], blob[:8]+bytes(4)+blob[12:],
                        blob[:16]+b'X'+blob[17:]):
            with self.assertRaises(ValueError):
                rp.parse(damaged, ids)
        with self.assertRaises(ValueError):
            rp.parse(blob, {b'P'*20})
        with self.assertRaises(ValueError):
            rp.parse(*sample([(1,0,-1,-1,0,1)]))

    def test_only_training_data_sets_priority(self):
        train = rp.parse(*sample([(3,1,0,5,7,3),(2,1,0,4,2,2),(1,1,3,7,10,1)]))
        for mode, keys in [('first',[2,3,1]),('binds',[1,3,2]),('first_binds',[3,2,1])]:
            self.assertEqual([r.key for r in rp.order(train,mode)], keys)
        new = rp.parse(*sample([(3,1,1,5,1,3),(2,1,0,4,9000,2),(1,1,2,7,50,4)]))
        result = rp.compare(train,new,'graphics',300,(1,2,3))
        self.assertEqual(result['hits']['first_binds'],[1,2,2])
        self.assertEqual(result['hits']['binds'],[0,1,2])
        self.assertEqual(result['same_window'],2)
        self.assertEqual(result['post_zero'],[1,2,0])
        self.assertEqual(rp.compare(train,new,'graphics',0,(1,))['hits']['first_binds'],[0])

    def test_reject_substitution_before_parsing(self):
        pin = 3, sha256(b'abc').hexdigest(), 'unused'
        self.assertEqual(rp.checked(pin, b'abc'), b'abc')
        for wrong in (b'abd',b'abcx',b'ab'):
            with self.assertRaises(ValueError):
                rp.checked(pin,wrong)
