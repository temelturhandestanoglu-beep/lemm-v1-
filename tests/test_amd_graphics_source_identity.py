#!/usr/bin/env python3
"""Exercise the real PowerShell generator and the release verifier together.

Example (no Windows/GPU execution):
  python tests/test_amd_graphics_source_identity.py --verifier PATH_TO_VERIFY_H024_BUILD \
      --pwsh /path/to/pwsh --cxx /path/to/g++ --out /path/to/new-evidence

All fixture copies, generated headers, CPU executables and command evidence stay
under --out. unittest discovery locates the packaged rebuild/h024 verifier or
the sibling rebuild-tools verifier, and creates self-cleaning fixtures beside
the source checkout. PowerShell and a C++ compiler must be on PATH; discovery
skips this integration class if its optional tools/verifier are unavailable.
The original source and caller's Git configuration are read-only.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = 'tools/write-amd-graphics-source-id.ps1'
FAST = 'third_party/mochizuki/windows/src/core/nr_fast.hpp'
NATIVE = 'third_party/mochizuki/windows/src/core/nr_native_plan.hpp'
OPTIONS = None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class SourceIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if OPTIONS is not None:
            cls.options = OPTIONS
        else:
            candidates = (ROOT / 'rebuild/h024/verify-h024-build.py',
                          ROOT.parent / 'rebuild-tools/verify-h024-build.py')
            verifier = next((path for path in candidates if path.is_file()), None)
            pwsh = shutil.which('pwsh')
            cxx = shutil.which('g++') or shutil.which('clang++')
            if verifier is None or not pwsh or not cxx:
                raise unittest.SkipTest('Source identity integration requires the H024 verifier, pwsh and g++/clang++')
            temporary = tempfile.TemporaryDirectory(prefix='source-identity-test-', dir=ROOT.parent)
            cls.addClassCleanup(temporary.cleanup)
            cls.options = argparse.Namespace(verifier=verifier, pwsh=pwsh, cxx=cxx,
                                             out=Path(temporary.name))
        cls.api = runpy.run_path(str(cls.options.verifier.resolve()))

    def setUp(self):
        self.directory = self.options.out / self._testMethodName
        self.directory.mkdir(parents=True)
        self.repo = self.directory / 'fixture [source] with spaces'
        (self.repo / 'OptiScaler').mkdir(parents=True)
        self.put(GENERATOR, (ROOT / GENERATOR).read_bytes())
        self.output = self.directory / 'generated/amd_graphics_source_id.h'
        self.commands = []
        self.observations = {}

    def tearDown(self):
        record = {'commands': self.commands, 'observations': self.observations,
                  'windows_executed': False, 'gpu_executed': False}
        (self.directory / 'evidence.json').write_text(json.dumps(record, indent=2) + '\n')

    def put(self, relative, content):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode('utf-8') if isinstance(content, str) else content)
        return path

    def run_command(self, argv, success=True):
        command = [str(value) for value in argv]
        result = subprocess.run(command, cwd=self.directory, capture_output=True, text=True)
        self.commands.append({'argv': command, 'cwd': str(self.directory),
                              'returncode': result.returncode,
                              'stdout': result.stdout, 'stderr': result.stderr})
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def generate(self, success=True):
        result = self.run_command([self.options.pwsh, '-NoProfile', '-File', self.repo / GENERATOR,
                                   '-ProjectDirectory', self.repo / 'OptiScaler/.',
                                   '-OutputPath', self.output], success=success)
        if not success:
            return result
        match = re.search(r'#define AMD_GRAPHICS_SOURCE_ID "([^"]+)"', self.output.read_text())
        self.assertIsNotNone(match)
        return match[1]

    def identities(self, label):
        files = self.api['source_files'](self.repo)
        powershell = self.generate()
        revision = powershell.split('+host-src-')[0]
        python = self.api['source_identity'](files, revision)
        self.assertEqual(python, powershell, 'Python and actual PowerShell disagree')
        self.observations[label] = {'python': python, 'powershell': powershell, 'files': files}
        return files, powershell

    def test_actual_fast_mutation_changes_snapshot_and_executed_identity(self):
        self.put(FAST, (ROOT / FAST).read_bytes())
        self.put('OptiScaler/probe.cpp', '#include "../' + FAST + '"\n'
                 '#include "amd_graphics_source_id.h"\n#include <iostream>\n'
                 'int main() { std::cout << nr::fast::Settings{}.passes << "\\n"'
                 ' << AMD_GRAPHICS_SOURCE_ID << "\\n"; }\n')
        outcomes = []
        for label in ('before', 'after'):
            if label == 'after':
                path = self.repo / FAST
                original = path.read_bytes()
                self.assertEqual(original.count(b'float passes = 2.f;'), 1)
                path.write_bytes(original.replace(b'float passes = 2.f;', b'float passes = 3.f;'))
            files, identity = self.identities(label)
            exe = self.directory / ('probe-' + label)
            self.run_command([self.options.cxx, '-std=c++17', self.repo / 'OptiScaler/probe.cpp',
                              '-I', self.output.parent, '-o', exe])
            observed = self.run_command([exe]).stdout.splitlines()
            self.assertEqual(observed[1], identity)
            self.assertIn(identity.encode('ascii'), exe.read_bytes())
            self.observations[label]['executed_cpu_output'] = observed
            outcomes.append((files, identity, observed[0]))
        self.assertEqual([item[2] for item in outcomes], ['2', '3'])
        with self.subTest(contract='pre/post inventory'):
            self.assertNotEqual(outcomes[0][0], outcomes[1][0], 'Changed real vendored input escaped snapshot')
        with self.subTest(contract='embedded source identity'):
            self.assertNotEqual(outcomes[0][1], outcomes[1][1], 'Changed real vendored input escaped identity')

    def test_native_transitive_and_other_vendor_inputs_are_covered(self):
        paths = [FAST, NATIVE, 'third_party/onnxruntime/onnxruntime_c_api.h']
        for path in paths:
            self.put(path, (ROOT / path).read_bytes())
        self.put('third_party/new-vendor/include/host.INL', 'inline int future_host_value() { return 1; }\n')
        before, previous = self.identities('before')
        for index, name in enumerate(paths + ['third_party/new-vendor/include/host.INL']):
            with self.subTest(path=name):
                self.assertIn(name, before)
                path = self.repo / name
                path.write_bytes(path.read_bytes() + b'\n// changed vendored source bytes\n')
                after, current = self.identities('mutation-' + str(index))
                self.assertNotEqual(after, before)
                self.assertNotEqual(current, previous)
                before, previous = after, current

    def test_repo_relative_names_raw_bytes_and_ordinal_order(self):
        # UTF-16 ordinal order places the supplementary character before U+E000.
        # These exact fixture paths also catch lost case, wildcard expansion and
        # collisions between project-relative third_party/ and the vendor root.
        names = ['OptiScaler/Z.h', 'OptiScaler/a.CPP',
                 'OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc',
                 'OptiScaler/third_party/new-vendor/same.hpp', 'OptiScaler/é.hpp',
                 'OptiScaler/𐀀.hpp', 'OptiScaler/\ue000.hpp',
                 'third_party/[nr] source/z.INL', 'third_party/new-vendor/same.hpp', GENERATOR]
        for name in names[:-1]:
            self.put(name, '// byte-sensitive source\r\n')
        files, actual = self.identities('original')
        manifest = '\n'.join(name + ':' + sha(self.repo / name) for name in names)
        expected = 'unknown+host-src-' + hashlib.sha256(manifest.encode('utf-8')).hexdigest()
        self.assertEqual(actual, expected)
        self.assertEqual(self.api['source_identity'](dict(reversed(list(files.items()))), 'unknown'), expected)
        path = self.repo / 'third_party/new-vendor/same.hpp'
        path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n'))
        _, changed = self.identities('line-ending-change')
        self.assertNotEqual(changed, actual)

    def test_generated_intermediates_and_external_sdk_do_not_change_host_identity(self):
        self.put('OptiScaler/host.cpp', 'int host = 1;\n')
        self.put('third_party/example/include/host.hpp', 'constexpr int vendor = 1;\n')
        before, identity = self.identities('before')
        ignored = ['OptiScaler/rElEaSe/generated.hpp', 'OptiScaler/obj/compiled.h',
                   'third_party/example/DeBuG/generated.HPP', 'third_party/example/x64/generated.hpp',
                   'third_party/example/.git/metadata.h', 'third_party/example/__pycache__/cache.h',
                   'third_party/example/resource_build_date.h', 'third_party/example/data/model.bin',
                   'third_party/example/README.md', 'external/sdk/include/sdk.h']
        for name in ignored:
            self.put(name, 'not host source identity\n')
        after, repeated = self.identities('excluded-additions')
        self.assertNotEqual(after, before, 'Pre/post snapshot must still bind vendored payload and SDK bytes')
        self.assertEqual(identity, repeated)
        self.assertIn('third_party/example/data/model.bin', after)
        # A real MSBuild-style intermediate output is excluded and rewritten only
        # when content changes, including when the project path contains spaces.
        self.output = self.repo / 'OptiScaler/oBj/amd_graphics_source_id.h'
        self.assertEqual(self.generate(), identity)
        timestamp = 946684800000000000
        os.utime(self.output, ns=(timestamp, timestamp))
        self.assertEqual(self.generate(), identity)
        self.assertEqual(self.output.stat().st_mtime_ns, timestamp)
        self.assertEqual(self.api['source_identity'](self.api['source_files'](self.repo), 'unknown'), identity)

    def test_real_source_tree_matches_generator_and_covers_vendored_headers(self):
        files = self.api['source_files'](ROOT)
        result = self.run_command([self.options.pwsh, '-NoProfile', '-File', ROOT / GENERATOR,
                                   '-ProjectDirectory', ROOT / 'OptiScaler', '-OutputPath', self.output])
        match = re.search(r'#define AMD_GRAPHICS_SOURCE_ID "([^"]+)"', self.output.read_text())
        self.assertIsNotNone(match, result.stdout)
        identity = match[1]
        self.assertEqual(self.api['source_identity'](files, identity.split('+host-src-')[0]), identity)
        self.observations['source-tree'] = {'identity': identity, 'snapshot_files': len(files),
                                            'vendored_files': sum(name.startswith('third_party/') for name in files)}
        for name in (FAST, NATIVE, 'third_party/onnxruntime/onnxruntime_c_api.h'):
            with self.subTest(path=name):
                self.assertEqual(files.get(name), sha(ROOT / name))

    @unittest.skipUnless(hasattr(os, 'symlink') and os.name != 'nt', 'POSIX link fixture')
    def test_source_links_are_rejected_before_following_them(self):
        target = self.directory / 'outside.hpp'
        target.write_text('constexpr int external_value = 1;\n')
        path = self.repo / 'third_party/example/linked.hpp'
        path.parent.mkdir(parents=True)
        path.symlink_to(target)
        with self.subTest(contract='snapshot rejects file link'):
            with self.assertRaisesRegex(RuntimeError, '(?i)(link|reparse)'):
                self.api['source_files'](self.repo)
        with self.subTest(contract='generator rejects file link'):
            self.assertNotEqual(self.generate(success=False).returncode, 0)
        path.unlink()
        path = self.repo / 'third_party/example/linked-directory'
        path.symlink_to(target.parent, target_is_directory=True)
        with self.subTest(contract='snapshot rejects directory link'):
            with self.assertRaisesRegex(RuntimeError, '(?i)(link|reparse)'):
                self.api['source_files'](self.repo)
        with self.subTest(contract='generator rejects directory link'):
            self.assertNotEqual(self.generate(success=False).returncode, 0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verifier', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--pwsh', default=shutil.which('pwsh'))
    parser.add_argument('--cxx', default=shutil.which('g++') or shutil.which('clang++'))
    OPTIONS = parser.parse_args()
    if not OPTIONS.pwsh or not OPTIONS.cxx:
        parser.error('Real PowerShell and a C++ compiler are required')
    OPTIONS.out = OPTIONS.out.resolve()
    if OPTIONS.out.exists():
        parser.error('--out must be a new evidence directory')
    if OPTIONS.out.is_relative_to(ROOT):
        parser.error('--out must be outside the source tree')
    OPTIONS.out.mkdir(parents=True)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(SourceIdentity)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    summary = {'passed': result.wasSuccessful(), 'tests_run': result.testsRun,
               'failures': [str(test) for test, _ in result.failures],
               'errors': [str(test) for test, _ in result.errors],
               'skipped': [(str(test), reason) for test, reason in result.skipped],
               'generator_sha256': sha(ROOT / GENERATOR), 'verifier_sha256': sha(OPTIONS.verifier),
               'windows_executed': False, 'gpu_executed': False}
    (OPTIONS.out / 'test-results.json').write_text(json.dumps(summary, indent=2) + '\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
