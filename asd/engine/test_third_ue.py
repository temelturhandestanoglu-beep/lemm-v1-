"""Six pinned captures are never downloaded during unit tests."""
from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ue_order import capture, descriptor
import third_ue as t
import ue_index

V29 = (29,44394996,49)
V28 = (28,40574608,49)
IDS = {pack('<I',number)+bytes(16) for number in (2,3)} | {b'P'*20}


def fixture(header=V29, shared=True, binds=2):
    data = bytearray(capture([(9,1,0,3,binds,2),(5,0,41,42,1,3)], shared=shared))
    pack_into('<IIB', data, 8, *header)
    return bytes(data)


class ThirdUE(unittest.TestCase):
    def test_body_identity_and_timing(self):
        for hdr in (V28,V29):
            for shared in (True,False):
                rows = sorted(t.parse(fixture(hdr,shared), IDS, hdr), key=lambda r:r.first)
                self.assertEqual(rows[0].identity, ('graphics',9,sha256(descriptor(1,2)).digest()))
                self.assertEqual(rows[1].kind,'compute')
                self.assertEqual([r.first for r in rows],[0,41])
        with self.assertRaises(ue_index.UnsupportedLayout):
            ue_index.inspect_index(fixture())

    def test_no_partial_or_cross_version_acceptance(self):
        for data,ids in [(fixture(),{b'P'*20}), (fixture(V28),IDS),
                         (fixture()[:-1],IDS), (fixture(binds=0),IDS)]:
            with self.assertRaises(ValueError):
                t.parse(data,ids,V29)

    def test_bad_offline_capture_fails_before_decode(self):
        with TemporaryDirectory() as tmp:
            with patch.object(t,'parse') as decode:
                path = Path(tmp)/'atelier_first.bin'
                path.write_bytes(bytes(t.PINS['atelier_first'][2][0]))
                with self.assertRaises(ValueError):
                    t.load(tmp)
                decode.assert_not_called()

    def test_offline_triplets_stay_separate_and_guids_must_differ(self):
        def table(*keys):
            return (pack('<8sIQI', b'STBLSHDR', 1, 3, len(keys)+1) +
                    bytes(20) + b''.join(keys) + b'x')

        def install(name, data, ids):
            inputs = [data, table(*sorted(ids-{b'P'*20})), table(b'P'*20)]
            files = []
            for suffix, blob in zip(('', '_game', '_global'), inputs):
                dest = root/(name+suffix+'.bin')
                dest.write_bytes(blob)
                files.append((len(blob), sha256(blob).hexdigest(), 'unused'))
            pins[name] = ('unused', V29, *files)

        pins = {}
        with TemporaryDirectory() as tmp, patch.object(t, 'PINS', pins):
            root = Path(tmp)
            a = fixture()
            b = a.replace(b'local-build-guid', b'other-build-guid')
            install('a',a,IDS)
            install('b',a,IDS)
            with self.assertRaisesRegex(ValueError, 'GUID'):
                t.load(root)
            install('b',b,IDS-{pack('<I',2)+bytes(16)})
            with self.assertRaisesRegex(ValueError, 'SHK'):
                t.load(root)
            install('b',b,IDS)
            result = t.load(root)
            self.assertEqual(list(result), ['a','b'])
            self.assertEqual(result['a'], result['b'])
            for suffix in ('_global', '_game'):
                path = root/('b'+suffix+'.bin')
                orig = path.read_bytes()
                path.write_bytes(orig[:-1] + b'y')
                with self.assertRaisesRegex(ValueError, 'pin'):
                    t.load(root)
                path.write_bytes(orig)
