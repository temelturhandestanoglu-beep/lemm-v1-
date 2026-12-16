"""Local synthetic tests. DXIL-like strings exercise framing only, not executable code."""
from hashlib import sha1
import json
import os
from pathlib import Path
from struct import pack, pack_into
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ue_inputs as reader
import u_fixture
import ue_fixture
import x_maps


def key(value):
    return sha1(value).digest()


def compute(ver=0x50062, stage=5, root=False):
    dx = pack('<II4sIII', ver, 7, b'DXIL', 0, 16, 4)+b'BC\xc0\xde'
    psv = pack('<I', 28)+bytes(24)+bytes([stage])+bytes(7)
    parts = [(b'DXIL', dx), (b'PSV0', psv),
             (b'ISG1', pack('<II', 0, 8)), (b'OSG1', pack('<II', 0, 8))]
    if root:
        parts.append((b'RTS0', b'presence only'))
    offsets, blob = [], b''
    for tag, body in parts:
        offsets.append(32+4*len(parts)+len(blob))
        blob += pack('<4sI', tag, len(body))+body
    size = 32+4*len(parts)+len(blob)
    return b'DXBC'+bytes(16)+pack('<III', 1, size, len(parts))+pack('<%dI'%len(parts), *offsets)+blob


def library(*entries):
    return u_fixture.table([(key(str(i).encode()), stage, blob)
                            for i, (stage, blob) in enumerate(entries)])


def cache():
    return ue_fixture.fixture([(0, 0), (0, 9)], [(b'v', b'p')], 42)[0]


class Inputs(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))/'Cronos'
        self.content = self.home/'Content'
        self.folder = self.content/'PipelineCaches'/'Windows'
        self.folder.mkdir(parents=True)
        self.recorded = self.folder/'Cronos_PCD3D_SM6_AMD.recorded.upipelinecache'
        self.archive = self.content/'ShaderArchive-Cronos-PCD3D_SM6.ushaderbytecode'

    def scan(self):
        report = reader.scan(self.content)
        self.assertFalse(report['graphics_ready'] or report['build_verified'] or report['cache_active'])
        self.assertLessEqual(report['bytes_read'], reader.MAX_BYTES)
        self.assertNotIn(str(self.home), json.dumps(report))
        return report

    def one(self):
        item, = self.scan()['files']
        return item

    def test_recorded_amd(self):
        self.recorded.write_bytes(cache())
        item = self.one()
        self.assertEqual((item['label'], item['vendor_hint'], item['sm6_name']),
                         ('recorded', 'AMD', True))
        self.assertEqual(item['declared_rows'], 2)
        self.assertEqual(item['graphics_id_pairs'], 0)
        self.assertEqual(item['status'], 'graphics-v28-subset')
        for suffix in ('NVIDIA.recorded', 'Intel.stable', 'AMD.rec', 'Other'):
            (self.folder/f'Cronos_PCD3D_SM6_{suffix}.upipelinecache').write_bytes(cache())
        report = self.scan()
        self.assertEqual(report['labels'], {'recorded':3, 'stable':1, 'other':1})
        self.assertEqual({i['vendor_hint'] for i in report['files']},
                         {'AMD', 'NVIDIA', 'INTEL', 'other-or-unspecified'})

    def test_cronos_vendor_filenames(self):
        for vendor in ('AMD', 'NVD', 'ITL'):
            name = f'Cronos_PCD3D_SM6_{vendor}.recorded.upipelinecache'
            (self.folder/name).write_bytes(cache())
        report = self.scan()
        self.assertEqual(report['labels'], {'recorded': 3})
        self.assertEqual([item['vendor_hint'] for item in report['files']], ['AMD','INTEL','NVIDIA'])
        self.assertTrue(all(i['sm6_name'] for i in report['files']))

    def test_partial_cache(self):
        for size in range(50):
            self.recorded.write_bytes(cache()[:size])
            self.assertEqual(self.one()['status'], 'invalid')
        raw = bytearray(cache())
        pack_into('<I', raw, 12, 121)
        raw[17:33] = b'1'*16
        self.recorded.write_bytes(raw)
        report = self.scan()
        self.assertEqual(report['files'][0]['status'], 'header-only')
        self.assertLess(report['bytes_read'], 100)

    def test_unknown_and_changed_cache(self):
        for at, value, state in ((0, 0, 'invalid'), (8, 29, 'unsupported'),
                                 (12, 121, 'header-only'), (33, 3, 'invalid'),
                                 (len(cache())-1, 0, 'invalid'), (49, 2, 'header-only')):
            b = bytearray(cache())
            b[at] = value
            self.recorded.write_bytes(b)
            item = self.one()
            self.assertEqual(item['status'], state)
            self.assertNotIn('graphics_id_pairs', item)
        self.recorded.write_bytes(b'fake')
        self.assertEqual(self.one()['status'], 'invalid')

    def test_compute(self):
        self.archive.write_bytes(library(
            (5, compute()), (5, compute(root=True)), (3, compute()), (5, b'wrapper'+compute()),
            (5, compute(stage=0)), (5, compute(ver=0x10060)), (5, compute()+b'trailer'),
            (5, compute(ver=0x50070)), (5, compute()[:-1])))
        expected = dict(total=8, raw_sm6=2, compressed=0, incompatible=6,
                        uninspected=0, raw_with_rts0_chunk=1)
        self.assertEqual(self.one()['compute'], expected)
        self.assertEqual(self.scan()['compute'], expected)

    def test_missing_tags_and_truncated_containers(self):
        raw = compute()
        broken = [raw[:i] for i in range(1,len(raw))]
        for name in (b'DXIL', b'PSV0', b'ISG1', b'OSG1'):
            broken.append(raw.replace(name, b'????', 1))
        self.archive.write_bytes(library(*[(5, b) for b in broken]))
        self.assertEqual(self.one()['compute']['incompatible'], len(broken))
        # Exercise size fields and directory offsets after the DXBC magic.
        changed = []
        for pos in range(20, 48, 4):
            blob = bytearray(raw)
            pack_into('<I',blob,pos,0xffffffff)
            changed.append((5, bytes(blob)))
        self.archive.write_bytes(library(*changed))
        self.assertEqual(self.one()['compute']['incompatible'], len(changed))

    def test_no_decompression(self):
        raw = bytearray(library((5, compute())))
        # v2, one entry per array. Only UncompressedSize changes.
        code = 4 + (4+20)*2 + 4+16 + 4
        pack_into('<I', raw, code+12, len(compute())*2)
        self.archive.write_bytes(raw)
        with patch.object(reader, '_compute', side_effect=AssertionError):
            report = self.scan()
        self.assertEqual(report['compute']['compressed'], 1)
        self.assertEqual(report['compute']['raw_sm6'], 0)
        self.assertEqual(report['bytes_read'], len(raw)-len(compute()))

    def test_shared_maps_and_opaque_ids(self):
        entries = [(key(b'v'), 0, b'v-body'), (key(b'p'), 3, b'p-body')]
        maps = [(key(bytes([i])), [key(b'v'), key(b'p')]) for i in range(3)]
        raw = x_maps.encode(entries, maps)
        self.archive.write_bytes(raw)
        self.assertEqual((self.one()['maps'], self.one()['shaders']), (3, 2))
        self.recorded.write_bytes(cache())
        def pairs():
            return next(f['graphics_id_pairs'] for f in self.scan()['files'] if f['kind']=='cache')
        self.assertEqual(pairs(), 2)
        (self.content/'Other.ushaderbytecode').write_bytes(raw)
        self.assertEqual(pairs(), 0)

    def test_broken_tables(self):
        raw = library((5, compute()))
        for size in range(len(raw)):
            self.archive.write_bytes(raw[:size])
            self.assertIn(self.one()['status'], ('invalid', 'unsupported'))
        for pos, value in ((0, 3), (4, -1), (4, 2147483647), (56, 1), (60, 2),
                           (76, 9123), (84, 0), (97, -1), (117, 1)):
            data = bytearray(raw)
            pack_into('<i', data, pos, value)
            self.archive.write_bytes(data)
            self.assertIn(self.one()['status'], ('invalid', 'unsupported'))
        self.archive.write_bytes(raw+b'junk')
        self.assertEqual(self.one()['status'], 'invalid')

    def test_limits(self):
        self.archive.write_bytes(library((5, compute()), (5, compute())))
        with patch.object(reader, 'MAX_COMPUTE', 1):
            report = self.scan()
            self.assertEqual(report['compute']['raw_sm6'], 1)
            self.assertEqual(report['compute']['uninspected'], 1)
        for limit in ('MAX_TABLE', 'MAX_FILES', 'MAX_NAMES', 'MAX_BYTES'):
            with patch.object(reader, limit, 0):
                self.assertEqual(self.scan()['status'], 'blocked')
        with patch.object(reader, 'MAX_RAW', 5):
            self.assertEqual(self.one()['compute']['uninspected'], 2)

    def test_large_non_compute_is_not_read(self):
        raw = bytearray(library((3, b'placeholder')))
        size = 129 << 20
        pack_into('<II', raw, 84, size, size)
        pack_into('<q', raw, 105, size)
        with self.archive.open('wb') as f:
            f.write(raw[:-11])
            f.truncate(len(raw)-11+size)
        report = self.scan()
        self.assertEqual(report['compute']['total'], 0)
        self.assertEqual(report['bytes_read'], len(raw)-11)

    def test_links(self):
        outside = self.home/'external'
        outside.write_bytes(cache())
        os.link(outside, self.recorded)
        self.assertEqual(self.scan()['status'], 'blocked')
        self.recorded.unlink()
        if os.name != 'nt':
            self.recorded.symlink_to(outside)
            self.assertEqual(self.scan()['status'], 'blocked')
            self.recorded.unlink()
        self.folder.rmdir()
        other = self.home/'elsewhere'
        other.mkdir()
        (other/self.recorded.name).write_bytes(cache())
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', 'Windows', str(other)],
                           cwd=self.folder.parent, check=True, stdout=subprocess.DEVNULL)
        else:
            self.folder.symlink_to(other, target_is_directory=True)
        try:
            self.assertEqual(self.scan()['status'], 'blocked')
        finally:
            self.folder.rmdir() if os.name == 'nt' else self.folder.unlink()

    def test_scope_and_cli(self):
        self.assertEqual(reader.scan(self.home)['status'], 'blocked')
        self.assertEqual(reader.scan(Path('Content'))['status'], 'blocked')
        self.assertEqual(reader.scan(self.content/'..'/'Content')['status'], 'blocked')
        paks = self.content/'Paks'
        paks.mkdir()
        for filename in ('ignored.pak', 'ignored.utoc', 'ignored.ucas', self.recorded.name):
            (paks/filename).write_bytes(cache())
        self.assertEqual(self.scan()['status'], 'no-loose-inputs')
        self.archive.write_bytes(library((5, compute())))
        def snapshot():
            return {p.relative_to(self.home): reader.stamp(p.lstat()) for p in self.home.rglob('*')}
        before = snapshot()
        proc = subprocess.run([sys.executable, '-I', '-B', reader.__file__, self.content],
                              cwd=self.home, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(proc.stdout), self.scan())
        self.assertEqual(before, snapshot())

    def test_mutation(self):
        self.archive.write_bytes(library((5, compute())))
        fn = reader._compute
        def replace(blob):
            with self.archive.open('ab') as f:
                f.write(b'changed')
            return fn(blob)
        with patch.object(reader, '_compute', side_effect=replace):
            self.assertEqual(self.scan()['status'], 'blocked')


if __name__ == '__main__':
    unittest.main()
