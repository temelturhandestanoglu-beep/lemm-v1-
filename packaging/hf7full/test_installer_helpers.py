from pathlib import Path
import tempfile
import unittest

import run_installer


class TransactionEvidenceTests(unittest.TestCase):
    def test_daniel_cases_include_the_actual_x86_dxgi_route_and_keep_xefg(self):
        self.assertEqual(run_installer.CASE_ROUTES['daniel-dxgi'], 'dxgi')
        self.assertEqual(run_installer.CASE_ROUTES['daniel-x64'], 'x64')
        self.assertEqual(run_installer.CASE_ROUTES['empty-x64'], 'x64')
        settings = run_installer.DANIEL_SETTINGS
        self.assertEqual(settings['DlssNr']['NrBackend'], 'daniel')
        self.assertEqual(settings['DlssNr']['DanielEnabled'], 'true')
        self.assertEqual(settings['DlssNr']['MochiEnabled'], 'false')
        self.assertEqual(settings['FrameGen']['FGOutput'], 'XeFG')

    def test_rollback_preserves_only_explicit_latest_preferences(self):
        before = {'dxgi.dll': {'sha256': 'old binary'}, 'OptiScaler64/OptiScaler.ini': {'sha256': 'old ini'}}
        edits = {'OptiScaler64/OptiScaler.ini': {'sha256': 'new ini'}}
        expected = run_installer.rollback_expected(before, edits, 'dxgi')
        self.assertEqual(expected, {'dxgi.dll': before['dxgi.dll'], **edits})
        with self.assertRaisesRegex(ValueError, 'user configuration'):
            run_installer.rollback_expected(before, {'dxgi.dll': {'sha256': 'new binary'}}, 'dxgi')

    def test_manual_dxgi_fixture_pins_exact_delivered_cohort(self):
        self.assertEqual(run_installer.CASE_ROUTES['manual-hotfix-dxgi'], 'dxgi')
        self.assertEqual(set(run_installer.MANUAL_HOTFIX),
                         {run_installer.release.CORE, run_installer.release.NR,
                          run_installer.release.HOST, run_installer.release.DXGI})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in run_installer.MANUAL_HOTFIX:
                (root / Path(name).name).write_bytes(b'fake PE')
            with self.assertRaisesRegex(ValueError, 'Published hotfix binary differs'):
                run_installer.verify_manual_hotfix(root)

    def test_rollback_inventory_excludes_only_root_owned_history(self):
        with tempfile.TemporaryDirectory() as directory:
            game = Path(directory)
            for name in ('Game.exe', 'lemmylevni-h024-history/state.json', 'mod/lemmylevni-h024-history/user.bin'):
                path = game / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'fixture')
            self.assertEqual(set(run_installer.inventory(game)), {'Game.exe', 'mod/lemmylevni-h024-history/user.bin'})

    def test_project_projects_actual_proxy_location_and_keeps_user_file(self):
        live = {'Game.exe': {'bytes': 40}, 'OptiScaler64/keep.txt': {'bytes': 4}, 'dxgi.dll': {'bytes': 6}}
        payload = {run_installer.release.CORE: {'bytes': 100}, run_installer.release.HOST: {'bytes': 12},
                   run_installer.release.DXGI: {'bytes': 10}, 'opennr/input.dll': {'bytes': 50}}
        manifest = {'runtime': [{'destination': 'input.dll', 'source': 'opennr/input.dll'}]}
        projected = run_installer.projected(live, manifest, payload, 'dxgi', {'dlssnr-amd/weight.bin': 22})
        self.assertEqual(projected, {'Game.exe': 40, 'OptiScaler64/keep.txt': 4, 'dxgi.dll': 10,
                                    'OptiScaler64/OptiScaler.dll': 100, 'OptiScaler64/OptiScalerDx9Host.exe': 12,
                                    'OptiScaler64/input.dll': 50, 'OptiScaler64/dlssnr-amd/weight.bin': 22})


if __name__ == '__main__':
    unittest.main()
