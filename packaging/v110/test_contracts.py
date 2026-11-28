"""Release-blocking tests for a complete, scoped Mochi base migration."""
import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('mochi110_contracts', HERE / 'contracts.py')
contracts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contracts)


class FeatureGate(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / 'execution.cpp').write_text('void execute() {}\n')
        (self.root / 'test.cpp').write_text('int main() { return 0; }\n')
        self.features = dict(schema=1, upstream_commit=contracts.UPSTREAM_COMMIT,
            official_settings=['Network.Model'],
            features=[dict(id='network', status='implemented', controls=['Network.Model'],
                execution=[dict(path='execution.cpp', symbol='execute')], tests=['test.cpp'],
                routes=['native', 'compatibility'], restrictions=[])])

    def test_missing_feature_is_a_release_blocker(self):
        with self.assertRaisesRegex(contracts.GateError, 'settings'):
            contracts.verify_features(self.features, {'Network.Model', 'RenoDX.FrameReuse'}, self.root)

    def test_bundled_or_pending_feature_is_not_implemented(self):
        self.features['features'][0]['status'] = 'pending'
        with self.assertRaisesRegex(contracts.GateError, 'pending'):
            contracts.verify_features(self.features, {'Network.Model'}, self.root)

    def test_missing_execution_path_is_rejected(self):
        self.features['features'][0]['execution'][0]['path'] = '../outside.cpp'
        with self.assertRaisesRegex(contracts.GateError, 'path'):
            contracts.verify_features(self.features, {'Network.Model'}, self.root)

    def test_complete_map_is_only_a_source_gate(self):
        result = contracts.verify_features(self.features, {'Network.Model'}, self.root)
        self.assertEqual(result['features'], 1)
        self.assertFalse(result['physical_gpu_executed'])

    def test_omitted_control_cannot_hide_behind_the_inventory(self):
        self.features['official_settings'].append('RenoDX.FrameReuse')
        with self.assertRaisesRegex(contracts.GateError, 'control'):
            contracts.verify_features(self.features, {'Network.Model', 'RenoDX.FrameReuse'}, self.root)


class ScopeGate(unittest.TestCase):
    def test_protected_engines_cannot_change(self):
        for name in ['OptiScaler/dlssnr/backend/DanielNrBackend.cpp',
                     'OptiScaler/proxies/XeFG_Proxy.h', 'OptiScaler/fg/anr/Anr.cpp']:
            with self.subTest(name=name), self.assertRaisesRegex(contracts.GateError, 'scope'):
                contracts.verify_source_scope([name])

    def test_explicit_mochi_adapters_can_change(self):
        contracts.verify_source_scope(['third_party/mochizuki/windows/src/core/nr_runtime.cpp',
            'OptiScaler/dlssnr/backend/LmxxfBackend.cpp',
            'OptiScaler/dlssnr/backend/MochizukiRouteController.h',
            'packaging/v110/recipe.py', 'tests/test_mochi110_source.py'])

    def test_reviewed_r2_retirement_does_not_open_neighboring_controls(self):
        contracts.verify_source_scope([
            'OptiScaler/dlssnr/backend/LemmylevniModelChoice.h',
            'OptiScaler/menu/RuntimeStatusMenu.h',
            'OptiScaler/menu/RuntimeStatusRules.h',
            'tests/lemmylevni_int4_menu.cpp'])
        for name in ('OptiScaler/dlssnr/backend/DanielModelChoice.h',
                     'OptiScaler/dlssnr/backend/LemmylevniModelChoiceExtra.h',
                     'OptiScaler/menu/RuntimeStatusOtherProvider.h',
                     'tests/lemmylevni_int4_other_provider.cpp'):
            with self.subTest(name=name), self.assertRaisesRegex(contracts.GateError, 'scope'):
                contracts.verify_source_scope([name])

    def test_reviewed_vulkan_hud_fix_does_not_open_other_provider_files(self):
        contracts.verify_source_scope(['OptiScaler/framegen/nvngx/Nvngx_FG.cpp',
                                      'tests/test_nvngx_vulkan_hud110.py'])
        for name in ('OptiScaler/framegen/nvngx/Nvngx_Custom.cpp',
                     'OptiScaler/shaders/hud_copy/HudCopy_Vk.cpp'):
            with self.subTest(name=name), self.assertRaisesRegex(contracts.GateError, 'scope'):
                contracts.verify_source_scope([name])

    def test_reviewed_r3_continuity_evidence_keeps_exact_scope(self):
        contracts.verify_source_scope([
            'docs/superpowers/plans/2026-11-28-nr-continuity-spec.md',
            'docs/superpowers/plans/2026-11-28-nr-continuity.md',
            'tests/test_ffx_guide_gap.py', 'tests/test_guide_export_diagnostics.py',
            'tests/test_mochi010_menu_replay.py', 'tests/test_mochi_native_menu_semantics.py',
            'tests/test_mochi_live_settings.py', 'tests/test_mochi_live_values.py',
            'tests/test_xefg_recovery_liveness.py',
            'tests/child_diagnostics_fixture.cpp.in', 'tests/gl_child_lifetime_fixture.cpp.in'])
        for name in ('docs/superpowers/plans/2026-11-28-unrelated.md',
                     'tests/test_mochi_live_other_provider.py',
                     'tests/test_xefg_recovery_unreviewed.py',
                     'OptiScaler/framegen/xefg/XeFG_Dx12.h'):
            with self.subTest(name=name), self.assertRaisesRegex(contracts.GateError, 'scope'):
                contracts.verify_source_scope([name])

    def test_reviewed_r5_admission_scope_is_exact(self):
        contracts.verify_source_scope([
            'OptiScaler/framegen/xefg/XeFG_Dx12.cpp',
            'docs/superpowers/specs/2026-11-28-r5-stability-design.md',
            'docs/superpowers/plans/2026-11-28-r5-stability.md'])
        for name in ('OptiScaler/framegen/xefg/XeFG_Dx12.h',
                     'docs/superpowers/plans/2026-11-28-r5-provider-rewrite.md'):
            with self.subTest(name=name), self.assertRaisesRegex(contracts.GateError, 'scope'):
                contracts.verify_source_scope([name])

    def test_binary_name_is_not_enough_to_authorize_replacement(self):
        before = {'opennr/MochizukiNrRuntime.dll': 'old',
                  'compat-assets/OptiScaler/libxess_fg.dll': 'protected'}
        after = dict(before, **{'opennr/MochizukiNrRuntime.dll': 'new'})
        contracts.verify_preserved_files(before, after, {'opennr/MochizukiNrRuntime.dll'}, set())
        after['compat-assets/OptiScaler/libxess_fg.dll'] = 'changed'
        with self.assertRaisesRegex(contracts.GateError, 'protected'):
            contracts.verify_preserved_files(before, after, {'opennr/MochizukiNrRuntime.dll'}, set())

    def test_deletion_and_unlisted_addition_are_rejected(self):
        before = {'opennr/OptiScaler.dll': 'core', 'user.ini': 'saved'}
        for after in [{'opennr/OptiScaler.dll': 'core'}, dict(before, surprise='new')]:
            with self.assertRaises(contracts.GateError):
                contracts.verify_preserved_files(before, after, {'opennr/OptiScaler.dll'}, set())

    def test_reviewed_r4_plans_do_not_open_unrelated_documents(self):
        contracts.verify_source_scope([
            'docs/superpowers/specs/2026-11-28-r4-continuation.md',
            'docs/superpowers/plans/2026-11-28-r4-stability-continuation.md'])
        for name in ('docs/superpowers/specs/2026-11-28-r4-unreviewed.md',
                     'docs/superpowers/plans/2026-11-28-r4-provider-rewrite.md'):
            with self.subTest(name=name), self.assertRaisesRegex(contracts.GateError, 'scope'):
                contracts.verify_source_scope([name])


if __name__ == '__main__':
    unittest.main()
