from hashlib import sha256
from struct import pack
import unittest

import dc_plan as dc
from test_dc_plan import container
from dc_recover import restore


def pair(blobs):
    def enc(b):
        return pack('<I',len(b))+b
    return b''.join(enc(b) for b in blobs)


class Recovery(unittest.TestCase):
    def setUp(self):
        self.blobs = (container(b'RTS0',1),container(b'SHEX',0x10050),
                      container(b'SHDR',0x10050),container(b'SHEX',0x50))
        self.pins = tuple(sha256(b).digest() for b in self.blobs)
        root,vs,packed,ps=self.blobs
        self.a,self.b=pair((root,vs,ps)),pair((root,packed,ps))

    def test_reverse_and_expand(self):
        for stream in (self.a+self.b,self.b+self.a):
            blobs,all_states=restore(stream,self.pins,dc.BUILD)
            self.assertEqual(blobs,self.blobs)
            self.assertEqual(len(all_states),7)
            self.assertEqual(all_states[:4],dc.plan(self.pins,dc.BUILD,self.blobs,False))
            self.assertEqual(all_states[4:],dc.plan(self.pins,dc.BUILD,self.blobs,True)[1:])

    def test_malformed_or_missing(self):
        both=self.a+self.b
        for data in (b'',self.a,self.a*2,both[:-1],both+b'!',both+self.a,
                     pack('<I',0xffffffff)+both[4:],bytes(4)+both[4:]):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                restore(data,self.pins,dc.BUILD)

    def test_wrong_slot_mixed_roots_and_foreign_build(self):
        root,vs,packed,ps=self.blobs
        other=root[:5]+b'!'+root[6:]
        for second in ((vs,packed,ps),(root,ps,packed),(other,packed,ps),(root,packed,vs)):
            with self.subTest(second=second), self.assertRaises(ValueError):
                restore(self.a+pair(second),self.pins,dc.BUILD)
        with self.assertRaises(ValueError):
            restore(self.a+self.b,self.pins,bytes(32))
