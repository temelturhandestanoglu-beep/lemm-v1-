"""Inert test containers only. These controls must never reach D3D12."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import record as r
from test_ue_inputs import compute
from u_fixture import table


class RecordTests(unittest.TestCase):
    def setUp(self):
        fake = compute(ver=0x50060)
        self.blobs = tuple(fake[:4]+bytes([i])+fake[5:] for i in range(4))
        self.cache = r.capture()
        self.profile = r.pins(self.blobs)
        self.entries = [(r.token(i),5,blob) for i,blob in enumerate(self.blobs)]
        self.raw = table(self.entries)

    def plan(self, raw=None, cache=None, n=4, profile=None):
        return r.plan(profile or self.profile, self.cache if cache is None else cache,
                      self.raw if raw is None else raw, n)

    def test_record_order_not_storage_order(self):
        expected = [(i,self.blobs[i]) for i in (2,0,3,1)]
        for raw in (self.raw,table(self.entries[::-1])):
            for n in range(5):
                self.assertEqual(self.plan(raw,n=n), expected[:n])
        for n in (-1,True,5,0.5):
            with self.assertRaises(ValueError):
                self.plan(n=n)

    def test_missing_uses_only_verified_entries(self):
        self.assertEqual(self.plan(table([self.entries[i] for i in [1,0,3]]),n=2),
                         [(0,self.blobs[0]),(3,self.blobs[3])])
        for n in range(1,16):
            raw=table([self.entries[i] for i in range(4) if (1<<i)&n])
            rows=self.plan(raw)
            self.assertEqual([i for i,_ in rows],[i for i in (2,0,3,1) if (1<<i)&n])

    def test_archive_bytes_and_associations(self):
        key,stage,blob=self.entries[0]
        for data in (b'',self.raw[:-1],self.raw+b'x',table(self.entries*2),
                     table([(key,stage,self.blobs[2])]),table([(key,3,blob)]),
                     table([(b'!'*20,stage,blob)]),table([(key,stage,blob[:4]+b'q'+blob[5:])])):
            with self.assertRaises(ValueError):
                self.plan(data)

    def test_fixed_capture_and_profile(self):
        for i in range(len(self.cache)):
            bad=bytearray(self.cache)
            bad[i]^=1
            with self.assertRaises(ValueError):
                self.plan(cache=bytes(bad))
        for p in (replace(self.profile, root=bytes(32)), replace(self.profile, build=bytes(32)),
                  replace(self.profile, programs=self.profile.programs[::-1])):
            with self.assertRaises(ValueError):
                self.plan(profile=p)
        with self.assertRaises(ValueError):
            r.pins(self.blobs[:1]*4)
        # Even re-pinning the outer digest cannot authorize a different
        # compute state or a TOC reference at odds with its body.
        for i in (49+4,49+4*24+17+76):
            bad=bytearray(self.cache)
            bad[i]^=1
            p=replace(self.profile, cache=sha256(bad).digest())
            with self.assertRaises(ValueError):
                self.plan(cache=bytes(bad),profile=p)


if __name__ == '__main__':
    unittest.main()
