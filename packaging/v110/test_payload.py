"""Packaging must preserve old model data while providing every official asset."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('v110_payload_under_test', Path(__file__).with_name('build.py'))
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class PayloadRoutes(unittest.TestCase):
    def test_legacy_data_is_relocated_and_owned_helpers_remain_available(self):
        before = [dict(destination='dlssnr-amd/shaders/g.spv', source='old/g.spv', sha256='a'),
                  dict(destination='dlssnr-amd/shaders/runtime/st_guard.spv', source='old/guard.spv', sha256='b'),
                  dict(destination='OptiScaler/protected.dll', source='protected.dll', sha256='c')]
        assets = dict(files={'dlssnr-amd/shaders/g.spv': dict(sha256='d'),
                             'model-tools/extract.exe': dict(sha256='e')})
        rows = build.runtime_routes(before, assets)
        mapped = {r['destination']: r for r in rows}
        self.assertEqual(mapped['OptiScaler/protected.dll'], before[2])
        self.assertEqual(mapped['dlssnr-amd/legacy104/shaders/g.spv']['source'], 'old/g.spv')
        self.assertEqual(mapped['dlssnr-amd/shaders/g.spv']['source'], 'mochi110/dlssnr-amd/shaders/g.spv')
        self.assertEqual(mapped['dlssnr-amd/shaders/runtime/st_guard.spv']['source'], 'old/guard.spv')
        self.assertNotIn('model-tools/extract.exe', mapped)

    def test_case_collision_and_an_asset_trying_to_escape_are_rejected(self):
        for assets in [dict(files={'dlssnr-amd/X':{}, 'dlssnr-amd/x':{}}),
                       dict(files={'dlssnr-amd/../../x':{}})]:
            with self.subTest(assets=assets), self.assertRaises(RuntimeError):
                build.runtime_routes([], assets)

    def test_installer_hook_is_exact_and_cannot_duplicate_a_wrapper(self):
        original = 'prefix\n$assets=Prepare-H024Assets $Package $runtime $Game $Engine $Models $ModelDll $Binding -RuntimeGame $runtimeGame -StageRoot $stage\nsuffix\n'
        result = build.patch_transaction(original)
        self.assertIn('$assets=Prepare-Mochi110Assets ', result)
        with self.assertRaises(RuntimeError):
            build.patch_transaction(result)
        with self.assertRaises(RuntimeError):
            build.patch_transaction(original + original)


if __name__ == '__main__':
    unittest.main()
