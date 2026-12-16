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
