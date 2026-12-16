"""Independently packed v28 records, no actual application, PSOs or shader data."""
import json
from pathlib import Path
from random import Random
from struct import pack, pack_into
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ue_index as index
import ue_fixture

GUID = b'unique-file-guid'
OTHER = b'foreign-file-id!'
ROWS = ((1, 60, 100, 1, 9), (0, 0, 0, 1, 2), (2, -1, -1, 0, -1),
        (1, 300, 300, 3, 1), (0, 1801, 1910, 1, 7), (2, 0, 0, 0, 0))


def fixture(shared=True, order=1, rows=ROWS, entry_guid=None):
    if entry_guid is None:
        entry_guid = bytes(16) if shared else GUID
    bodies, descriptors = bytearray(), []
    for i, (kind, first, last, created, binds) in enumerate(rows):
        size = {0:24, 1:393, 2:36}.get(kind, 24)
        location = 49+len(bodies)
        bodies.extend(pack('<I',kind)+bytes([47+i])*(size-4))
        refs = 2 if kind == 1 else 1
        reference = b'secret-shader-id-000'
        meta = pack('<IQQ', 1234567890+i, location, size)+entry_guid
        meta += pack('<qqQqI', first, last, created, binds, 1234567890+i)
        meta += pack('<i', refs)+reference*refs+pack('<QHq', 0xABC, 2, 123123123)
        descriptors.append(meta)
    toc = 49+len(bodies)
    data = pack('<QIIB16sQQ', 0x5049504543414348,28,281654,47,GUID,toc,123123120)
    data += bodies+pack('<QB',0x544F435354415232,shared)
    if shared:
        data += GUID
    data += pack('<Ii', order, len(descriptors))
    start = len(data)
    data += b''.join(reversed(descriptors))+pack('<Q',0x454F462D4D41524B)
    return data, toc, start


def edited(data, at, fmt, value):
    raw = bytearray(data)
    pack_into('<'+fmt, raw, at, value)
    return bytes(raw)


class IndexTests(unittest.TestCase):
    def test_metadata_and_cumulative(self):
        for shared in (True, False):
            for order in (0,1,2):
                with self.subTest(shared=shared, order=order):
                    data, _, _ = fixture(shared, order)
                    report = index.inspect_index(data)
                    self.assertEqual(report['descriptors'], dict(graphics=2, compute=2, ray_tracing=2))
                    self.assertEqual(report['rows'], 6)
                    self.assertEqual(report['sort_order'], order)
                    self.assertIs(report['shared_guid'], shared)
                    summary = report['usage']['all']
                    self.assertEqual(summary['first_frame_at_most'], {'60':2,'300':3,'1800':3})
                    self.assertEqual(summary['first_frame_psos'], 4)
                    self.assertEqual(summary['first_frame_min'], 0)
                    self.assertEqual(summary['first_frame_max'], 1801)
                    self.assertEqual(summary['created_psos'], 4)
                    self.assertEqual(summary['creates'], 6)
                    self.assertEqual(summary['bound_psos'], 4)
                    self.assertEqual(summary['binds'], 19)
                    self.assertEqual(summary['repeat_binds'], 15)
                    self.assertEqual(summary['repeat_psos'], 3)
                    self.assertEqual(summary['unknown_bind_psos'], 1)
                    self.assertEqual(summary['used_on_distinct_frames'], 2)
                    self.assertEqual(report['usage']['graphics']['binds'], 10)
                    self.assertEqual(report['usage']['compute']['repeat_psos'], 2)
                    self.assertIsNone(report['usage']['ray_tracing']['first_frame_min'])
                    text = json.dumps(report)
                    for secret in ('1234567890','secret-shader','unique-file',GUID.hex(),'123123123'):
                        self.assertNotIn(secret, text)

    def test_old_zero_stats_are_not_first_frame(self):
        blob, _ = ue_fixture.fixture([(0, 0), (0, 9)], [(b'v', b'p')], 42)
        result = index.inspect_index(blob)
        self.assertEqual(result['descriptors']['graphics'], 2)
        self.assertEqual(result['usage']['all']['first_frame_psos'], 0)
        self.assertIsNone(result['usage']['all']['first_frame_min'])

    def test_large_counters_and_frame_boundaries(self):
        rows = [(0, i, i, (1<<64)-1, (1<<63)-1) for i in (59,60,61,299,300,301,1799,1800,1801)]
        agg = index.inspect_index(fixture(rows=rows)[0])['usage']['all']
        self.assertEqual(agg['first_frame_at_most'], {'60':2, '300':5, '1800':8})
        self.assertEqual(agg['creates'], 9*((1<<64)-1))
        self.assertEqual(agg['binds'], 9*((1<<63)-1))
        self.assertEqual(agg['used_on_distinct_frames'], 0)
        self.assertEqual(agg['repeat_psos'], 9)

    def test_guid_conflicts(self):
        self.assertEqual(index.inspect_index(fixture(entry_guid=GUID)[0])['rows'], 6)
        for shared in (True, False):
            data, toc, start = fixture(shared)
            for pos in (17, start+20, *([toc+9] if shared else [])):
                with self.assertRaisesRegex(ValueError, 'guid-conflict'):
                    index.inspect_index(edited(data,pos,'16s',OTHER))

    def test_corruption(self):
        data, toc, start = fixture()
        for at, fmt, value in (
            (0,'Q',1), (33,'Q',toc+1), (33,'Q',1), (toc,'Q',0), (toc+8,'B',2),
            (start-4,'i',-2), (start-4,'i',0), (start-4,'i',0x7fffffff),
            (start,'I',1234567890), (start+4,'Q',49), (start+4,'Q',1),
            (start+4,'Q',toc-3), (start+12,'Q',3), (start+12,'Q',(1<<64)-1),
            (start+36,'q',80), (start+44,'q',-2), (start+60,'q',-2),
            (start+72,'i',-1), (start+72,'i',0x7fffffff), (len(data)-8,'Q',0)):
            with self.subTest(at=at, value=value):
                with self.assertRaises(ValueError):
                    index.inspect_index(edited(data,at,fmt,value))
        with self.assertRaisesRegex(ValueError,'trailing'):
            index.inspect_index(data[:-8]+b'extra'+data[-8:])

    def test_unsupported(self):
        data, _, start = fixture()
        for blob in (edited(data,8,'I',29), edited(data,start-8,'I',3), edited(data,49,'I',33)):
            with self.assertRaises(index.UnsupportedLayout):
                index.inspect_index(blob)
        for name in ('MAX_ROWS','MAX_BYTES'):
            with patch.object(index,name,1), self.assertRaises(index.UnsupportedLayout):
                index.inspect_index(data)

    def test_truncations_and_mutations(self):
        rng = Random(2819)
        for shared in (True, False):
            data, toc, _ = fixture(shared)
            for n in range(len(data)):
                with self.assertRaises(ValueError):
                    index.inspect_index(data[:n])
            for n in range(toc,len(data)-8):
                with self.assertRaises(ValueError):
                    index.inspect_index(data[:n]+data[-8:])
            for _ in range(2000):
                raw = bytearray(data)
                raw[rng.randrange(len(raw))] ^= rng.randrange(1,256)
                try:
                    checked = index.inspect_index(bytes(raw))
                except ValueError:
                    continue
                self.assertEqual(sum(checked['descriptors'].values()), checked['rows'])


if __name__ == '__main__':
    unittest.main()
