#!/usr/bin/env python3
"""Exercise the shader build gate using the real DXC and immutable source fixtures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / 'tools/build-nr-source-detail-shader.py'
OPTIONS = None


class ShaderBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = OPTIONS.dxc if OPTIONS else None
        compiler = compiler or os.environ.get('NR_SOURCE_DETAIL_DXC') or shutil.which('dxc')
        if not compiler:
            raise unittest.SkipTest('A real DXC is required; pass --dxc or set NR_SOURCE_DETAIL_DXC.')
        cls.dxc = str(Path(compiler).resolve())

    def setUp(self):
        self.temporary = None
        if OPTIONS and OPTIONS.out:
            self.work = OPTIONS.out.resolve() / self._testMethodName
            self.work.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory(prefix='nr-shader-build-')
            self.work = Path(self.temporary.name)
        self.inputs = self.work / 'inputs'
        self.inputs.mkdir()
        self.source = self.inputs / 'NrSourceDetail.hlsl'
        self.core = self.inputs / 'NrSourceDetailCore.h'
        self.header = self.inputs / 'NrSourceDetailShader.h'
        self.core.write_text('static const float DetailValue = 0.25;\n', encoding='utf-8')
        self.source.write_text('#include "NrSourceDetailCore.h"\n'
                               'RWTexture2D<float4> outputTexture : register(u0);\n'
                               '[numthreads(8,8,1)] void main(uint3 id : SV_DispatchThreadID) {\n'
                               ' outputTexture[id.xy] = float4(DetailValue, 0.5, 0.75, 1.0);\n}\n', encoding='utf-8')
        self.records = []

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def run_gate(self, label, *arguments, source=None):
        destination = self.work / label
        command = [sys.executable, str(GENERATOR), '--source', str(source or self.source),
                   '--dxc', self.dxc, '--header', str(self.header), '--out', str(destination), *arguments]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        (self.work / (label + '.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
        self.records.append({'command': command, 'exit_code': result.returncode})
        (self.work / 'invocations.json').write_text(json.dumps(self.records, indent=2) + '\n', encoding='utf-8')
        return result, destination

    def generate(self):
        result, destination = self.run_gate('generate')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        generated = destination / 'NrSourceDetailShader.h'
        self.assertTrue(generated.is_file(), 'Successful generation must publish the compiled header')
        self.header.write_bytes(generated.read_bytes())
        return generated

    def test_same_source_builds_identical_header_at_different_paths(self):
        # Break caught: absolute source/output paths or timestamps leaking into shipped bytecode/header.
        original = self.generate().read_bytes()
        duplicate = self.work / 'duplicate'
        duplicate.mkdir()
        for path in (self.source, self.core):
            shutil.copyfile(path, duplicate / path.name)
        result, destination = self.run_gate('second', source=duplicate / self.source.name)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(original, (destination / 'NrSourceDetailShader.h').read_bytes())

    def test_check_accepts_current_header_without_mutating_inputs(self):
        # Break caught: the check path rebuilding a stale checked-in artifact or changing source files.
        self.generate()
        before = {p.name: p.read_bytes() for p in self.inputs.iterdir()}
        result, destination = self.run_gate('check', '--check')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.inputs.iterdir()})
        receipt = json.loads((destination / 'build-result.json').read_text())
        self.assertTrue(receipt['passed'])
        self.assertTrue(receipt['compiled'])
        self.assertTrue(receipt['checked_header_matches'])

    def test_check_rejects_changed_hlsl_without_replacing_header(self):
        # Break caught: checking only bytecode while ignoring stale source provenance.
        self.generate()
        checked = self.header.read_bytes()
        self.source.write_text(self.source.read_text() + '// source changed\n')
        result, _ = self.run_gate('stale-hlsl', '--check')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('source', (result.stdout + result.stderr).lower())
        self.assertEqual(checked, self.header.read_bytes())

    def test_source_check_rejects_changed_included_core(self):
        # Break caught: fingerprinting only the top-level .hlsl while an included production core changed.
        self.generate()
        self.core.write_text('static const float DetailValue = 0.50;\n')
        result, _ = self.run_gate('stale-core', '--verify-source')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('source', (result.stdout + result.stderr).lower())

    def test_source_check_rejects_modified_embedded_bytecode(self):
        # Break caught: accepting a source hash while shipping corrupted/different bytecode.
        self.generate()
        text = self.header.read_text()
        self.assertIn('0x44, 0x58, 0x42, 0x43', text)  # Independently known DXBC container signature.
        self.header.write_text(text.replace('0x44, 0x58, 0x42, 0x43', '0x45, 0x58, 0x42, 0x43', 1))
        result, _ = self.run_gate('bad-bytecode', '--verify-source')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('bytecode', (result.stdout + result.stderr).lower())

    def test_production_shader_matches_checked_header(self):
        # Break caught: fixture coverage passing while the real shipped HLSL or
        # bytecode is missing, stale, or rejected by the production compiler.
        destination = self.work / 'production'
        command = [sys.executable, str(GENERATOR), '--dxc', self.dxc,
                   '--out', str(destination), '--check']
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        (self.work / 'production.log').write_text(result.stdout + result.stderr, encoding='utf-8')
        self.records.append({'command': command, 'exit_code': result.returncode})
        (self.work / 'invocations.json').write_text(json.dumps(self.records, indent=2) + '\n', encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = json.loads((destination / 'build-result.json').read_text())
        self.assertTrue(receipt['compiled'])
        self.assertTrue(receipt['source_unchanged'])
        self.assertTrue(receipt['checked_header_matches'])

    def test_invalid_hlsl_does_not_publish_header(self):
        # Break caught: ignored DXC failures or publishing a prior successful header after failure.
        self.source.write_text('[numthreads(8,8,1)] void main() { invalid hlsl; }\n')
        result, destination = self.run_gate('invalid')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((destination / 'NrSourceDetailShader.h').exists())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dxc', type=Path)
    parser.add_argument('--out', type=Path)
    OPTIONS, remaining = parser.parse_known_args()
    if OPTIONS.out:
        OPTIONS.out.mkdir(parents=True, exist_ok=True)
    unittest.main(argv=[sys.argv[0], *remaining])
