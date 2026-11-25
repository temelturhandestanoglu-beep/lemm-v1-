"""Bind real clean Git fixtures; no workflow, build or external write occurs."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common


HERE = Path(__file__).resolve().parents[1]


class BindingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo, self.controls = self.root / 'product', self.root / 'controls'
        self.repo.mkdir()
        self.controls.mkdir()
        self.run_git('init', '-q')
        for name, data in {
            'OptiScaler/resource.h': '#define VER_FORK_VERSION "2.3.8"\n#define VER_FORK_RELEASE_BUILD "final"\n',
            'packaging/v2382/build-product.sh': '#!/bin/sh\nexit 0\n',
            '.github/workflows/birim-testleri.yml':
                'jobs:\n  test:\n    steps:\n      - uses: fixture/checkout\n      - run: echo first\n'
                '      - name: second\n        run: |\n          echo second\n          echo done\n',
        }.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)
        (self.repo / 'packaging/v2382/build-product.sh').chmod(0o755)
        self.commit('assembly base')
        self.base = common.source_identity(self.repo)
        self.run_git('branch', 'fixture-base')
        self.header('2.3.8.1')
        self.commit('previous delivered source')
        self.previous = common.source_identity(self.repo)
        self.header('2.3.8.2')
        (self.repo / 'fix.cpp').write_text('int corrected_behavior = 1;\n')
        self.commit('new product changes')
        self.product = common.source_identity(self.repo)
        self.template = dict(schema=1, finalized=False, product_version='2.3.8.2',
                             base=self.base, previous_product=self.previous, product=None,
                             build_script='packaging/v2382/build-product.sh', build_script_sha256=None,
                             cpu_workflow='.github/workflows/birim-testleri.yml', cpu_workflow_sha256=None,
                             expected_cpu_groups=None, delta=None)
        for name in ('source.template.json', 'source.json'):
            (self.controls / name).write_text(json.dumps(self.template))

    def run_git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], stderr=subprocess.STDOUT)

    def commit(self, message):
        self.run_git('add', '.')
        self.run_git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                     'commit', '-qm', message)

    def header(self, version):
        (self.repo / 'OptiScaler/resource.h').write_text(
            '#define VER_FORK_VERSION "' + version + '"\n#define VER_FORK_RELEASE_BUILD "final"\n')

    def binder(self):
        path = HERE / 'bind_source.py'
        self.assertTrue(path.is_file(), 'A final clean commit must be bindable before CI deployment')
        spec = importlib.util.spec_from_file_location('current_source_binder', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def bind(self):
        module = self.binder()
        with patch.object(common, 'BASE_REVISION', self.base['revision']), \
             patch.object(common, 'PREVIOUS_REVISION', self.previous['revision']):
            return module.bind(self.repo, self.controls)

    def test_clean_final_commit_binds_exact_bytes_scripts_and_actual_group_count(self):
        spec = self.bind()
        self.assertTrue(spec['finalized'])
        self.assertEqual(spec['product'], self.product)
        self.assertEqual(spec['previous_product'], self.previous)
        self.assertEqual(spec['expected_cpu_groups'], 2)
        for field in ('build_script', 'cpu_workflow'):
            self.assertEqual(spec[field + '_sha256'], common.sha((self.repo / spec[field]).read_bytes()))
        self.assertEqual(json.loads((self.controls / 'source.json').read_text()), spec)
        self.assertEqual(common.source_identity(self.repo), self.product)
        self.assertFalse((self.controls / 'parts').is_symlink())

        # Restore from a base-only repository: the delta must carry both the
        # last delivered source and the new product, not just advertise a SHA.
        base_bundle = self.root / 'base.bundle'
        self.run_git('bundle', 'create', str(base_bundle), 'fixture-base')
        recovered = self.root / 'restored'
        subprocess.run(['git', 'clone', '-q', '-b', 'fixture-base', str(base_bundle), str(recovered)], check=True)
        bundle = common.materialize_bundle(self.controls / 'parts', spec['delta'], self.root / spec['delta']['name'])
        common.git(recovered, 'bundle', 'verify', str(bundle))
        common.git(recovered, 'fetch', '-q', str(bundle), 'HEAD')
        common.git(recovered, 'checkout', '-q', '--detach', 'FETCH_HEAD')
        self.assertEqual(common.verify_identity(recovered, self.product), self.product)

    def test_dirty_source_cannot_emit_any_bound_product(self):
        (self.repo / 'fix.cpp').write_text('uncommitted change\n')
        with self.assertRaisesRegex(ValueError, 'clean'):
            self.bind()
        self.assertFalse((self.controls / 'parts').exists())
        self.assertFalse(json.loads((self.controls / 'source.json').read_text())['finalized'])

    def test_previous_commit_and_wrong_release_header_are_rejected(self):
        self.run_git('checkout', '-q', '--detach', self.previous['revision'])
        with self.assertRaisesRegex(ValueError, 'new product'):
            self.bind()
        self.run_git('checkout', '-q', '--detach', self.product['revision'])
        self.header('2.3.8.1')
        self.commit('incorrect version')
        with self.assertRaisesRegex(ValueError, 'header'):
            self.bind()
        self.assertFalse((self.controls / 'parts').exists())

    def test_unrelated_history_cannot_use_the_previous_package_identity(self):
        self.run_git('checkout', '-q', '--orphan', 'unrelated')
        self.commit('unrelated tree')
        with self.assertRaisesRegex(ValueError, 'merge-base'):
            self.bind()
        self.assertFalse((self.controls / 'parts').exists())

    def test_empty_cpu_workflow_cannot_be_bound(self):
        (self.repo / '.github/workflows/birim-testleri.yml').write_text('jobs:\n  test:\n    steps: []\n')
        self.commit('empty workflow')
        with self.assertRaisesRegex(ValueError, 'CPU'):
            self.bind()

    def test_bound_capsule_is_not_silently_overwritten(self):
        first = self.bind()
        original = (self.controls / 'source.json').read_bytes()
        with self.assertRaisesRegex(ValueError, 'already bound'):
            self.bind()
        self.assertEqual((self.controls / 'source.json').read_bytes(), original)
        self.assertEqual(first['product'], self.product)

    def test_unbound_and_relabelled_specs_cannot_enter_pipeline(self):
        validate = getattr(common, 'validate_spec', None)
        self.assertTrue(callable(validate), 'Pipeline must reject an unbound or relabelled product specification')
        with self.assertRaisesRegex(ValueError, 'Reviewed'):
            validate(self.template)
        bound = self.bind()
        with patch.object(common, 'BASE_REVISION', self.base['revision']), \
             patch.object(common, 'PREVIOUS_REVISION', self.previous['revision']):
            self.assertEqual(validate(bound), bound)
            for field, wrong in [('product_version', '2.3.8.1'), ('build_script', 'packaging/v2381/build-product.sh'),
                                 ('expected_cpu_groups', 0), ('build_script_sha256', 'unbound')]:
                altered = copy.deepcopy(bound)
                altered[field] = wrong
                with self.subTest(field=field), self.assertRaises(ValueError):
                    validate(altered)


if __name__ == '__main__':
    unittest.main()
