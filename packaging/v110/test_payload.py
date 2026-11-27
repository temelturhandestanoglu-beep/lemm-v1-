"""Packaging preserves custom helpers and provides every official model asset."""
import importlib.util
from pathlib import Path
import unittest
import copy
import re

spec = importlib.util.spec_from_file_location('v110_payload_under_test', Path(__file__).with_name('build.py'))
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class PayloadRoutes(unittest.TestCase):
    def test_native_module_must_preserve_the_rc2_runtime_root_footprint(self):
        before = [dict(destination='dlssnr-amd/old.bin', source='old.bin'),
                  dict(destination='MochizukiNrRuntime.dll', source='runtime.dll'),
                  dict(destination='OptiScaler/protected.dll', source='protected.dll')]
        after = before + [dict(destination='dlssnr-amd/lemmylevni/MochizukiNative.dll',
                               source='opennr/MochizukiNative.dll')]
        build.validate_runtime_footprint(before, after)
        for destination in ('MochizukiNative.dll', 'new-root/MochizukiNative.dll'):
            changed = copy.deepcopy(after)
            changed[-1]['destination'] = destination
            with self.subTest(destination=destination), self.assertRaisesRegex(RuntimeError, 'Runtime root footprint'):
                build.validate_runtime_footprint(before, changed)
        with self.assertRaisesRegex(RuntimeError, 'Runtime root footprint'):
            build.validate_runtime_footprint(before, [row for row in after if row['destination'] != 'MochizukiNrRuntime.dll'])

    def test_source_recipe_and_complete_native_unit_set_are_bound(self):
        report={'build_script_sha256':build.sha(build.ROOT/'tools/build-mochizuki-native-cross.py')}
        recipe=build.ROOT/'third_party/mochizuki/windows/build/build_asi.sh'
        official=set(re.findall(r'-c (windows/src/(?:core|pe)/[A-Za-z0-9_]+\.cpp)\b',recipe.read_text()))
        report['official_build_recipe_sha256']=build.sha(recipe)
        report['official_route_source_files']=sorted(official)
        files=['third_party/mochizuki/'+path for path in official]
        files+=['OptiScaler/dlssnr/backend/MochizukiNative.cpp']
        files+=['OptiScaler/include/imgui/'+name+'.cpp' for name in ('imgui','imgui_draw','imgui_tables','imgui_widgets','imgui_impl_dx11','imgui_impl_vulkan','imgui_impl_dx12')]
        files+=['third_party/minhook/src/'+name+'.c' for name in ('hook','buffer','trampoline','hde/hde64')]
        report['compiled_source_files']=files
        build.validate_recipe(report,'native')
        for key in ('build_script_sha256','official_build_recipe_sha256'):
            altered=copy.deepcopy(report);altered[key]='0'*64
            with self.subTest(key=key),self.assertRaises(RuntimeError):build.validate_recipe(altered,'native')
        for altered_files in (files[:-1],files[:-1]+[files[0]],files[:-1]+['OptiScaler/dllmain.cpp']):
            altered=copy.deepcopy(report);altered['compiled_source_files']=altered_files
            with self.assertRaises(RuntimeError):build.validate_recipe(altered,'native')
        for role,script in (('core','packaging/h025/rebuild/build-optiscaler-cross.py'),('nr','packaging/h025/rebuild/build-mochizuki-cross.py')):
            correct={'build_script_sha256':build.sha(build.ROOT/script),
                     'upstream_recipe_sha256':build.sha(build.ROOT/'tools/build-mochizuki-runtime.cmd')}
            build.validate_recipe(correct,role)
            correct['build_script_sha256']='0'*64
            with self.subTest(role=role),self.assertRaises(RuntimeError):build.validate_recipe(correct,role)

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
        self.assertIn('$retiredMochi=Remove-Mochi110RetiredAssets -Runtime $runtime', result)
        self.assertIn("-ManifestPath (Join-Path $Package 'evidence/1.1/mochi110-assets.json') -RuntimeMap $map", result)
        self.assertLess(result.index('Prepare-Mochi110Assets'), result.index('Remove-Mochi110RetiredAssets'))
        with self.assertRaises(RuntimeError):
            build.patch_transaction(result)
        with self.assertRaises(RuntimeError):
            build.patch_transaction(original + original)


if __name__ == '__main__':
    unittest.main()
