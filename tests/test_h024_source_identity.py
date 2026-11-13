"""Exercise actual host identity production/verification; no Windows DLL or GPU.

Regressions: a compiled header outside OptiScaler must change both identities
and the pre/post-build snapshot; producer and verifier must agree byte-for-byte.
"""
from pathlib import Path
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PWSH = os.environ.get('H024_PWSH', 'pwsh')
spec = importlib.util.spec_from_file_location(
    'h024_verifier', ROOT / 'packaging/h024/rebuild-tools/verify-h024-build.py')
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


class HostSourceIdentity(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'source'
        self.root.mkdir()
        self.write('OptiScaler/probe.cpp', b'// host source\n')
        script = self.root / 'tools/write-amd-graphics-source-id.ps1'
        script.parent.mkdir()
        shutil.copy2(ROOT / 'tools/write-amd-graphics-source-id.ps1', script)
        self.header = Path(self.temp.name) / 'generated/identity.h'

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def run_identity(self):
        return subprocess.run([
            PWSH, '-NoProfile', '-File',
            str(self.root / 'tools/write-amd-graphics-source-id.ps1'),
            '-ProjectDirectory', str(self.root / 'OptiScaler'),
            '-OutputPath', str(self.header)], capture_output=True, text=True)

    def identity(self):
        run = self.run_identity()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        match = re.search(r'#define AMD_GRAPHICS_SOURCE_ID "([^"]+)"', self.header.read_text())
        self.assertIsNotNone(match)
        return match[1]

    def compile_groups(self):
        code = Path(self.temp.name) / 'groups.cpp'
        code.write_text('#include "nr_fast.hpp"\n#include <cstdio>\n'
                        'int main(){std::printf("%u",nr::fast::groups(17));}\n')
        executable = Path(self.temp.name) / 'groups'
        run = subprocess.run(['g++', '-std=c++17', '-I' + str(
            self.root / 'third_party/mochizuki/windows/src/core'),
            str(code), '-o', str(executable)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return subprocess.check_output([str(executable)], text=True)

    def test_compiled_mochi_header_mutation_changes_snapshot_and_identities(self):
        # This is the actual production header, copied only into a private tree.
        name = 'third_party/mochizuki/windows/src/core/nr_fast.hpp'
        original = (ROOT / name).read_bytes()
        needle = b'inline uint32_t groups(uint32_t n) { return (n + 15) / 16; }'
        self.assertEqual(original.count(needle), 1)
        header = self.write(name, original)
        before_files = verifier.source_files(self.root)
        before_ps = self.identity()
        self.assertEqual(self.compile_groups(), '2')
        header.write_bytes(original.replace(needle, needle.replace(b'+ 15', b'+ 31')))
        after_files = verifier.source_files(self.root)
        after_ps = self.identity()
        self.assertEqual(self.compile_groups(), '3')
        with self.subTest(component='pre/post-build source snapshot'):
            self.assertNotEqual(before_files, after_files)
            self.assertIn(name, before_files)
        with self.subTest(component='PowerShell embedded identity producer'):
            self.assertNotEqual(before_ps, after_ps)
        with self.subTest(component='Python embedded identity verifier'):
            self.assertNotEqual(verifier.source_identity(before_files, 'unknown'),
                                verifier.source_identity(after_files, 'unknown'))
        self.assertEqual(before_ps, verifier.source_identity(before_files, 'unknown'))
        self.assertEqual(after_ps, verifier.source_identity(after_files, 'unknown'))

    def test_root_onnx_header_mutation_changes_snapshot_and_identities(self):
        header = self.write('third_party/onnxruntime/api.h', b'const int api = 1;\n')
        before_files, before_ps = verifier.source_files(self.root), self.identity()
        header.write_bytes(b'const int api = 2;\n')
        after_files, after_ps = verifier.source_files(self.root), self.identity()
        with self.subTest(component='source snapshot'):
            self.assertNotEqual(before_files, after_files)
        with self.subTest(component='PowerShell producer'):
            self.assertNotEqual(before_ps, after_ps)
        with self.subTest(component='Python verifier'):
            self.assertNotEqual(verifier.source_identity(before_files, 'unknown'),
                                verifier.source_identity(after_files, 'unknown'))
        self.assertEqual(after_ps, verifier.source_identity(after_files, 'unknown'))

    def test_distinct_root_content_swap_changes_both_executed_identities(self):
        # v25 admits both paths using injective repository-relative keys.
        # The former rejection contract is intentionally superseded; swapping
        # their bytes must never retain either producer or consumer identity.
        snapshots, identities = [], []
        for project, vendor in ((b'first', b'second'), (b'second', b'first')):
            self.write('OptiScaler/third_party/api.h', project)
            self.write('third_party/api.h', vendor)
            files = verifier.source_files(self.root)
            snapshots.append(files)
            produced = self.identity()
            consumed = verifier.source_identity(files, 'unknown')
            self.assertEqual(produced, consumed)
            identities.append(produced)
        self.assertNotEqual(snapshots[0], snapshots[1])
        self.assertNotEqual(identities[0], identities[1])

    def test_producer_consumer_contract_uses_ordinal_paths_and_existing_exclusions(self):
        included = [
            ('OptiScaler/UPPER.H', b'upper'),
            ('third_party/api.h', b'vendor header'),
            ('third_party/\U00010000.hpp', b'non-BMP'),
            ('third_party/\ue000.hpp', b'BMP'),
        ]
        for name, data in included:
            self.write(name, data)
        for name in ('OptiScaler/obj/temp.h', 'OptiScaler/resource_build_1.h',
                     'third_party/Release/temp.h', 'third_party/obj/temp.h',
                     'third_party/resource_build_1.h', 'third_party/data.bin',
                     'external/sdk.h'):
            self.write(name, b'not in host identity')
        # Independent literal manifest order: .NET Ordinal compares UTF-16 units.
        rows = [('OptiScaler/UPPER.H', b'upper'), ('OptiScaler/probe.cpp', b'// host source\n'),
                ('third_party/api.h', b'vendor header'),
                ('third_party/\U00010000.hpp', b'non-BMP'),
                ('third_party/\ue000.hpp', b'BMP'),
                ('tools/write-amd-graphics-source-id.ps1',
                 (self.root / 'tools/write-amd-graphics-source-id.ps1').read_bytes())]
        manifest = '\n'.join(name + ':' + hashlib.sha256(data).hexdigest() for name, data in rows)
        expected = 'unknown+host-src-' + hashlib.sha256(manifest.encode()).hexdigest()
        self.assertEqual(self.identity(), expected)
        self.assertEqual(verifier.source_identity(verifier.source_files(self.root), 'unknown'), expected)
        previous = self.header.stat().st_mtime_ns
        self.assertEqual(self.identity(), expected)
        self.assertEqual(self.header.stat().st_mtime_ns, previous)


if __name__ == '__main__':
    unittest.main()
