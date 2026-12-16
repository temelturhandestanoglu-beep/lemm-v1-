"""Synthetic eligibility and scheduling checks. No application or driver access."""
from hashlib import sha256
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


def descriptor(kind, token):
    a = pack('<I', token)+bytes(16)
    if kind == 1:
        return ue_fixture.body(a, b'P'*20, token%16)
    extra = pack('<III', 16, 6, 0) if kind == 2 else b''
    return pack('<I', kind)+a+extra


def approval(rows):
    return {key:sha256(descriptor(kind, token)).digest()
            for key, kind, _, _, _, token in rows}


def capture(rows, seed=45, shared=True):
    guid = b'local-build-guid'
    body = bytearray()
    directory = []
    for key, kind, first, last, binds, token in rows:
        code = descriptor(kind, token)
        entry = pack('<IQQ', key, 49+len(body), len(code))+(bytes(16) if shared else guid)
        entry += pack('<qqQqI', first, last, 1, binds, key)
        entry += pack('<i', 2 if kind == 1 else 1)+code[4:44 if kind == 1 else 24]
        entry += pack('<QHq', 7, 0, 1)
        directory.append(entry)
        body += code
    Random(seed).shuffle(directory)
    header = pack('<QIIB16sQQ', 0x5049504543414348, 28, 19, 53, guid, 49+len(body), 1)
    toc = pack('<QB', 0x544F435354415232, shared)+(guid if shared else b'')
    return header+body+toc+pack('<Ii', 2, len(rows))+b''.join(directory)+pack('<Q', 0x454F462D4D41524B)


class OrderTests(unittest.TestCase):
    def test_rank(self):
        rows = [
            (4, 1, 60, 60, 3, 11), (6, 0, 10, 10, 9, 12),
            (7, 0, 10, 10, 13, 13), (8, 1, 10, 10, 13, 14),
            (9, 0, 10, 10, -1, 15), (10, 2, 1, 1, 999999, 16),
            (12, 0, -1, -1, 77, 17), (13, 0, 0, 0, 0, 18),
            (0, 0, 0, 0, 1, 19), (0xffffffff, 1, 0, 8, 0, 20),
        ]
        expected = [0, 0xffffffff, 7, 8, 6, 9, 4]
        pins = approval(rows)
        original = list(pins.items())
        for seed in range(8):
            Random(seed).shuffle(rows)
            cache = capture(rows, seed, bool(seed%2))
            before = index.inspect_index(cache)
            for limit in (*range(12), index.MAX_ROWS):
                self.assertEqual(index.rank(cache, pins, limit), expected[:limit])
            self.assertEqual(index.inspect_index(cache), before)
            self.assertEqual(list(pins.items()), original)

    def test_tamper_and_missing(self):
        rows = [(5,0,1,1,1,11), (6,1,2,2,2,12), (7,0,3,3,3,13)]
        data, pins = capture(rows), approval(rows)
        self.assertEqual(index.rank(data, {}, 10), [])
        self.assertEqual(index.rank(data, {5:pins[6],6:pins[5],44:pins[7]}, 10), [])
        self.assertEqual(index.rank(data, {7:pins[7]}, 1), [7])
        # A matching key and even the same program ID do not cover changed state.
        for pos in (49+23, 49+24+390):
            changed = bytearray(data)
            changed[pos] ^= 1
            self.assertEqual(index.rank(bytes(changed), pins, 2),
                             [6,7] if pos==49+23 else [5,7])
        # Whole bytes including the leading type are mandatory.
        clipped = sha256(data[53:73]).digest()
        self.assertEqual(index.rank(data, {5:clipped}, 1), [])

    def test_stats_conflict(self):
        rows = [(88,1,1,1,1,1)]
        data = bytearray(capture(rows))
        at = 49+393+33
        for stats_key, want in ((88,[88]), (0,[88]), (1024,[])):
            pack_into('<I', data, at+68, stats_key)
            self.assertEqual(index.rank(bytes(data), approval(rows), 1), want)

    def test_duplicates(self):
        rows = [(18,1,7,7,2,33), (21,1,2,2,2,33), (8,0,12,12,9,13)]
        self.assertEqual(index.rank(capture(rows), approval(rows), 2), [21,8])
        changed = bytearray(capture(rows))
        changed[49+393+40] ^= 1
        self.assertEqual(index.rank(bytes(changed), approval(rows), 2), [18,8])
        corrupt = rows+[(18, 1, 8, 8, 4, 99)]
        for limit in (0, 1):
            with self.assertRaisesRegex(ValueError, 'duplicate-key'):
                index.rank(capture(corrupt), approval(rows), limit)

    def test_whole_index_validated_before_hashing(self):
        rows = [(i,0,i,i,9,i+1) for i in range(8)]
        data = bytearray(capture(rows))
        # Put every record on top of the first one. A budget of one must not
        # return the apparently valid first entry before checking the rest.
        for i in range(len(rows)):
            pack_into('<Q', data, 49+8*24+33+114*i+4, 49)
        with patch.object(index, 'sha256', side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, 'overlapping-descriptors'):
                index.rank(bytes(data), approval(rows), 1)

    def test_malformed_manifest_and_limits(self):
        data = capture([(1,0,2,3,4,5)])
        pin = bytes(32)
        for bad in (True, -1, 1.0, None, '2', index.MAX_ROWS+1):
            with self.assertRaises(ValueError):
                index.rank(data, {}, bad)
        for bad in (None, [], {True:pin}, {-1:pin}, {1<<32:pin}, {0:bytearray(pin)},
                    {0:pin.hex()}, {0:b''}, {0:pin[:-1]}, {0:pin+b'x'}, {'1':pin}):
            with self.assertRaises(ValueError):
                index.rank(data, bad, 0)
        with patch.object(index, 'MAX_ROWS', 1), self.assertRaisesRegex(ValueError,'invalid-manifest'):
            index.rank(data,{0:pin, 1:pin},1)
        for bad in (None, bytearray(data), data[:-1], data+b'x'):
            with self.assertRaises(ValueError):
                index.rank(bad, {}, 0)

    def test_ten_thousand_records(self):
        rng = Random(32768)
        rows, oracle = [], []
        for i in range(10000):
            first, binds = rng.randrange(1, 61), rng.randrange(1, 30)
            rows.append((i, i%3, first, first+1, binds, i+1))
            if i%3 != 2 and i%5 and i%7:
                oracle.append((first, -binds, i))
        rng.shuffle(rows)
        pins = approval(rows)
        for i in range(len(rows)):
            if i%5 == 0:
                del pins[i]
            elif i%7 == 0:
                pins[i] = bytes(32)
        expected = [k for _,_,k in sorted(oracle)]
        data = capture(rows)
        self.assertEqual(index.rank(data, pins, len(rows)), expected)
        self.assertEqual(index.rank(data, pins, 121), expected[:121])


if __name__ == '__main__':
    unittest.main()
