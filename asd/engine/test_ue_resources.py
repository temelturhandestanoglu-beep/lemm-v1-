"""Synthetic, non-executable DXBC envelopes. Never load a decoder in tests."""
from struct import pack
import unittest

import ue_resources as ur


def psv(*rows, stage=1, stride=24):
    header = pack('<I', 52) + bytes(24) + bytes([stage]) + bytes(27) + pack('<I', len(rows))
    if not rows:
        return header
    return header + pack('<I', stride) + b''.join(pack('<6I', *row) for row in rows)


def wrapped(table=None, counts=bytes(5), legacy=False):
    if legacy:
        parts = [(b'SHEX',pack('<II',0x10050,2))]
    else:
        parts = [(b'DXIL',pack('<II4sIII',0x10066,7,b'DXIL',0,16,4)+b'BC\xc0\xde')]
    if table is not None:
        parts.append((b'PSV0',table))
    offsets, data = b'', b''
    size = 32+4*len(parts)
    for tag, value in parts:
        offsets += pack('<I',size+len(data))
        data += pack('<4sI',tag,len(value))+value
    dxbc = b'DXBC'+bytes(16)+pack('<III',1,size+len(data),len(parts))+offsets+data
    fields = b'' if counts is None else b'p'+pack('<I',len(counts))+counts
    return bytes(28)+dxbc+fields+pack('<I',len(fields)+4)


CB = (2,3,0,0,13,0)
SAMPLER = (1,1000,3,3,14,0)
TEXTURE = (3,0,1,4,2,0)


class ResourceTests(unittest.TestCase):
    def test_counts_do_not_cover_other_spaces(self):
        record = ur.inspect(wrapped(psv(CB,SAMPLER,TEXTURE),bytes([1,0,5,0,0])),0)
        self.assertEqual(record.packed,bytes([1,0,5,0,0]))
        self.assertEqual(ur.high_water(record.bindings),(0,5,0,0))
        candidate = (ur.Range('all','t',0,0,4), ur.Range('ps','b',3,0,0),
                     ur.Range('all','s',0,3,3))
        self.assertEqual(ur.uncovered(record,candidate),record.bindings[:2])
        candidate += (ur.Range('vs','b',3,0,0),ur.Range('all','s',1000,3,3))
        self.assertEqual(ur.uncovered(record,candidate),())

    def test_whole_range_visibility_and_type(self):
        record = ur.inspect(wrapped(psv(TEXTURE),bytes([0,0,5,0,0])),0)
        short = (ur.Range('all','t',0,1,3),ur.Range('vs','t',0,4,4),ur.Range('vs','u',0,1,4))
        self.assertEqual(ur.uncovered(record,short),record.bindings)
        for invalid in (ur.Range('ps','b',0,2,1),ur.Range('vs','x',0,0,1),
                        ur.Range('cs','s',0,0,1),ur.Range('all','b',True,0,1)):
            with self.assertRaises(ValueError):
                ur.uncovered(record,(invalid,))

    def test_same_registers_may_differ_in_resource_kind(self):
        packed = bytes([0,0,5,0,0])
        a = ur.inspect(wrapped(psv(TEXTURE),packed),0)
        b = ur.inspect(wrapped(psv((3,0,1,4,4,0)),packed),0)
        c = ur.inspect(wrapped(psv(TEXTURE,CB),packed),0)
        stats = ur.summary([a,b])
        self.assertEqual(stats['groups_multiple_psv_layouts'],1)
        self.assertEqual(stats['groups_multiple_register_layouts'],0)
        stats = ur.summary([a,b,c,c])
        self.assertEqual(stats['groups_multiple_register_layouts'],1)
        self.assertEqual(stats['space0_only_rejected'],2)
        self.assertEqual(stats['distinct_vs_ps_rejected'],1)

    def test_unknown_distinct_from_declared_empty(self):
        for legacy in (True,False):
            record = ur.inspect(wrapped(legacy=legacy),0)
            self.assertIsNone(ur.uncovered(record,()))
        self.assertEqual(ur.uncovered(ur.inspect(wrapped(psv()),0),()),())

    def test_untrusted_framing_and_conflicts(self):
        for table in (psv(CB)[:-1],psv(CB,stride=16),psv(CB,CB),psv(CB,stage=0),
                      psv((10,0,1,1,2,0)),psv((1,0,1,0,14,0)),psv((1,0,0,0xffffffff,14,0)),
                      psv((1,0,0,0,13,0)),psv(TEXTURE),psv(CB)[:56]+pack('<I',0xffffffff)):
            with self.subTest(table=table), self.assertRaises(ValueError):
                ur.inspect(wrapped(table),0)
        for counts in (None,b'',bytes(4),bytes(6)):
            with self.assertRaises(ValueError):
                ur.inspect(wrapped(psv(),counts),0)
