"""Retired model data must not enter new installations or hide custom shaders."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('retired_payload_build', Path(__file__).with_name('build.py'))
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class RetiredPayload(unittest.TestCase):
    def test_retired_graph_assets_do_not_become_install_routes(self):
        old = [dict(destination='dlssnr-amd/' + name, source='old/' + name, sha256='a') for name in (
            'aco/experimental/records/x.nrp', 'experimental/model.delta',
            'aco/int4/shaders/g.spv', 'int4/settings.txt',
            'shaders/runtime/runtime_dehalo.spv', 'shaders/runtime/st_guard16.spv')]
        official = {'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED-ultra/shaders/g.spv': {'sha256': 'b'}}
        rows = build.runtime_routes(old, {'files': official})
        destinations = {row['destination'] for row in rows}
        self.assertEqual(destinations, {
            'dlssnr-amd/legacy104/shaders/runtime/runtime_dehalo.spv',
            'dlssnr-amd/legacy104/shaders/runtime/st_guard16.spv',
            'dlssnr-amd/shaders/runtime/st_guard16.spv',
            'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED-ultra/shaders/g.spv'})

    def test_removal_scope_keeps_other_providers_and_official_int4(self):
        before = [dict(destination='OptiScaler/provider.dll', source='provider.dll', sha256='safe')]
        official = {'dlssnr-amd/aco/int4/records/current.nrp': {'sha256': 'current'}}
        rows = build.runtime_routes(before, {'files': official})
        self.assertIn(before[0], rows)
        self.assertIn({'destination': 'dlssnr-amd/aco/int4/records/current.nrp',
                       'source': 'mochi110/dlssnr-amd/aco/int4/records/current.nrp', 'sha256': 'current'}, rows)


if __name__ == '__main__':
    unittest.main(verbosity=2)
