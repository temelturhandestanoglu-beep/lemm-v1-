"""Synthetic recorded cache names. Do not use the label to authorize a profile."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, pack_into
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ue_inputs
import ue_fixture
import u_fixture
from test_ue_order import capture


def example(shared):
    raw = bytearray(ue_fixture.fixture([(0, 0), (0, 1)],[(b'v',b'p')],37)[0])
    guid = b'INDX'*4
    raw[17:33] = guid
    pack_into('<IB',raw,12,4444,16)
    toc = 49 + 393*2
    for row in range(2):
        entry = toc+17+134*row
        if not shared:
            raw[entry+20:entry+36] = guid
        pack_into('<qqQq',raw,entry+36,row+1,18,1,row*5)
    if shared:
        raw[toc+8] = 1
        raw[toc+9:toc+9] = guid
    return raw


class ScanIndex(unittest.TestCase):
    def test_archives_before_index_without_activation(self):
        # Cache sorts before archive. IDs are opaque and order within a row
        # must not decide the stage. Compressed code is still just a reference.
        from hashlib import sha1
        with TemporaryDirectory() as tmp:
            content=Path(tmp)/'Content'
            content.mkdir()
            path=content/'A_AMD.recorded.upipelinecache'
            lib=content/'Z.ushaderbytecode'
            vertex,pixel=[sha1(v).digest() for v in (b'v',b'p')]
            def read():
                result=ue_inputs.scan(content,detail=True)
                self.assertFalse(any(result[k] for k in ('build_verified','graphics_ready','cache_active')))
                self.assertNotIn(vertex.hex(),json.dumps(result))
                self.assertNotIn(pixel.hex(),json.dumps(result))
                self.assertEqual(result['files'][0]['kind'],'cache')
                return result['files'][0]['index']['id_overlap']['graphics']
            for shared in (False,True):
                path.write_bytes(example(shared))
                self.assertEqual(read()['missing'],2)
                lib.write_bytes(u_fixture.table([(vertex,0,b'v')]))
                self.assertEqual(read()['missing'],2)
                lib.write_bytes(u_fixture.table([(vertex,0,b'v'),(pixel,0,b'p')]))
                self.assertEqual(read()['other_stages'],2)
                lib.write_bytes(u_fixture.table([(vertex,0,b'v'),(pixel,3,b'p')]))
                self.assertEqual(read(),dict(stage_set=2,first_300=2,missing=0,ambiguous=0,
                                             invalid_refs=0,other_stages=0))
                copy=content/'Y.ushaderbytecode'
                copy.write_bytes(u_fixture.table([(pixel,3,b'p')]))
                self.assertEqual(read()['ambiguous'],2)
                copy.unlink()
                lib.unlink()

    def test_no_early_credit_for_unknown_or_conflicting_stats(self):
        with TemporaryDirectory() as tmp:
            content=Path(tmp)/'Content'
            content.mkdir()
            path=content/'A.upipelinecache'
            lib=content/'Z.ushaderbytecode'
            lib.write_bytes(u_fixture.table([(pack('<I',1)+bytes(16),5,b'opaque')]))
            def read():
                result=ue_inputs.scan(content,detail=True)
                self.assertFalse(result['cache_active'])
                return result['files'][0]['index']['id_overlap']['compute']
            for first,hits in [(-1,0),(0,1),(300,1),(301,0)]:
                raw=bytearray(capture([(19,0,first,330,7,1)],shared=False))
                path.write_bytes(raw)
                self.assertEqual(read()['stage_set'],1)
                self.assertEqual(read()['first_300'],hits)
                start=49+24+17
                pack_into('<I',raw,start+68,7)
                path.write_bytes(raw)
                self.assertEqual(read()['first_300'],0)
                raw[start+76:start+96]=bytes(20)
                path.write_bytes(raw)
                self.assertEqual(read()['invalid_refs'],1)
                del raw[start+76:start+96]
                pack_into('<i',raw,start+72,0)
                path.write_bytes(raw)
                self.assertEqual(read()['invalid_refs'],1)

    def test_repeated_ref_and_malformed_tail(self):
        with TemporaryDirectory() as tmp:
            content=Path(tmp)/'Content'
            content.mkdir()
            path=content/'A.upipelinecache'
            raw=example(False)
            start=49+393*2+17+76
            raw[start:start+20]=raw[start+20:start+40]
            path.write_bytes(raw)
            f,=ue_inputs.scan(content,detail=True)['files']
            self.assertEqual(f['index']['id_overlap']['graphics']['invalid_refs'],1)
            raw[-8] ^= 1
            path.write_bytes(raw)
            f,=ue_inputs.scan(content,detail=True)['files']
            self.assertNotIn('index',f)

    def test_readonly_index(self):
        with TemporaryDirectory() as tmp:
            content = Path(tmp)/'Content'
            path = content/'PipelineCaches'/'Windows'/'Cronos_PCD3D_SM6_AMD.recorded.upipelinecache'
            path.parent.mkdir(parents=True)
            ids = []
            for shared in (False, True):
                data = example(shared)
                path.write_bytes(data)
                report = ue_inputs.scan(content, detail=True)
                self.assertFalse(report['graphics_ready'] or report['cache_active'] or report['build_verified'])
                f, = report['files']
                self.assertEqual(f['status'], 'index-only')
                self.assertEqual(f['index']['shared_guid'], shared)
                self.assertEqual(f['index']['descriptors']['graphics'],2)
                self.assertEqual(f['index']['usage']['graphics']['repeat_psos'],1)
                self.assertEqual(f['sha256'], sha256(data).hexdigest())
                ids.append(f['sha256'])
                result = subprocess.run([sys.executable,'-I','-B',ue_inputs.__file__,content,'--index'],
                                        capture_output=True, check=True)
                self.assertEqual(json.loads(result.stdout), report)
                self.assertEqual(path.read_bytes(), data)
            self.assertNotEqual(*ids)
            data[-8] ^= 1
            path.write_bytes(data)
            f, = ue_inputs.scan(content,detail=True)['files']
            self.assertEqual(f['status'], 'invalid')
            self.assertNotIn('index', f)
            data = example(True)
            data[49+393*2+9] ^= 1
            path.write_bytes(data)
            f, = ue_inputs.scan(content,detail=True)['files']
            self.assertEqual(f['status'], 'invalid')
            self.assertNotIn('index', f)


if __name__ == '__main__':
    unittest.main()
