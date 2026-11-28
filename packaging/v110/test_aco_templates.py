"""Exercise the package assembler's cooperative-matrix coverage check."""
from argparse import Namespace
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('test_mochi110_aco_builder', HERE / 'build.py')
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def spirv(*instructions):
    words = [0x07230203, 0x00010300, 0, 1, 0]
    for opcode, operands in instructions:
        words.append(((1 + len(operands)) << 16) | opcode)
        words.extend(operands)
    return struct.pack(f'<{len(words)}I', *words)


class AcoTemplates(unittest.TestCase):
    def inputs(self, root):
        repo, official = root / 'source', root / 'official'
        (repo / 'provenance').mkdir(parents=True)
        data = official / 'dlssnr-amd'
        for name in ('aco/shaders', 'aco/int4/shaders', 'shaders/temporal'):
            (data / name).mkdir(parents=True)
        (data / 'aco/shell-aliases.txt').write_text('g_network.spv g_template.spv\n')
        (data / 'aco/int4/shell-aliases.txt').write_text('g_network.spv g_int4_template.spv\n')
        for name in ('aco/shaders/g_network.spv', 'aco/int4/shaders/g_network.spv'):
            (data / name).write_bytes(spirv((17, [6022])))
        (data / 'shaders/g_template.spv').write_bytes(spirv((17, [1])))
        files = {path.relative_to(official).as_posix():
                 dict(bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
                 for path in official.rglob('*') if path.is_file()}
        assets = dict(upstream_commit=builder.c.UPSTREAM_COMMIT,
                      legacy104=dict(baseline_revision=builder.c.BASE_REVISION, files={}), files=files)
        (repo / 'provenance/mochi110-assets.json').write_text(json.dumps(assets))
        args = Namespace(repo=repo, official=official, baseline=root / 'baseline', out=root / 'out',
                         core_build=root / 'core', nr_build=root / 'nr', native_build=root / 'native', tests=root / 'cpu')
        return data, args

    def assert_missing_carrier_rejected(self, args):
        # The locked inventory has no INT4 template. The earlier file/hash
        # loop accepts each locked file, so the assembler must reject here.
        with patch.object(builder.identity, 'source_snapshot', return_value={}), \
             patch.object(builder.subprocess, 'check_output', return_value=b''), \
             patch.object(builder.c, 'source_delta', return_value=[]), \
             patch.object(builder.c, 'verify_baseline', return_value={}), \
             patch.object(builder, 'feature_gate', return_value={}), \
             patch.object(builder, 'validate_build', side_effect=RuntimeError('reached build validation')):
            with self.assertRaisesRegex(RuntimeError, r'cooperative-matrix.*aco/int4/shaders/g_network\.spv'):
                builder.assemble(args)

    def test_assemble_rejects_locked_int4_input_without_its_own_carrier(self):
        with TemporaryDirectory() as temporary:
            _, args = self.inputs(Path(temporary))
            self.assert_missing_carrier_rejected(args)

    def test_assemble_rejects_carrier_present_only_in_donor(self):
        with TemporaryDirectory() as temporary:
            data, args = self.inputs(Path(temporary))
            # Written after the lock was created, so this won't ship.
            (data / 'shaders/g_int4_template.spv').write_bytes(spirv((17, [1])))
            self.assert_missing_carrier_rejected(args)

    def test_exact_carriers_and_record_standin_are_accepted(self):
        with TemporaryDirectory() as temporary:
            data, _ = self.inputs(Path(temporary))
            (data / 'shaders/g_int4_template.spv').write_bytes(spirv((17, [1])))
            (data / 'aco/int4/shaders/g_noncooperative.spv').write_bytes(spirv((17, [1])))
            payload = b'nr-aco-record 0123456789abcdef\0'
            payload += bytes(-len(payload) % 4)
            words = struct.unpack(f'<{len(payload) // 4}I', payload)
            (data / 'aco/int4/shaders/g_standin.spv').write_bytes(spirv((17, [6022]), (330, words)))
            installed = {path.relative_to(data.parent).as_posix() for path in data.rglob('*') if path.is_file()}
            result = builder.aco_templates.verify_native_templates(data, installed, builder.require)
            self.assertEqual(result['checked_cooperative_kernels'], 2)
            self.assertEqual(result['record_standins'], 1)
