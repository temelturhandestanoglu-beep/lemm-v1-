#!/usr/bin/env python3
"""Reject a stale or altered runtime Smooth shader, including its source closure."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools/build-f5-smooth-shader.py'


class RuntimeShaderIdentity(unittest.TestCase):
    def setUp(self):
        self.assertTrue(TOOL.is_file(), 'runtime Smooth source/bytecode verification is missing')
        spec = importlib.util.spec_from_file_location('f5_smooth_generator163', TOOL)
        self.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.tool)

    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        for row in self.tool.source_manifest(ROOT):
            target = root / row['path']
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / row['path'], target)
        for relative in (self.tool.HEADER, self.tool.MANIFEST, self.tool.DRIVER_SOURCE):
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        return root

    def test_current_runtime_shader_matches_complete_source_and_sm5(self):
        metadata, bytecode = self.tool.read_checked(ROOT)
        self.assertEqual(metadata['profile'], 'cs_5_0')
        self.assertEqual(metadata['entrypoint'], 'Smooth')
        self.assertEqual(self.tool.dxbc_profile(bytecode), 0x50050)

    def test_match_receipt_checks_the_match_array(self):
        root = self.fixture()
        manifest = self.tool.manifest_path('Match')
        shutil.copyfile(ROOT / manifest, root / manifest)
        metadata, blob = self.tool.read_checked(root, 'Match')
        self.assertEqual(metadata['entrypoint'], 'Match')
        self.assertEqual(self.tool.dxbc_profile(blob), 0x50050)
        header = root / self.tool.HEADER
        prefix, suffix = header.read_text().split('inline constexpr unsigned char OpticalFlow_Match[]')
        header.write_text(prefix + 'inline constexpr unsigned char OpticalFlow_Match[]' + suffix.replace('0x44', '0x45', 1))
        with self.assertRaisesRegex(RuntimeError, 'bytecode|DXBC'):
            self.tool.read_checked(root, 'Match')
        self.tool.read_checked(root)

    def test_changed_included_source_is_rejected(self):
        for row in self.tool.source_manifest(ROOT):
            root = self.fixture()
            path = root / row['path']
            path.write_bytes(path.read_bytes() + b'\n// stale source\n')
            with self.subTest(path=row['path']), self.assertRaisesRegex(RuntimeError, 'source'):
                self.tool.read_checked(root)

    def test_changed_embedded_bytecode_is_rejected(self):
        root = self.fixture()
        path = root / self.tool.HEADER
        text = path.read_text()
        start = text.index('inline constexpr unsigned char OpticalFlow_Smooth[]')
        prefix, rest = text[:start], text[start:]
        path.write_text(prefix + rest.replace('0x44', '0x45', 1))
        with self.assertRaisesRegex(RuntimeError, 'bytecode|DXBC'):
            self.tool.read_checked(root)

    def test_changed_compiler_host_source_is_rejected(self):
        root = self.fixture()
        path = root / self.tool.DRIVER_SOURCE
        path.write_bytes(path.read_bytes() + b'\n// changed compiler host\n')
        with self.assertRaisesRegex(RuntimeError, 'compiler source'):
            self.tool.read_checked(root)

    def test_metadata_cannot_claim_another_entry_profile_or_compiler(self):
        for key, value in [('profile', 'cs_6_0'), ('entrypoint', 'Match'), ('compiler', {})]:
            root = self.fixture()
            path = root / self.tool.MANIFEST
            data = json.loads(path.read_text()); data[key] = value
            path.write_text(json.dumps(data))
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                self.tool.read_checked(root)

    def test_truncated_container_and_changed_shader_model_are_rejected(self):
        _, bytecode = self.tool.read_checked(ROOT)
        with self.assertRaisesRegex(RuntimeError, 'DXBC'):
            self.tool.dxbc_profile(bytecode[:-4])
        import struct
        changed = bytearray(bytecode)
        for index in range(struct.unpack_from('<I', changed, 28)[0]):
            offset = struct.unpack_from('<I', changed, 32 + index * 4)[0]
            if changed[offset:offset+4] in (b'SHDR', b'SHEX'):
                struct.pack_into('<I', changed, offset + 8, 0x50060)
        with self.assertRaisesRegex(RuntimeError, 'SM5'):
            self.tool.dxbc_profile(changed)


if __name__ == '__main__':
    unittest.main()
