"""No network. Mutate known layouts and verify diagnostic-only status."""
from pathlib import Path
from struct import pack,pack_into
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ue_index
from test_ue_order import capture
from cache_audit import stable_ids, profile, verified, coverage


class Audit(unittest.TestCase):
    def raw(self,version):
        rows=[(i,i%2,i-1,500,100-i,i) for i in range(1,9)]
        b=bytearray(capture(rows))
        pack_into('<I',b,8,version)
        return bytes(b)

    def test_never_extend_runtime_rank(self):
        for version in (25,28,29):
            result=profile(self.raw(version))
            self.assertEqual(result['rows'],8)
            self.assertEqual(result['first0'],1)
            self.assertEqual(result['first60'],8)
            self.assertIsNone(result['metadata_matches'])
            self.assertEqual(result['unique_refs'],9)
            if version!=28:
                with self.assertRaises(ue_index.UnsupportedLayout):
                    ue_index.rank(self.raw(version),{},0)
                with self.assertRaises(ue_index.UnsupportedLayout):
                    ue_index.inspect_index(self.raw(version))
        for version in (24,26,27,30):
            with self.assertRaises(ValueError):
                profile(self.raw(version))

    def test_conflict_never_partial(self):
        for version in (25,28,29):
            for pos in (53,-1,0):
                b=bytearray(self.raw(version))
                b[pos]^=1
                with self.assertRaises(ValueError):
                    profile(bytes(b))
        with self.assertRaises(ValueError):
            profile(capture([(3,2,0,22,1,2)]))
        with self.assertRaises(ValueError):
            verified('rogue',self.raw(25))

    def test_metadata_is_not_program_authority(self):
        def table(*keys):
            return pack('<8sIQI',b'STBLSHDR',1,3,len(keys))+b''.join(keys)+b'x'
        zero=bytes(20)
        a=pack('<I',1)+bytes(16)
        p=b'P'*20
        t=table(zero,a,p)
        self.assertEqual(stable_ids(t),{a,p})
        b=capture([(12,1,3,5,8,1),(16,0,-1,-1,0,2)])
        x=profile(b,stable_ids(t))
        self.assertEqual(x['metadata_matches'],1)
        self.assertEqual(x['first60'],1)
        self.assertEqual(x['preparable'],0)
        for bad in (t[:-1],t[:15],t[1:],table(zero,a,a),table(zero),t.replace(b'STBL',b'XXXX')):
            with self.assertRaises(ValueError):
                stable_ids(bad)

    def test_hindsight_is_not_prediction(self):
        seq=[(0,1),(1,2),(3,99),(60,5),(62,200),(None,1000)]
        self.assertEqual(coverage(seq,2,1),dict(file_order=2,frequent=0,first_upper_bound=2))
        self.assertEqual(coverage(seq,6,60),dict(file_order=4,frequent=4,first_upper_bound=4))
        self.assertIsNone(coverage([(None,99)],1,60))
