import copy
import json
import unittest

import recipe


class IntegratedMetadataTests(unittest.TestCase):
    def test_private_composition_and_historical_setup_identity(self):
        release = recipe.component('nr_submit')
        original = release.builder.previous.daniel_setup.metadata()
        original_bytes = json.dumps(dict(model_weights_included=False, daniel_integration=dict(
            setup_companion=original, user_runtime_updated=False, runtime_bundled=False,
            imported_fg_model_required=True))).encode()
        before = copy.deepcopy(original)

        asset = release.companion.asset_record()
        self.assertTrue(asset['auto_install'])
        self.assertFalse(asset['import_required'])
        self.assertFalse(asset['physical_gpu_verified'])
        self.assertTrue(asset['first_use_weight_extraction'])
        self.assertEqual(asset['sha256'], release.companion.ASSETS[release.companion.MODEL]['sha256'])
        info = release.companion.companion_info(original_bytes)
        self.assertEqual(info['nr_companion'], asset)
        setup = info['daniel_integration']['setup_companion']
        self.assertTrue(setup['auto_install'])
        self.assertEqual(setup['sha256'], original['sha256'])
        self.assertEqual(setup['bytes'], original['bytes'])
        self.assertEqual(setup['setup_argument'], '/S')
        self.assertEqual(setup['manager_deployment_argument'], '--deploy-runtime')
        self.assertFalse(setup['native_setup_execution_verified'])
        self.assertNotIn('runtime_installed', setup)
        self.assertFalse(info['daniel_integration']['runtime_bundled'])
        self.assertNotIn('user_runtime_updated', info['daniel_integration'])
        self.assertEqual(info['daniel_integration']['default_fg_model']['sha256'],
                         '8d59d49b36410dd6b62fef2503a5871d347415bd85d943fa0848563a95dd50c7')
        self.assertEqual(release.builder.previous.daniel_setup.metadata(), before)
        self.assertEqual(json.loads(original_bytes)['daniel_integration']['setup_companion'], before)

    def test_modified_standard_contract_rejected(self):
        release = recipe.component('nr_submit')
        original = release.builder.previous.daniel_setup.metadata()
        for key, value in [('sha256', '0' * 64), ('auto_install', 0), ('bytes', original['bytes'] - 1)]:
            with self.subTest(key=key):
                altered = dict(original, **{key: value})
                before = json.dumps(dict(model_weights_included=False, daniel_integration=dict(
                    setup_companion=altered, user_runtime_updated=False))).encode()
                with self.assertRaisesRegex(RuntimeError, 'standard NeuralHub setup'):
                    release.companion.companion_info(before)


if __name__ == '__main__':
    unittest.main()
