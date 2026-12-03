#!/usr/bin/env python3
"""Check fork display/PE version contracts without building any product role."""
from __future__ import annotations
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest


def load(path):
    spec = importlib.util.spec_from_file_location('release115_pe_version', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def block(key, value=b'', kind=0, children=()):
    data = bytearray(struct.pack('<HHH', 0, len(value) // 2 if kind else len(value), kind))
    data += (key + '\0').encode('utf-16le')
    data += b'\0' * (-len(data) % 4)
    data += value
    for child in children:
        data += b'\0' * (-len(data) % 4)
        data += child
    struct.pack_into('<H', data, 0, len(data))
    return bytes(data)


def image(bits=64, numeric=(1, 1, 7, 3), label='1.1.7.3', product_label=None, with_resource=True, padding=b''):
    """Independent minimal parser fixture, never an executable product payload."""
    major, minor, patch, build = numeric
    hi, lo = major << 16 | minor, patch << 16 | build
    fixed = struct.pack('<13I', 0xFEEF04BD, 0x10000, hi, lo, hi, lo, 0x3F, 0, 0x40004, 2, 0, 0, 0)
    strings = [block('FileVersion', (label + '\0').encode('utf-16le'), 1),
               block('ProductVersion', ((label if product_label is None else product_label) + '\0').encode('utf-16le'), 1)]
    tree = block('VS_VERSION_INFO', fixed, children=[block('StringFileInfo', children=[block('040904b0', children=strings)])])
    section = bytearray(88)
    for offset in (0, 24, 48):
        struct.pack_into('<HH', section, offset + 12, 0, 1)
    struct.pack_into('<II', section, 16, 16 if with_resource else 10, 0x80000000 | 24)
    struct.pack_into('<II', section, 40, 1, 0x80000000 | 48)
    struct.pack_into('<II', section, 64, 1033, 72)
    struct.pack_into('<IIII', section, 72, 0x1000 + len(section), len(tree) + len(padding), 0, 0)
    section += tree + padding
    raw_size = (len(section) + 511) & ~511
    section += b'\0' * (raw_size - len(section))
    data = bytearray(512)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 60, 128)
    data[128:132] = b'PE\0\0'
    optional_size = 224 if bits == 32 else 240
    struct.pack_into('<HHIIIHH', data, 132, 0x14C if bits == 32 else 0x8664, 1, 0, 0, 0, optional_size, 0x2000)
    optional = 152
    struct.pack_into('<H', data, optional, 0x10B if bits == 32 else 0x20B)
    directories = optional + (96 if bits == 32 else 112)
    struct.pack_into('<I', data, directories - 4, 16)
    struct.pack_into('<II', data, directories + 16, 0x1000, len(section))
    table = optional + optional_size
    data[table:table + 8] = b'.rsrc\0\0\0'
    struct.pack_into('<IIII', data, table + 8, len(section), 0x1000, raw_size, 512)
    return bytes(data + section)


class VersionTests(unittest.TestCase):
    repo = reference = out = helper = None

    def put(self, name, data):
        path = self.out / name
        path.write_bytes(data)
        return path

    def test_pe32_and_pe32plus_versions(self):
        expected = self.helper.read_version(self.repo)
        self.assertEqual(expected, {'text': '1.1.7.3', 'fixed': [1, 1, 7, 3]})
        for bits in (32, 64):
            record = self.helper.verify_pe(self.put(f'parser-{bits}.bin', image(bits)), expected)
            self.assertTrue(record['verified'])
            self.assertEqual(record['resource_count'], 1)

    def test_wrong_fixed_or_string_version_is_rejected(self):
        expected = self.helper.read_version(self.repo)
        for name, data in [('old-fixed', image(numeric=(10, 0, 0, 1))),
                           ('old-text', image(label='1.1')),
                           ('mixed-product', image(product_label='2.3.6')),
                           ('nonzero-padding', image(padding=b'BAD!')),
                           ('absent-resource', image(with_resource=False) + 'FileVersion 1.1.7.3'.encode('utf-16le'))]:
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                self.helper.verify_pe(self.put(name + '.bin', data), expected)

    def test_msvc_resource_padding_is_accepted(self):
        record = self.helper.verify_pe(self.put('msvc-padding.bin', image(padding=b'\0' * 4)),
                                       self.helper.read_version(self.repo))
        self.assertTrue(record['verified'])

    def test_malformed_resource_cannot_be_accepted_by_string_search(self):
        data = bytearray(image())
        struct.pack_into('<I', data, 512 + 72, 0xFFFFFFF0)
        with self.assertRaises(RuntimeError):
            self.helper.verify_pe(self.put('bad-rva.bin', data), self.helper.read_version(self.repo))

    def test_resource_generation_records_every_version_input(self):
        plan = self.helper.prepare_resource(self.repo, self.out / 'resource', 'fixture.dll',
                                            'Lemmylevni metadata fixture', 'dll', '/fixture/llvm-rc', [])
        self.assertEqual(set(plan['source_sha256']), {self.helper.HEADER, self.helper.HELPER, self.helper.TEMPLATE})
        for name, digest in plan['source_sha256'].items():
            self.assertEqual(hashlib.sha256((self.repo / name).read_bytes()).hexdigest(), digest)
        text = (self.out / 'resource/fixture.dll.version.rc').read_text()
        self.assertNotIn('@', text)
        self.assertIn('FILEVERSION VER_FILE_VERSION', text)
        self.assertIn('VALUE "ProductVersion", VER_FORK_VERSION', text)

    def test_menu_log_and_upstream_version_use_actual_header(self):
        body = (self.repo / 'OptiScaler/BuildInfo.cpp').read_text()
        body = body.replace('#include "pch.h"', '').replace('#include "BuildInfo.h"', '')
        menu_path = self.repo / 'OptiScaler/menu/menu_common.cpp'
        if not menu_path.is_file():
            menu_path = self.reference / 'OptiScaler/menu/menu_common.cpp'
        menu = re.search(r'static constexpr const char\* kMenuTitleName = [^;]+;', menu_path.read_text()).group()
        source = '#define _DEBUG\n#include <cstdio>\n' + body + '\n' + menu + '\n'
        source += '''int main() {
    unsigned file[] = {VER_FILE_VERSION};
    unsigned product[] = {VER_PRODUCT_VERSION};
    std::printf("menu=%s\\nlog=%s\\npe-text=%s\\nfile=%u.%u.%u.%u\\nproduct=%u.%u.%u.%u\\nupstream=%u.%u.%u\\n",
        kMenuTitleName, BuildInfo::ProductVersion(), VER_PRODUCT_VERSION_STR,
        file[0],file[1],file[2],file[3],product[0],product[1],product[2],product[3],
        VER_MAJOR_VERSION,VER_MINOR_VERSION,VER_HOTFIX_VERSION);
}
'''
        cpp = self.out / 'display.cpp'
        cpp.write_text(source)
        command = ['c++', '-std=c++20', '-I' + str(self.repo / 'OptiScaler'), str(cpp), '-o', str(self.out / 'display')]
        compiled = subprocess.run(command, capture_output=True, text=True)
        (self.out / 'display-compile.log').write_text(compiled.stdout + compiled.stderr)
        self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
        run = subprocess.run([str(self.out / 'display')], capture_output=True, text=True)
        (self.out / 'display-run.log').write_text(run.stdout + run.stderr)
        (self.out / 'display-command.json').write_text(json.dumps(command, indent=2) + '\n')
        self.assertEqual(run.returncode, 0)
        values = dict(line.split('=', 1) for line in run.stdout.splitlines())
        self.assertEqual(values['menu'], 'Lemmylevni 1.1.7.3')
        self.assertTrue(values['log'].startswith('1.1.7.3-lemmylevni (Debug)'))
        self.assertNotIn('base-r5-hf7', values['log'])
        self.assertEqual(values['pe-text'], '1.1.7.3')
        self.assertEqual(values['file'], '1.1.7.3')
        self.assertEqual(values['product'], '1.1.7.3')
        self.assertEqual(values['upstream'], '10.0.0')

    def test_build_recipes_remain_valid_python(self):
        for name in ['packaging/h025/rebuild/build-optiscaler-cross.py',
                     'packaging/h025/rebuild/build-mochizuki-cross.py', 'tools/build-mochizuki-native-cross.py',
                     'tools/build-dx9-host-cross.py', 'tools/build-dxgi-proxy-cross.py',
                     'tools/build-nr-replay-cross.py', 'packaging/v236/carrier.py']:
            with self.subTest(name=name):
                ast.parse((self.repo / name).read_text(), filename=name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--reference-repo', type=Path, help='Read unchanged menu source while testing a scratch patch overlay')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo) or out.exists():
        parser.error('--out must be new and outside the source tree')
    out.mkdir(parents=True)
    VersionTests.repo = repo
    VersionTests.reference = args.reference_repo.resolve() if args.reference_repo else repo
    VersionTests.out = out
    VersionTests.helper = load(repo / 'tools/pe_version.py')
    with (out / 'tests.log').open('w') as log:
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(VersionTests))
    print((out / 'tests.log').read_text(), end='')
    report = {'schema': 1, 'passed': result.wasSuccessful(), 'tests': result.testsRun,
              'failures': len(result.failures), 'errors': len(result.errors), 'skipped': len(result.skipped),
              'source_sha256': VersionTests.helper.source_hashes(repo, VersionTests.helper.TEMPLATE),
              'product_roles_built': False, 'windows_executed': False, 'gpu_executed': False,
              'scope': 'CPU parser fixtures and actual display/header compilation; final product PE files are checked by each clean builder.'}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    raise SystemExit(main())
