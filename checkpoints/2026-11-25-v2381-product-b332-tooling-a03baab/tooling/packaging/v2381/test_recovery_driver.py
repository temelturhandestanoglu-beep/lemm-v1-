"""Narrow tests for explicit tooling provenance; no package is assembled."""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
DRIVER = ROOT / 'packaging/v2381/recovery_driver.py'
PRODUCT = 'b3327ed3adf1a177d1e7f2fe4b363a048979b1f5'


def git(root, *arguments):
    return subprocess.check_output(['git', '-C', str(root), *arguments], text=True,
                                   stderr=subprocess.DEVNULL).strip()


class RecoveryDriverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='v2381-tooling-tests-')
        cls.work = Path(cls.temporary.name)
        cls.owned_product = False
        cls.product = None
        for entry in git(ROOT, 'worktree', 'list', '--porcelain').split('\n\n'):
            lines = entry.splitlines()
            if 'HEAD ' + PRODUCT in lines:
                candidate = Path(lines[0].removeprefix('worktree '))
                if not git(candidate, 'status', '--porcelain=v1', '--untracked-files=all'):
                    cls.product = candidate
                    break
        if cls.product is None:
            cls.product = cls.work / 'product'
            git(ROOT, 'worktree', 'add', '--detach', str(cls.product), PRODUCT)
            cls.owned_product = True

    @classmethod
    def tearDownClass(cls):
        if cls.owned_product:
            git(ROOT, 'worktree', 'remove', str(cls.product))
        cls.temporary.cleanup()

    def setUp(self):
        self.assertTrue(DRIVER.is_file(), 'Explicit recovery tooling driver is missing')
        spec = importlib.util.spec_from_file_location('tested_recovery_driver', DRIVER)
        self.driver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.driver)

    def isolated(self, body):
        script = '\n'.join((
            'import importlib.util, json, sys',
            'from pathlib import Path',
            f'spec = importlib.util.spec_from_file_location("recovery_driver", {str(DRIVER)!r})',
            'driver = importlib.util.module_from_spec(spec)',
            'spec.loader.exec_module(driver)',
            f'product = Path({str(self.product)!r})',
            body,
        ))
        result = subprocess.run([sys.executable, '-I', '-B', '-c', script], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(result.returncode, 0, result.stdout)
        return json.loads(result.stdout)

    def test_actual_b332_recipe_and_plain_imports_keep_product_origins(self):
        result = self.isolated('''
identity = driver.verify_product(product)
recipe, loaded = driver.load_product_recipe(product)
engine = recipe.component('test_nr_submit')
origins = driver.verify_module_origins(product, recipe, loaded)
assert Path(engine.builder.ROOT) == product
assert Path(engine.builder.legacy.ROOT) == product
assert Path(sys.modules['recovered_assets'].__file__).resolve().is_relative_to(product)
assert Path(sys.modules['integrated_installer'].__file__).resolve().is_relative_to(product)
print(json.dumps(dict(product=identity, origins=origins)))
''')
        self.assertEqual(result['product']['revision'], PRODUCT)
        self.assertEqual(result['product']['source_manifest_sha256'],
                         '29846929118affebf3cb67f14c7f48d88f383a286900a0af7bf428ac411fb82d')
        self.assertTrue(result['origins'])

    def test_same_bytes_from_tool_tree_are_rejected_as_product_import(self):
        result = self.isolated(f'''
spec = importlib.util.spec_from_file_location('recovered_assets',
    {str(ROOT / 'packaging/v2381/recovered_assets.py')!r})
alien = importlib.util.module_from_spec(spec)
spec.loader.exec_module(alien)
sys.modules['recovered_assets'] = alien
recipe, loaded = driver.load_product_recipe(product)
recipe.component('nr_submit')
try:
    driver.verify_module_origins(product, recipe, loaded)
except RuntimeError as error:
    assert 'origin' in str(error)
else:
    raise AssertionError('Tool-tree product import was accepted')
print(json.dumps(dict(rejected=True)))
''')
        self.assertTrue(result['rejected'])

    def fixture_repo(self):
        temporary = tempfile.TemporaryDirectory(dir=self.work)
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        git(root, 'init', '-q')
        (root / 'driver.py').write_text('checked tool bytes\n')
        git(root, 'add', 'driver.py')
        git(root, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-qm', 'fixture')
        return root, git(root, 'rev-parse', 'HEAD')

    def test_wrong_revision_dirty_checkout_and_wrong_file_hash_are_rejected(self):
        root, revision = self.fixture_repo()
        valid = self.driver.verify_checkout(root, revision, ('driver.py',), 'tools')
        self.assertEqual(valid['revision'], revision)
        with self.assertRaisesRegex(RuntimeError, 'tools.*revision'):
            self.driver.verify_checkout(root, '0' * 40, ('driver.py',), 'tools')
        with self.assertRaisesRegex(RuntimeError, 'hash'):
            self.driver.require_file_hash(root / 'driver.py', '0' * 64, 'driver')
        with self.assertRaisesRegex(RuntimeError, 'product.*revision'):
            self.driver.verify_product(root)
        (root / 'driver.py').write_text('changed committed bytes\n')
        with self.assertRaisesRegex(RuntimeError, 'clean|changed'):
            self.driver.verify_checkout(root, revision, ('driver.py',), 'tools')
        git(root, 'restore', 'driver.py')
        (root / 'extra.py').write_text('untracked tool\n')
        with self.assertRaisesRegex(RuntimeError, 'clean'):
            self.driver.verify_checkout(root, revision, ('driver.py',), 'tools')

    def test_wrong_executed_driver_hash_is_rejected_before_running_a_phase(self):
        with self.assertRaisesRegex(RuntimeError, 'driver.*hash'):
            self.driver.verify_tools(git(ROOT, 'rev-parse', 'HEAD'), '0' * 64)

    def test_matrix_requires_all_cases_and_keeps_original_post_gates(self):
        result = self.isolated('''
from types import SimpleNamespace
from unittest.mock import patch
import tempfile
recipe, loaded = driver.load_product_recipe(product)
engine = recipe.component('test_nr_submit')
names = sorted(engine.installer.MATRIX_CASES)
arguments = driver.matrix_arguments(engine, ['matrix', '--out', 'evidence'])
assert arguments[arguments.index('--cases') + 1:] == names and len(names) == 34
with tempfile.TemporaryDirectory() as temporary:
    output = Path(temporary)
    identity = dict(source_revision=driver.PRODUCT_REVISION, marker='sealed-package')
    snapshot = dict(revision=driver.PRODUCT_REVISION, marker='unchanged-source')
    layer = SimpleNamespace(snapshot=snapshot)
    commands = []
    for name in names:
        log = output / (name + '.log')
        log.write_text('original command output\\n')
        commands.append(dict(name=name, log=log.name,
                             exit_code=1 if name.startswith(('missing-', 'tampered-', 'mixed-')) else 0))
    report = dict(schema=1, version='2.3.8.1', source_revision=driver.PRODUCT_REVISION,
                  passed=True, fixture_payload=False, input_immutable=True,
                  powershell_executed=True, expected_cases=names,
                  cases=[dict(name=name, passed=True) for name in names], commands=commands,
                  anr_update=dict(baseline_product_version='2.3.1',
                    baseline_manifest_sha256=engine.builder.baseline.MANIFEST_SHA256,
                    baseline_source_revision=engine.builder.baseline.REVISION,
                    whole_set_verified=True, core_changed=True, files=32, added_runtime_files=0,
                    package_identity=identity))
    engine.write(output / 'results.json', report)
    engine.installer.seal_evidence(output)
    with patch.object(engine.release, 'verify_tree', return_value=identity), \\
         patch.object(engine.release, 'source_snapshot', return_value=snapshot):
        driver.verify_matrix_result(engine, Path('package'), output, layer, identity)
        with patch.object(engine.release, 'verify_tree', return_value={'changed': True}):
            try:
                driver.verify_matrix_result(engine, Path('package'), output, layer, identity)
            except RuntimeError as error:
                assert 'Package' in str(error)
            else:
                raise AssertionError('Changed package accepted')
        with patch.object(engine.release, 'source_snapshot', return_value={'changed': True}):
            try:
                driver.verify_matrix_result(engine, Path('package'), output, layer, identity)
            except RuntimeError as error:
                assert 'source' in str(error)
            else:
                raise AssertionError('Changed source accepted')
        report['cases'].pop()
        engine.write(output / 'results.json', report)
        engine.installer.seal_evidence(output)
        try:
            driver.verify_matrix_result(engine, Path('package'), output, layer, identity)
        except RuntimeError as error:
            assert 'Complete installer matrix' in str(error)
        else:
            raise AssertionError('Incomplete evidence accepted')
print(json.dumps(dict(cases=len(names), full_evidence_and_immutability_enforced=True)))
''')
        self.assertTrue(result['full_evidence_and_immutability_enforced'])

    def test_phase_plan_preserves_the_original_order_and_arguments(self):
        from types import SimpleNamespace
        args = SimpleNamespace(**{name: Path('/inputs') / name for name in
            ('build', 'output', 'base_zip', 'base', 'previous', 'official', 'pwsh', 'verified_host')})
        plan = self.driver.phase_plan(args)
        self.assertEqual(list(plan), ['standard-assemble', 'nr-assemble', 'int4-arguments',
                                      'matrix', 'x64', 'x86', 'finalize'])
        self.assertEqual(plan['standard-assemble'][:5],
                         ['build', '--base-zip', '/inputs/base_zip', '--core', '/inputs/build/core'])
        self.assertNotIn('--jobs', plan['matrix'])
        self.assertEqual(plan['x64'][-2:], ['--arch', 'x64'])
        self.assertEqual(plan['x86'][-2:], ['--arch', 'x86'])
        self.assertEqual(plan['finalize'][-2:], ['--out', '/inputs/output/delivery'])


if __name__ == '__main__':
    unittest.main()
