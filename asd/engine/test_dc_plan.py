"""Inert binary layout and scope checks; no network or native compilation."""
from hashlib import sha256
from itertools import permutations
from struct import pack, unpack_from
import unittest

import dc_plan as dc


def container(tag, token):
    body = pack('<II',token,2)
    return b'DXBC'+bytes(16)+pack('<IIII4sI',1,52,1,36,tag,len(body))+body


def desc(row):
    p = 0
    for _ in range(3):
        tag,size = unpack_from('<cI',row,p)
        assert tag == b'B'
        p += 5+size
    assert row[p:p+5] == pack('<cI',b'G',len(row)-p-5)
    return row[p+5:]


class DirectCraftTests(unittest.TestCase):
    def setUp(self):
        self.blobs = [container(b'RTS0',1),container(b'SHEX',0x10050),
                      container(b'SHDR',0x10050),container(b'SHEX',0x50)]
        self.pins = tuple(sha256(b).digest() for b in self.blobs)

    def plan(self, blobs, wire=False):
        return dc.plan(self.pins,dc.BUILD,blobs,wire)

    def test_same_shader_distinct_states(self):
        solid = self.plan(self.blobs)
        wire = self.plan(self.blobs,True)
        self.assertEqual(len(set(solid+wire)),7)
        self.assertEqual(set(solid)&set(wire),{solid[0]})
        for order in permutations(self.blobs):
            self.assertEqual(self.plan(order),solid)
            self.assertEqual(self.plan(order,True),wire)
        for i,row in enumerate(solid+wire):
            data = desc(row)
            fields = lambda offset,n:unpack_from('<%dI'%n,data,offset)
            kind = i%4
            self.assertEqual(fields(548,1),(2 if kind==3 else 6,))
            self.assertEqual(fields(448,3),(0xffffffff,2 if i>4 else 3,1))
            self.assertEqual(fields(496,3),((1,0,4),(0,0,2),(1,1,2),(1,1,2))[kind])
            self.assertEqual(fields(128,9),(1,0,5,6,1,2,6,1,0) if kind==1 else (0,)*9)
            self.assertEqual(data[164],15)
            self.assertEqual(fields(-64,16),(0,2 if kind==0 else 3,1,28,*([0]*7),40,1,0,0,0))

    def test_missing_wrong_root_stage_and_mixed_versions(self):
        for i in range(4):
            for candidate in (self.blobs[:i]+self.blobs[i+1:],
                              self.blobs[:i]+[self.blobs[i]+b'X']+self.blobs[i+1:],
                              self.blobs[:i]+[self.blobs[(i+1)%4]]+self.blobs[i+1:]):
                with self.assertRaises(ValueError):
                    self.plan(candidate)
        for inval in [1,0,None,'false']:
            with self.assertRaises(ValueError):
                self.plan(self.blobs,inval)
        with self.assertRaises(ValueError):
            dc.plan(self.pins,bytes(32),self.blobs,False)
        with self.assertRaises(ValueError):
            dc.plan(self.pins[::-1],dc.BUILD,self.blobs,False)

    def test_truncation_and_wrong_batch(self):
        items=self.plan(self.blobs)
        data=pack('<I',len(items))+b''.join(pack('<I',len(x))+x for x in items)
        self.assertEqual(dc.unpack(data,4),items)
        for i in range(len(data)):
            with self.assertRaises(ValueError):
                dc.unpack(data[:i],4)
        for bad in (data+b'X',pack('<I',5)+data[4:],data[:4]+bytes(4)+data[8:]):
            with self.assertRaises(ValueError):
                dc.unpack(bad,4)

    def test_group_ordinals_belong_to_each_compilation(self):
        solid = self.plan(self.blobs)
        extra = self.plan(self.blobs,True)[1:]
        full = solid+extra
        lookup = dict(zip(full, (b'L',b'U',b'F',b'P',b'U',b'F',b'P')))
        def refs(seq):
            return [(f'P{i}'.encode(),1,lookup[row]) for i,row in enumerate(seq)]
        first = dc.links(full,refs(full))
        other = full[::-1]
        self.assertEqual(first,dc.links(other,refs(other)[::-1]))
        self.assertEqual(first,dc.links(solid,refs(solid))|dc.links(extra,refs(extra)))
        self.assertNotEqual(first,dc.links(other,refs(full)))
        for bad in [refs(full)[:-1],refs(full)+refs(full)[:1],
                    [(b'P0',2,b'L')]+refs(full)[1:],refs(full)[:1]*7]:
            with self.assertRaises(ValueError):
                dc.links(full,bad)
