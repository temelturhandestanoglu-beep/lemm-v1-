"""Transport and report tooling tests. All native-like inputs here are synthetic fixtures."""
import base64
import binascii
import gzip
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

import build_report
from restore_evidence import restore
from synthetic_fixture import Synthetic
from verify import verify_trace

HERE = Path(__file__).resolve().parent


def write_json(path, data):
    path.write_text(json.dumps(data), encoding='utf-8')


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.log, self.out = self.root/'synthetic.log', self.root/'restored'
        source = self.root/'synthetic-tooling-input'
        (source/'smoke').mkdir(parents=True)
        self.source = source
        # Nontrivial deterministic text exercises full and final transport chunks.
        (source/'smoke'/'text.log').write_text(random.Random(3).randbytes(12000).hex(), encoding='ascii')
        (source/'a.json').write_bytes(b'\xef\xbb\xbf{"type":"synthetic tooling fixture"}\r\n')
        (source/'empty.log').write_bytes(b'')
        command = [sys.executable, '-B', str(HERE/'emit_evidence.py'), '--root', str(source)]
        self.lines = subprocess.run(command, check=True, stdout=subprocess.PIPE).stdout.splitlines()

    def set_log(self, lines, prefix=b''):
        self.log.write_bytes(b'\r\n'.join(prefix + line for line in lines) + b'\r\n')

    def test_real_exporter_roundtrip(self):
        self.out.mkdir()
        prefix = b'job\tExport\t2026-11-21T09:00:00.1234567Z '
        self.set_log([b'log preamble', *self.lines, b'ordinary footer'], prefix)
        receipt = restore(self.log, self.out)
        self.assertEqual(receipt['files'], 3)
        for p in self.source.rglob('*'):
            if p.is_file():
                self.assertEqual(p.read_bytes(), (self.out/p.relative_to(self.source)).read_bytes())
        with self.assertRaisesRegex(ValueError, 'Destination'):
            restore(self.log, self.out)

    def test_corruption_or_loss_does_not_modify_output(self):
        self.out.mkdir()
        full = next(i for i, s in enumerate(self.lines) if s.startswith(b'R7_DATA ') and len(s) == 3008)
        original_chunk = self.lines[full]
        first_end = next(i for i, s in enumerate(self.lines) if s.startswith(b'R7_FILE_END '))
        first_header = json.loads(self.lines[0].split(b' ', 1)[1])
        header = lambda rec: b'R7_FILE_BEGIN ' + json.dumps(rec).encode()
        footer = lambda rec: b'R7_EXPORT ' + json.dumps(rec).encode()
        actual_footer = json.loads(self.lines[-1].split(b' ', 1)[1])
        bad_logs = {
            'missing chunk': self.lines[:full]+self.lines[full+1:],
            'duplicate chunk': self.lines[:full]+[original_chunk]+self.lines[full:],
            'swapped chunks': self.lines[:full]+[self.lines[full+1],original_chunk]+self.lines[full+2:],
            'invalid base64': self.lines[:full]+[original_chunk[:-1]+b'#']+self.lines[full+1:],
            'missing footer': self.lines[:-1],
            'repeated footer': self.lines+[self.lines[-1]],
            'footer file count': self.lines[:-1]+[footer(dict(actual_footer,files=9))],
            'footer byte count': self.lines[:-1]+[footer(dict(actual_footer,totalBytes=8))],
            'missing file': self.lines[first_end+1:],
            'wrong file end': self.lines[:first_end]+[b'R7_FILE_END x.log']+self.lines[first_end+1:],
            'duplicate path': self.lines[:first_end+1]+self.lines,
        }
        for key, value in (('sha256','0'*64),('gzipSha256','0'*64),
                           ('bytes',3),('gzipBytes',12),('bytes',512*1024*1024+1)):
            bad_logs[f'{key} {value}'] = [header(dict(first_header, **{key:value})),*self.lines[1:]]
        for name in ('../a.log','/abs.json','a\\b.ppm','x:y.log','a/./x.json',
                     'dev/CON.log','a//b.log','C:/x.log','a.exe'):
            bad_logs[name] = [header(dict(first_header,path=name)), *self.lines[1:]]
        for label, lines in bad_logs.items():
            with self.subTest(label=label):
                self.set_log(lines)
                with self.assertRaises((ValueError, zlib.error, binascii.Error)):
                    restore(self.log, self.out)
                self.assertEqual(list(self.out.iterdir()), [])
        self.assertFalse((self.root/'a.log').exists())

    def test_gzip_bomb_and_concatenated_member(self):
        raw = b'0' * 1000000
        for packed, n in ((gzip.compress(raw), 4), (gzip.compress(raw)+gzip.compress(b''), len(raw))):
            name = 'tool-fixture.log'
            record = dict(path=name, bytes=n, gzipBytes=len(packed), gzipSha256=hashlib.sha256(packed).hexdigest(),
                          sha256=hashlib.sha256(raw[:n]).hexdigest())
            self.set_log([b'R7_FILE_BEGIN '+json.dumps(record).encode(), b'R7_DATA '+base64.b64encode(packed),
                          b'R7_FILE_END '+name.encode(), b'R7_EXPORT '+json.dumps(dict(files=1,totalBytes=n)).encode()])
            with self.assertRaises(ValueError):
                restore(self.log,self.out)
            self.assertFalse(self.out.exists())

    def test_case_collision(self):
        header = json.loads(self.lines[0].split(b' ', 1)[1])
        block = [b'R7_FILE_BEGIN '+json.dumps(dict(header, path='A.json')).encode(),
                 self.lines[1], b'R7_FILE_END A.json']
        self.set_log(block + self.lines)
        with self.assertRaisesRegex(ValueError,'colliding'):
            restore(self.log, self.out)


class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images, self.graphs, self.links = [], [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'img':
            self.images.append(attrs)
        if tag == 'polyline':
            self.graphs.append(attrs['points'].split())
        if tag == 'a':
            self.links.append(attrs['href'])


class ReportTests(unittest.TestCase):
    def test_synthetic_inputs_only(self):
        # The entire fixture and generated HTML live only in this temporary test context.
        with tempfile.TemporaryDirectory(prefix='synthetic-report-tooling-only-') as tmp:
            root = Path(tmp)
            build = dict(production=build_report.PRODUCTION, privateHost=False, physicalGpu=False,
                         workflowCommit='d'*40, workflowRun='123', serverUrl='https://github.com',
                         repository='test-fixture/r7', productionRepository='test-fixture/source',
                         os='Synthetic tooling fixture', sdk='fixture-sdk', compilerVersion='fixture-toolchain')
            write_json(root/'build.json', build)
            write_json(root/'source-pin.json', {'production':build['production']})
            write_json(root/'production-manifest.json', {'revision':build['production'], 'tree':'c49af3c9e85e78e359f692615436037c322a1cac'})
            for name in ('caller-build-command.json','caller-build.log','driver-build-command.json',
                         'driver-build.log','binary-receipts.json'):
                (root/name).write_text('fixture', encoding='utf-8')
            for mode in build_report.MODES:
                directory = root/mode
                directory.mkdir()
                for suffix in ('stderr','stdout'):
                    (directory/f'{mode}.{suffix}.log').touch()
                trace = directory/f'{mode}.jsonl'
                rows = Synthetic(directory, mode).build()
                if mode == 'smoke':
                    # A deliberately arbitrary counter pair proves the values are read from the trace.
                    next(r for r in rows if r['event'] == 'debug')['dxgiDenied'] = 83
                    next(r for r in rows if r['event'] == 'post_destroy_dxgi')['denied'] = 6
                trace.write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8')
                verified = verify_trace(trace, directory, mode)
                write_json(directory/'verification.json', verified)
                proc = dict(mode=mode, schema=1, pid=verified['pid'], exit=0, timeout=False,
                            realWindows=True, warp=True, privateHost=False, actualGame=False, physicalGpu=False,
                            elapsedMs=verified['elapsedMs']+10, limitMs=180000 if mode=='smoke' else 420000)
                write_json(directory/'process.json', proc)
            document = build_report.render(root)
            parser = Structure()
            parser.feed(document)
            self.assertEqual(len(parser.images), 10)
            self.assertEqual([len(points) for points in parser.graphs], [40,40])
            self.assertEqual(set(parser.links), set(build_report.source_urls(build)))
            self.assertIn('https://github.com/test-fixture/r7/blob/' + 'd'*40 + '/ci/game-simulation/source-manifest.json', parser.links)
            self.assertNotIn('https://github.com/test-fixture/source/commit/' + build['production'], parser.links)
            self.assertIn('örnek 2 · nesil 1', document)
            self.assertIn('canlı geri çağrısı bütün zincirlerin yıkımı boyunca etkindi', document)
            self.assertIn('kalan kuyruğun o andaki durumunu', document)
            self.assertIn('önceki D3D12 ileti geçmişi yeniden kurulamaz', document)
            self.assertIn('Cihazın son referansı bırakılırken', document)
            self.assertIn('filtre dışı 83 → 6', document)
            self.assertIn('sayaçlarında düşüş görülmedi', document)
            self.assertIn('id="pair-switch" hidden', document)
            for mult in range(2, 7):
                self.assertIn(f'<option value="{mult}">{mult}×</option>', document)
                self.assertIn(f'<div class="pairgroup" data-mult="{mult}">', document)
            for attrs in parser.images:
                self.assertIn('kare',attrs['alt'])
                prefix, payload = attrs['src'].split(',')
                self.assertEqual(prefix, 'data:image/png;base64')
                png = base64.b64decode(payload, validate=True)
                self.assertEqual(png[:8],b'\x89PNG\r\n\x1a\n')
                width,height = struct.unpack('>II', png[16:24])
                self.assertEqual([int(attrs['width']),int(attrs['height'])], [width,height])
            # Decode one embedded full PNG and compare every RGB byte to its original PPM.
            path = root/'smoke'/'capture-A-g1-f1-s-1.ppm'
            pix = b''.join(b'\0'+bytes(map(int,line.split())) for line in path.read_bytes().splitlines()[3:])
            png = base64.b64decode(parser.images[0]['src'].split(',')[1])
            idat_size = struct.unpack('>I',png[33:37])[0]
            self.assertEqual(zlib.decompress(png[41:41+idat_size]), pix)
            recorded = build_report.read_json(root/'smoke'/'verification.json')
            write_json(root/'smoke'/'verification.json', dict(recorded, groups=recorded['groups']+1))
            with self.assertRaisesRegex(ValueError, 'verification differs'):
                build_report.render(root)
            write_json(root/'smoke'/'verification.json',recorded)
            path.unlink()
            with self.assertRaises((ValueError,FileNotFoundError)):
                build_report.render(root)


if __name__ == '__main__':
    unittest.main()
