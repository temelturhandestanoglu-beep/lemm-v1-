#!/usr/bin/env python3
"""Exercise NR release attribution without performing a second full DLL build."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'packaging/h025/rebuild/build-mochizuki-cross.py'
VERSION_INPUTS = ('OptiScaler/resource.h', 'tools/pe_version.py', 'tools/pe-version-resource.rc.in')
pe_spec = importlib.util.spec_from_file_location('nr_contract_pe_fixture', ROOT / 'tests/test_release_version115.py')
pe_fixture = importlib.util.module_from_spec(pe_spec)
pe_spec.loader.exec_module(pe_fixture)


class NrBuildContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo, self.out = self.base / 'repo', self.base / 'out'
        self.repo.mkdir()
        self.runtime = 'OptiScaler/dlssnr/backend/mochizuki_runtime/'
        self.core = 'third_party/mochizuki/windows/src/core/'
        self.write('README.md', 'committed documentation\n')
        for relative in VERSION_INPUTS:
            self.write(relative, (ROOT / relative).read_text())
        self.linked_fixture = self.base / 'fixture-pe32plus.bin'
        self.linked_fixture.write_bytes(pe_fixture.image())
        self.write('tools/build-mochizuki-runtime.cmd',
                   'set "NR_DEFINES=/DTEST=1"\nset "CFLAGS=/DNR_LEMMY_NATIVE_UI=1"\nset "MZI=/DMZI=1"\n')
        self.write('tools/build-nr-fast-single.py', 'import sys\nassert sys.argv[-1] == "--check"\n')
        for name in ['nr_runtime', 'nr_native_plan', 'nr_renodx', 'nr_wilsjo2']:
            self.write(self.core + name + '.cpp', '// fixture\n')
        # 1.1.6 A9: the ACO import cache stamp is the hash of these two.
        for name in ['nr_pipeline_binary', 'nr_pal_binary']:
            self.write(self.core + name + '.hpp', '// fixture splice ' + name + '\n')
        for name in ['mz_interpose', 'MochizukiNrRuntime', 'mz_rdna3']:
            self.write(self.runtime + name + '.cpp', '// fixture\n')
        self.write(self.runtime + 'MochizukiNrRuntime.def', 'EXPORTS\n    FixtureExport @1\n')
        for name in ['acc32', 'acc16', 'fraga', 'fragb', 'halves', 'kswap']:
            self.write(self.runtime + 'rdna3_probe/' + name + '.comp', '// fixture\n')
        modules = {}
        for name in ['stage_stats', 'seq_scrub']:
            data = '// retained fixture\n'
            self.write(self.runtime + 'retained-shaders/' + name + '.h', data)
            modules[name] = dict(header_sha256=hashlib.sha256(data.encode()).hexdigest(), spirv_sha256='0' * 64)
        self.write(self.runtime + 'retained-shaders/manifest.json', json.dumps(dict(modules=modules)))
        self.git('init', '-q'); self.git('add', '.')
        self.git('-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'source')
        self.tools = self.base / 'tools'
        llvm = self.tools / 'usr/lib/llvm-20/bin'
        llvm.mkdir(parents=True)
        # Only external compilers are replaced. Git identity, filesystem checks,
        # helper verification and the entire release builder run unchanged.
        tool = '''#!/usr/bin/env python3
import pathlib, sys
args = sys.argv[1:]
if '--version' in args:
    print('contract fixture compiler'); sys.exit(0)
target = None
if '-o' in args: target = args[args.index('-o') + 1]
for arg in args:
    if arg.startswith(('/Fo', '/FO')): target = arg[3:]
    if arg.startswith('/OUT:'): target = arg[5:]
if target is None: sys.exit('unexpected compiler invocation')
if '/c' in args and not pathlib.Path(args[-1]).is_file(): sys.exit('missing translation unit')
payload = pathlib.Path(@FIXTURE_PE@).read_bytes() if pathlib.Path(sys.argv[0]).name == 'lld-link' else b'fixture output'
pathlib.Path(target).write_bytes(payload)
if pathlib.Path(sys.argv[0]).name == 'lld-link':
    marker = pathlib.Path.cwd() / 'mutate-on-link'
    if marker.exists(): (pathlib.Path.cwd() / 'README.md').write_text('changed during link')
'''
        tool = tool.replace('@FIXTURE_PE@', repr(str(self.linked_fixture)))
        for path in [llvm / 'clang', llvm / 'lld-link', llvm / 'llvm-rc', self.base / 'glslang']:
            path.write_text(tool); path.chmod(0o755)

    def write(self, relative, text):
        path = self.repo / relative; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True).strip()

    def commit(self, message):
        self.git('add', '.')
        self.git('-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', message)

    def build(self, *extra):
        return subprocess.run([sys.executable, str(BUILD), '--repo', str(self.repo),
                               '--out', str(self.out), '--tools-root', str(self.tools),
                               '--glslang', str(self.base / 'glslang'), *extra],
                              capture_output=True, text=True)

    def test_full_snapshot_and_recipe_are_attributed_separately(self):
        built = self.build('--clean')
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        result = json.loads((self.out / 'build-result.json').read_text())
        self.assertIn('source_file_count', result, 'full committed snapshot is missing')
        snapshot = json.loads((self.out / 'source-manifest.json').read_text())
        self.assertIn('README.md', snapshot['files'])
        self.assertEqual(result['source_file_count'], len(self.git('ls-files').splitlines()))
        canonical = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
        self.assertEqual(result['source_manifest_sha256'], hashlib.sha256(canonical).hexdigest())
        self.assertEqual(result['source_manifest_sha256_after'], result['source_manifest_sha256'])
        self.assertEqual(result['source_commit'], self.git('rev-parse', 'HEAD'))
        self.assertEqual(result['source_revision'], snapshot['revision'])
        self.assertEqual(result['build_script_sha256'], hashlib.sha256(BUILD.read_bytes()).hexdigest())
        self.assertEqual(result['upstream_recipe_sha256'], hashlib.sha256(
            (self.repo / 'tools/build-mochizuki-runtime.cmd').read_bytes()).hexdigest())
        for key in ['source_matches_revision', 'source_unchanged', 'full_clean_build']:
            self.assertIs(result[key], True)
        focused = self.out / 'source-files.json'
        self.assertEqual(result['runtime_source_manifest_file'], focused.name)
        self.assertEqual(result['runtime_source_manifest_sha256'], hashlib.sha256(focused.read_bytes()).hexdigest())
        self.assertEqual(result['runtime_source_file_count'], len(json.loads(focused.read_text())))
        self.assertIn(self.runtime + 'MochizukiNrRuntime.def', json.loads(focused.read_text()))
        focused_hashes = json.loads(focused.read_text())
        self.assertTrue(set(VERSION_INPUTS).issubset(focused_hashes))
        self.assertEqual(result['version_source_sha256'], {name: snapshot['files'][name] for name in VERSION_INPUTS})
        self.assertEqual(result['pe_version']['file_version'], [1, 1, 9, 1])
        self.assertEqual(result['pe_version']['product_version_string'], '1.1.9.1')
        self.assertEqual(result['version_resource_tool_sha256'], hashlib.sha256(
            (self.tools / 'usr/lib/llvm-20/bin/llvm-rc').read_bytes()).hexdigest())
        self.assertEqual(result['compiled_translation_units'], 7)
        self.assertEqual(len(result['helper_shaders']['generated']), 6)
        self.assertEqual(result['helper_shaders']['retained'], {})
        for row in result['helper_shaders']['generated'].values():
            self.assertEqual(row['source_sha256'], snapshot['files'][row['source']])
            self.assertEqual(row['header_sha256'], hashlib.sha256((self.out / row['output']).read_bytes()).hexdigest())
        # The old private diagnostics are no longer executed by 0.1.0. They
        # remain in full source provenance, but must not masquerade as helpers.
        for name in ('stage_stats', 'seq_scrub'):
            self.assertIn(self.runtime + 'retained-shaders/' + name + '.h', snapshot['files'])
            self.assertFalse((self.out / 'obj' / (name + '.h')).exists())
        tools = json.loads((self.out / 'toolchain.json').read_text())
        self.assertEqual(set(tools), {'clang', 'lld-link', 'glslang'})
        for row in tools.values():
            self.assertEqual(row['sha256'], hashlib.sha256(Path(row['path']).read_bytes()).hexdigest())
        commands = json.loads((self.out / 'commands.json').read_text())
        compiles = [row['command'] for row in commands if '/c' in row['command']]
        expected = {self.core + name + '.cpp' for name in ('nr_runtime', 'nr_native_plan', 'nr_renodx', 'nr_wilsjo2')}
        expected |= {self.runtime + name + '.cpp' for name in ('mz_interpose', 'MochizukiNrRuntime', 'mz_rdna3')}
        self.assertEqual(len(compiles), 7)
        self.assertEqual({Path(command[-1]).relative_to(self.repo).as_posix() for command in compiles}, expected)
        self.assertEqual(commands[-1]['name'], 'link')
        self.assertIn('/MACHINE:X64', commands[-1]['command'])
        self.assertIn('verify-fast-single-shaders', {row['name'] for row in commands})
        self.assertIn('version-resource', {row['name'] for row in commands})
        self.assertTrue(all(row['exit_code'] == 0 for row in commands))

    def test_modified_version_dependencies_are_rejected_before_tools(self):
        for relative in VERSION_INPUTS:
            with self.subTest(relative=relative):
                path = self.repo / relative
                original = path.read_bytes()
                path.write_bytes(original + b'\nchanged version dependency\n')
                built = self.build('--clean')
                self.assertNotEqual(built.returncode, 0)
                self.assertIn('Source differs from committed bytes: ' + relative, built.stderr)
                self.assertFalse((self.out / 'toolchain.json').exists())
                path.write_bytes(original)

    def test_unused_diagnostic_glsl_is_attributed_but_not_generated(self):
        relative = self.core + 'stage_stats.comp'
        self.write(relative, '// committed unused diagnostic source\n')
        self.commit('diagnostic source fixture')
        built = self.build('--clean')
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        result = json.loads((self.out / 'build-result.json').read_text())
        helpers = result['helper_shaders']
        self.assertEqual(len(helpers['generated']), 6)
        self.assertEqual(helpers['retained'], {})
        self.assertNotIn('stage_stats', helpers['generated'])
        self.assertFalse((self.out / 'obj/stage_stats.h').exists())
        snapshot = json.loads((self.out / 'source-manifest.json').read_text())
        self.assertEqual(snapshot['files'][relative], hashlib.sha256((self.repo / relative).read_bytes()).hexdigest())

    def test_aco_cache_identity_is_bound_to_the_splice_implementation(self):
        # 1.1.6 A9: a changed splice implementation must not reuse an old PAL adapter cache; a new release with the
        # same splice code must (records, carriers and driver are in the key already).
        built = self.build('--clean')
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        commands = json.loads((self.out / 'commands.json').read_text())
        compiles = [row['command'] for row in commands if '/c' in row['command']]
        self.assertEqual(len(compiles), 7)
        splice = b''.join((self.repo / 'third_party/mochizuki/windows/src/core' / name).read_bytes()
                          for name in ('nr_pipeline_binary.hpp', 'nr_pal_binary.hpp'))
        expected = '/DNR_BUILD_STAMP="aco-' + hashlib.sha256(splice).hexdigest()[:32] + '"'
        for command in compiles:
            self.assertIn(expected, command, 'the ACO import cache must be keyed by the splice implementation')
            self.assertNotIn(self.git('rev-parse', 'HEAD'), command, 'a new release alone must not miss the ACO cache')
            self.assertIn('/DNR_EMBEDDED_OWNER=1', command, 'every embedded runtime unit must enforce strict GPU ownership')

    def test_aco_cache_stamp_survives_a_release_and_follows_the_splice_code(self):
        def stamp():
            built = self.build('--clean')
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            return json.loads((self.out / 'build-result.json').read_text())['aco_cache_stamp']
        first = stamp()
        self.write('README.md', 'next release, same kernels\n'); self.commit('release')
        self.assertEqual(stamp(), first, 'a new release with the same splice code must hit the existing ACO cache')
        self.write(self.core + 'nr_pal_binary.hpp', '// changed splice\n'); self.commit('splice')
        self.assertNotEqual(stamp(), first, 'a changed splice implementation must miss the old ACO cache')

    def test_modified_retained_header_is_still_rejected_by_full_source_guard(self):
        self.write(self.runtime + 'retained-shaders/stage_stats.h', '// corrupted retained bytes\n')
        built = self.build('--clean')
        self.assertNotEqual(built.returncode, 0)
        self.assertIn('Source differs from committed bytes: ' + self.runtime + 'retained-shaders/stage_stats.h', built.stderr)
        self.assertFalse((self.out / 'build-result.json').exists())
        self.assertFalse((self.out / 'MochizukiNrRuntime.dll').exists())

    def test_unrelated_modified_committed_file_is_rejected_before_tools(self):
        self.out.mkdir()
        prior = self.out / 'prior-evidence.txt'
        prior.write_text('preserve on rejected input\n')
        self.write('README.md', 'not committed\n')
        built = self.build('--clean')
        self.assertNotEqual(built.returncode, 0)
        self.assertIn('Source differs from committed bytes: README.md', built.stderr)
        self.assertFalse((self.out / 'toolchain.json').exists())
        self.assertEqual(prior.read_text(), 'preserve on rejected input\n')

    def test_uncommitted_diagnostic_shader_cannot_replace_retained_header(self):
        self.write(self.core + 'stage_stats.comp', '// uncommitted substitute\n')
        built = self.build('--clean')
        self.assertNotEqual(built.returncode, 0)
        self.assertIn('Uncommitted runtime build input:', built.stderr)
        self.assertFalse((self.out / 'toolchain.json').exists())

    def test_uncommitted_export_definition_is_rejected_before_tools(self):
        self.write(self.runtime + 'uncommitted.def', 'EXPORTS\n    UncommittedExport @1\n')
        built = self.build('--clean')
        self.assertNotEqual(built.returncode, 0, built.stdout + built.stderr)
        self.assertIn('Uncommitted build input:', built.stderr)
        self.assertFalse((self.out / 'toolchain.json').exists())

    def test_diagnostic_shader_added_during_probe_generation_is_rejected(self):
        glslang = self.base / 'glslang'
        original_tool = glslang.read_text()
        for name in ['stage_stats', 'seq_scrub']:
            with self.subTest(name=name):
                relative = self.core + name + '.comp'
                injection = 'injected = pathlib.Path.cwd() / ' + repr(relative) + '\ninjected.write_text("// injected during shader build\\n")\n'
                glslang.write_text(original_tool.replace("pathlib.Path(target).write_bytes", injection + "pathlib.Path(target).write_bytes"))
                built = self.build('--clean')
                (self.repo / relative).unlink()
                self.assertNotEqual(built.returncode, 0, built.stdout + built.stderr)
                self.assertIn('Runtime build inputs changed during build', built.stderr)
                self.assertFalse((self.out / 'build-result.json').exists())
                self.assertFalse((self.out / 'MochizukiNrRuntime.dll').exists())

    def test_runtime_shader_added_during_link_invalidates_output(self):
        linker = self.tools / 'usr/lib/llvm-20/bin/lld-link'
        original_tool = linker.read_text()
        for name in ['stage_stats', 'seq_scrub']:
            with self.subTest(name=name):
                relative = self.core + name + '.comp'
                injection = 'injected = pathlib.Path.cwd() / ' + repr(relative) + '\ninjected.write_text("// injected during link\\n")\n'
                linker.write_text(original_tool.replace("pathlib.Path(target).write_bytes", injection + "pathlib.Path(target).write_bytes"))
                built = self.build('--clean')
                (self.repo / relative).unlink()
                self.assertNotEqual(built.returncode, 0, built.stdout + built.stderr)
                self.assertIn('Runtime build inputs changed during build', built.stderr)
                self.assertFalse((self.out / 'build-result.json').exists())
                self.assertFalse((self.out / 'MochizukiNrRuntime.dll').exists())

    def test_reused_output_requires_clean_and_clean_removes_stale_files(self):
        self.out.mkdir(); stale = self.out / 'stale.obj'; stale.write_bytes(b'stale')
        built = self.build()
        self.assertNotEqual(built.returncode, 0)
        self.assertTrue(stale.exists())
        built = self.build('--clean')
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        self.assertFalse(stale.exists())

    def test_changed_source_during_link_cannot_leave_releasable_output(self):
        self.write('mutate-on-link', 'fixture control\n')
        self.git('add', 'mutate-on-link')
        self.git('-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'mutation fixture')
        built = self.build('--clean')
        self.assertNotEqual(built.returncode, 0)
        self.assertFalse((self.out / 'build-result.json').exists())
        self.assertFalse((self.out / 'MochizukiNrRuntime.dll').exists())


if __name__ == '__main__': unittest.main()
