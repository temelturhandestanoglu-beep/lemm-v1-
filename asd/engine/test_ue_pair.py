"""Synthetic metadata only. No network, fixture downloads or shader code."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from struct import pack, pack_into
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import ue_pair as audit
import ue_inputs as ue
from test_ue_index import fixture


def prefix(indices=(0,1,1), stage=5, preload=3, second=1):
    tables = (
        [(b'A'*20,), (b'B'*20,)], [(b'a'*20,), (b'b'*20,)],
        [(0,1,0,1), (second,1,1,1)], [(0,3,5,stage), (3,2,2,0)],
        [(0,preload), (3,2)], [(i,) for i in indices])
    return pack('<I',2)+b''.join(pack('<i',len(rows))+b''.join(fmt.pack(*row) for row in rows)
                                  for fmt,rows in zip(ue.FORMATS,tables))


class Pair(unittest.TestCase):
    def test_compute_identity_and_counter_controls(self):
        blob,_,start = fixture(rows=((0,0,0,0,0),)*4)
        data = bytearray(blob)
        pack_into('<IB',data,12,22284,0)
        for i in range(4):
            pos = start+114*i+76
            data[pos:pos+20] = bytes([50-i])*20
        self.assertEqual(len(audit.cache(bytes(data),0)),4)
        with self.assertRaises(ValueError):
            audit.cache(bytes(data),49)
        data[start+60] = 1
        with self.assertRaises(ValueError):
            audit.cache(bytes(data),0)
        data[start+60] = 0
        data[53] ^= 1
        with self.assertRaises(ValueError):
            audit.cache(bytes(data),0)

    def test_physical_order_and_overlap(self):
        data = bytearray(prefix())
        # Both code and preloads point to physical ranges in reverse order.
        at = 4+4*4+2*(20+20+16)
        for pos,value in ((at,2),(at+17,0),(at+38,2),(at+54,0)):
            pack_into('<Q',data,pos,value)
        self.assertEqual(audit.inspect(bytes(data),len(data)+5,{b'a'*20})[1],((0,0,2,3,5),))
        pack_into('<Q',data,at+17,1)
        with self.assertRaises(ValueError):
            audit.inspect(bytes(data),len(data)+5,{b'a'*20})

    def test_active_indices_only_and_strict_reader_still_blocks(self):
        data = prefix()
        size = len(data)+5
        with self.assertRaisesRegex(ValueError,'unused-indices'):
            ue._library(ue.Reader(BytesIO(data),size,ue.Budget()),{})
        expected = ((0,0,0,3,5),)
        self.assertEqual(audit.inspect(data,size,{b'a'*20}), ((2,2,2,3),expected))
        self.assertEqual(audit.inspect(data,size,{b'x'*20})[1], ())

    def test_stage_map_and_preload_required(self):
        for kwargs in (dict(stage=0),dict(preload=2),dict(second=0),dict(indices=(0,1,0)),
                       dict(indices=(0,0,1)),dict(indices=(0,1,2)),dict(indices=(0,1,1,1))):
            data = prefix(**kwargs)
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                audit.inspect(data,len(data)+5,{b'a'*20})

    def test_bounds(self):
        data = prefix()
        for bad in (data[:3],data[:-1],data+b'x',data[:4]+pack('<I',2**31)+data[8:]):
            with self.assertRaises(ValueError):
                audit.inspect(bad,len(data)+5,{b'a'*20})

    def test_hash_covers_unparsed_suffix_and_gate_precedes_parse(self):
        data = b'header-payload'
        with TemporaryDirectory() as name:
            path = Path(name)/'fixture'
            path.write_bytes(data)
            pin = (len(data),6,sha256(data).hexdigest())
            self.assertEqual(audit.verified(path,pin),b'header')
            for bad in (data[:-1],data+b'x',data[:-1]+b'X'):
                path.write_bytes(bad)
                with patch.dict(audit.PINS,{'fixture':pin},clear=True), \
                     patch.object(audit,'cache') as parser, self.assertRaises(ValueError):
                    audit.run(path.parent)
                parser.assert_not_called()
