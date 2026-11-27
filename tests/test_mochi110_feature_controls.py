"""Complete official control-to-production source coverage; no GPU execution claim."""
import configparser
import importlib.util
import json
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('mochi110_contracts', ROOT / 'packaging/v110/contracts.py')
contracts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contracts)


class FeatureControls(unittest.TestCase):
    def test_installer_adapter_election_uses_the_same_compatibility_controls(self):
        core = (ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h').read_text()
        keys = (ROOT / 'OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc').read_text()
        expected = {'nr' + key.lower() for key in re.findall(r'MZR_[FUB]\(MochizukiReno([A-Za-z0-9_]+),', keys)}
        additional = core[core.index('for(const auto* allowed:'):core.index('struct LayerModelRequests')]
        expected.update(key.lower() for key in re.findall(r'"([A-Za-z0-9]+)"', additional))
        installer = (ROOT / 'packaging/v110/mochi-assets.ps1').read_text()
        allow = installer.split('$script:Mochi110CompatibilityRenoKeys=@(', 1)[1].split('\n)', 1)[0]
        self.assertEqual(set(re.findall(r"'([a-z0-9_]+)'", allow)), expected)

    def test_every_pinned_default_and_extended_control_has_a_real_binding(self):
        record = json.loads((ROOT / 'provenance/mochi110-features.json').read_text())
        defaults = configparser.ConfigParser(interpolation=None, strict=True)
        defaults.optionxform = str
        defaults.read(ROOT / 'provenance/mochi110-defaults.ini')
        keys = {section + '.' + key for section in defaults.sections() for key in defaults[section]}
        self.assertEqual(len(keys), 217)
        verified = contracts.verify_features(record, keys, ROOT)
        self.assertEqual(verified['gate'], 'source-integration-only')
        self.assertFalse(record['physical_gpu_executed'])
        rows = record['setting_bindings']
        self.assertEqual(len(rows), len({row['control'] for row in rows}))
        self.assertEqual({row['control'] for row in rows}, keys | set(record['additional_official_settings']))
        features = {row['id']: row for row in record['features']}
        for row in rows:
            with self.subTest(control=row['control']):
                self.assertIn(row['control'], features[row['feature']]['controls'])
                parser = row['parser']
                path = ROOT / contracts.safe_path(parser['path'])
                self.assertTrue(path.is_file())
                self.assertIn(parser['symbol'], path.read_text())
                for target in row['ui']:
                    name, separator, symbol = target.partition('::')
                    path = ROOT / contracts.safe_path(name)
                    self.assertTrue(path.is_file(), target)
                    if separator:
                        self.assertIn(symbol, path.read_text(), target)
                if row['control'] in keys:
                    section, key = row['control'].split('.', 1)
                    self.assertEqual(row['shipped_default'], defaults[section][key])
        layers = record['dynamic_layers']
        self.assertEqual(layers['number_range'], [1, 9999])
        self.assertEqual(set(layers['control_keys']), {'Enabled', 'Processing', 'Placement', 'Network', 'ToggleKey'})
        self.assertEqual(set(layers['processing_values']), {'RenoDX', 'wilsjo2'})
        self.assertEqual(set(layers['placement_values']), {'before', 'after', 'present'})
        for key in layers['renodx_keys']:
            self.assertIn('RenoDX.' + key, {row['control'] for row in rows})
        for key in layers['wilsjo2_keys']:
            self.assertIn('wilsjo2.' + key, {row['control'] for row in rows})

    def test_native_controls_cannot_bypass_the_shared_production_owner(self):
        record = json.loads((ROOT / 'provenance/mochi110-features.json').read_text())
        # Each official feature records the complete entry chain, not only a
        # vendored implementation that might never be called by the product.
        required = {
            ('OptiScaler/dlssnr/backend/MochizukiRouteController.cpp', 'api.Initialize(&init)'),
            ('OptiScaler/dlssnr/backend/MochizukiNative.cpp', 'MochizukiNativeGetApi'),
            ('third_party/mochizuki/windows/src/pe/nr_asi_main.cpp', 'install_native'),
        }
        bound = {row['feature'] for row in record['setting_bindings']}
        for feature in record['features']:
            if feature['id'] not in bound:
                continue
            with self.subTest(feature=feature['id']):
                self.assertTrue(required <= {(row['path'], row['symbol']) for row in feature['execution']})
                self.assertIn('tests/mochi110_native_owner.cpp', feature['tests'])
                self.assertIn('tests/test_mochi110_route_gate.cpp', feature['tests'])
                self.assertFalse(feature['physical_gpu_executed'])
                self.assertTrue(feature['verification_scope'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
