"""Inert graphics framing controls. No synthetic byte strings reach WARP."""
from pathlib import Path
from struct import unpack_from
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import graphic as g
from test_ue_inputs import compute
from u_fixture import table


def dummy(i, kind):
    raw = compute(ver=(kind << 16) + 0x60, stage=kind)
    return raw[:4]+bytes([i])+raw[5:]


def split(batch):
    count, = unpack_from('<I', batch)
    pos = 4
    result = []
    for i in range(count):
        n, = unpack_from('<I', batch, pos)
        pos += 4
        result.append(batch[pos:pos+n])
        pos += n
    if pos != len(batch):
        raise ValueError('batch tail')
    return result


class GraphicTests(unittest.TestCase):
    def setUp(self):
        self.pairs = tuple((dummy(i,1),dummy(i,0)) for i in (21,22))
        self.root = b'root-for-framing-only'
        self.pin,self.cache,self.entries = g.inputs(self.pairs,self.root,24)

    def test_packet_requires_envelope_and_independent_program_pins(self):
        import cooked
        import release_bind
        expected = g.prepare(self.pin,self.cache,table(self.entries),self.root,24)
        with patch.object(cooked,'repack',wraps=cooked.repack) as unpack, \
             patch.object(release_bind,'bind',wraps=release_bind.bind) as checked:
            self.assertEqual(g.packet(self.pairs,self.root,24),expected)
        checked.assert_called_once()
        unpack.assert_called_once()
        data,meta,pins = unpack.call_args.args
        self.assertEqual(pins,self.pin.profile.inventory)
        self.assertEqual(cooked.inspect(data,meta)[0]['sm6'],4)
        with self.assertRaisesRegex(ValueError,'unverified-program'):
            damaged=bytearray(data)
            damaged[data.index(b'DXBC')+4]^=1
            cooked.repack(bytes(damaged),meta,pins)

    def test_states(self):
        banks=[]
        for depth,fmt in [(24,45),(32,20)]:
            batch=g.packet(self.pairs,self.root,depth)
            self.assertEqual(batch,g.packet(self.pairs,self.root,depth))
            wires=split(batch)
            self.assertEqual(len(wires),32)
            self.assertEqual(len(set(wires)),32)
            banks.append(set(wires))
            for wire in wires:
                self.assertEqual(wire[-769:-768],b'G')
                self.assertEqual(unpack_from('<I',wire,len(wire)-764+548)[0],4)
            modes=[unpack_from('<16I',wire,len(wire)-64) for wire in wires]
            for color in (28,10):
                for samples in (1,4):
                    for dsv in (0,fmt):
                        self.assertEqual(sum((r[3],r[12],r[11])==(color,samples,dsv) for r in modes),4)
        self.assertEqual(len(banks[0]&banks[1]),16)

    def test_missing_and_reordered(self):
        raw=g.packet(self.pairs,self.root,24)
        def limited(rows):
            return g.prepare(self.pin,self.cache,table(rows),self.root,24)
        self.assertEqual(raw,limited(self.entries[::-1]))
        self.assertEqual(len(split(limited(self.entries[:-1]))),16)
        self.assertEqual(split(limited(self.entries[::2])),[])

    def test_corruption_and_profile(self):
        raw=table(self.entries)
        for root,depth,data in [(self.root,32,raw),(b'wrong',24,raw),(self.root,24,raw[:-3])]:
            with self.assertRaises(ValueError):
                g.prepare(self.pin,self.cache,data,root,depth)
        for depth in (0,True,16,24.0):
            with self.assertRaises(ValueError):
                g.packet(self.pairs,self.root,depth)
        for offset in (0,8,49,49+4,49+108,49+190,49+310,-1):
            corrupt=bytearray(self.cache)
            corrupt[offset]^=1
            with self.assertRaises(ValueError):
                g.prepare(self.pin,bytes(corrupt),raw,self.root,24)
        rows=self.entries[:]
        rows[0]=(*rows[0][:2],rows[2][2])
        rows[2]=(*rows[2][:2],self.entries[0][2])
        with self.assertRaises(ValueError):
            g.prepare(self.pin,self.cache,table(rows),self.root,24)


if __name__=='__main__':
    unittest.main()
