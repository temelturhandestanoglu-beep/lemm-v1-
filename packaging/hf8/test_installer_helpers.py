from pathlib import Path
import tempfile
import unittest

import run_installer


class TransactionEvidenceTests(unittest.TestCase):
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
