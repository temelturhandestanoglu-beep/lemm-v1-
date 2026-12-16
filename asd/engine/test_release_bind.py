"""Inert release controls. Optional offline cross-project check uses only indexes."""
from collections import Counter
from dataclasses import replace
from hashlib import sha1
from io import BytesIO
import json
from pathlib import Path
from struct import pack, pack_into
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import graphic
import release_bind as rb
from test_graphic import dummy
from ue_fixture import fixture
from ue_inputs import Budget, Reader, _library, require
from u_fixture import table
from u_library import digest, read_library
import ue_index


def envelope(entries, compressed=True):
    """Opaque tokens stand for compressed bytes. No codec code runs in tests."""
    payloads, rows, assets = {}, [], []
    for i,(key, stage, program) in enumerate(entries):
        raw = bytes(28) + program + pack('<I',4)
        stored = b'\x8c\x0a' + pack('<I',i) if compressed else raw
        payloads[stored] = raw
        rows.append((key,stage,stored))
        assets.append(dict(ShaderMapHash=sha1(b'synthetic-map'+key).hexdigest(),Assets=['A']))
    blob = bytearray(table(rows))
    if compressed:
        for i,(_,_,stored) in enumerate(rows):
            pack_into('<I',blob,20+56*len(rows)+17*i+12,len(payloads[stored]))
    info = json.dumps(dict(AssetInfoVersion=2,ShaderCodeToAssets=assets)).encode()
    return bytes(blob),info,Mock(side_effect=lambda data,n: payloads[data])


def sample(depth=24):
    pairs = tuple((dummy(i,1),dummy(i,0)) for i in (21,22))
    root = b'known-root'
    pins,cache,entries = graphic.inputs(pairs,root,depth)
    return pins,cache,entries,root


def changed(blob):
    return blob[:-1]+bytes([blob[-1]^1])


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.pins,self.cache,self.entries,self.root = sample()
        self.profile = self.pins.profile
        self.args = (self.profile.build,24,self.cache)
        self.blob,self.meta,self.decode = envelope(self.entries)
        self.release = rb.Release(self.profile,self.pins.root_digest,digest(self.blob),digest(self.meta))

    def test_selective_archive_only_referenced_programs(self):
        extra = [(sha1(pack('<I',n)).digest(),5,b'ignored'*25) for n in range(4096)]
        entries = extra[:2]+self.entries[::-1]+extra[2:]
        for compressed in (True,False):
            blob,meta,decoder = envelope(entries,compressed)
            trusted = replace(self.release,archive=digest(blob),metadata=digest(meta))
            raw = rb.bind(trusted,*self.args,blob,meta,self.root,decode=decoder)
            self.assertEqual(decoder.call_count,4 if compressed else 0)
            self.assertEqual(read_library(raw),{k:(s,p) for k,s,p in self.entries})
            self.assertEqual(graphic.prepare(self.pins,self.cache,raw,self.root,24),
                             graphic.prepare(self.pins,self.cache,table(self.entries),self.root,24))

    def test_wrong_release_does_not_decode(self):
        original = (*self.args,self.blob,self.meta,self.root)
        for i,value in enumerate(original):
            for bad in ([32,24.0,None] if i == 1 else [changed(value), b'', bytearray(value), None]):
                args = list(original)
                args[i] = bad
                with self.subTest(field=i), self.assertRaises(ValueError):
                    rb.bind(self.release,*args,decode=self.decode)
        other,_,_,_ = sample(32)
        for release in (None, replace(self.release,profile=None),
                        replace(self.release,profile=other.profile),replace(self.release,root=bytes(32))):
            with self.assertRaises(ValueError):
                rb.bind(release,*original,decode=self.decode)
        self.decode.assert_not_called()

    def test_bad_approval_list(self):
        inv = self.profile.inventory
        key,freq,sha = inv[0]
        for bad in [inv[1:],inv+inv[:1],[],((),)+inv[1:],
                    ((changed(key),freq,sha),)+inv[1:],((key,3,sha),)+inv[1:],
                    ((key,False,sha),)+inv[1:],((key,freq,inv[1][2]),)+inv[1:]]:
            pins = replace(self.release,profile=replace(self.profile,inventory=bad))
            with self.assertRaises(ValueError):
                rb.bind(pins,*self.args,self.blob,self.meta,self.root,decode=self.decode)
        self.decode.assert_not_called()

    def test_malformed_even_when_pinned(self):
        # Valid TOC with duplicated semantics, and a valid alternate capture that
        # refers to an unknown pair of shader IDs.
        for cache in (fixture([(0,0),(0,0)],[(b'vertex\x00',b'pixel\x00')],21)[0],
                      fixture([(0,7)],[(b'other',b'pair')],21)[0],changed(self.cache)):
            pins = replace(self.release,profile=replace(self.profile,cache=digest(cache)))
            with self.assertRaises(ValueError):
                rb.bind(pins,self.profile.build,24,cache,self.blob,self.meta,self.root,decode=self.decode)
        for blob,meta in [(self.blob, b'{}'), (self.blob[:-1],self.meta),
                          (self.blob[:-6]+bytes(6),self.meta),envelope(self.entries[:-1])[0:2]]:
            pins = replace(self.release,archive=digest(blob),metadata=digest(meta))
            with self.assertRaises(ValueError):
                rb.bind(pins,*self.args,blob,meta,self.root,decode=self.decode)
        self.decode.assert_not_called()

    def test_bad_program_never_returns_an_archive(self):
        for decode in (None,lambda src,n: bytes(n+1),lambda src,n: bytes(n)):
            with self.assertRaises(ValueError):
                rb.bind(self.release,*self.args,self.blob,self.meta,self.root,decode=decode)
        # Replace an otherwise well-formed VS with a different VS of identical length.
        rows = self.entries[:]
        rows[0] = (*rows[0][:2],dummy(87,1))
        blob,meta,decoder = envelope(rows)
        self.assertEqual(blob,self.blob)
        with self.assertRaisesRegex(ValueError,'program-digest'):
            rb.bind(self.release,*self.args,blob,meta,self.root,decode=decoder)


def foreign(folder):
    """Recheck the 48 ID-only matches against our independently approved release."""
    import cache_audit
    import cooked_lab
    blob = cooked_lab.verified(folder,cooked_lab.SAMPLES,'genome/archive.bin')
    meta = cooked_lab.verified(folder,cooked_lab.SAMPLES,'genome/meta.json')
    with (folder/'weird.bin').open('rb') as src:
        cache = cache_audit.verified('weird',src.read(cache_audit.PINS['weird'][0]+1))
    ids = _library(Reader(BytesIO(blob),len(blob),Budget()),{})
    audit = []
    ue_index._parse(cache,audit=audit)
    stages = Counter(tuple(sorted(ids[k] for k in keys)) for _,_,keys in audit if keys <= ids.keys())
    require(len(audit) == 642 and stages == {(0,3):34,(5,):12,(0,):2},'unexpected controls')
    pins,approved,entries,root = sample()
    good,info,decoder = envelope(entries)
    release = rb.Release(pins.profile,pins.root_digest,digest(good),digest(info))
    for c,a,m,reason in [(cache,blob,meta,'cache-revision'),(approved,blob,meta,'archive-revision'),
                         (approved,good,meta,'metadata-revision')]:
        try:
            rb.bind(release,pins.profile.build,24,c,a,m,root,decode=decoder)
        except ValueError as exc:
            require(str(exc) == reason,'unexpected rejection')
        else:
            raise ValueError('mixed release accepted')
    decoder.assert_not_called()
    print('BIND FOREIGN PASS rows=642 all_refs=48 vs_ps=34 compute=12 vs_only=2 '
          'rejected_inputs=3 decode_calls=0 game_psos=0')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--public':
        foreign(Path(sys.argv[2]))
    else:
        unittest.main()
