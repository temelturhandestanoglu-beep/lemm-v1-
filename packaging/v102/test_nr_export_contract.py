"""Run the full delivered NR parser/mutation suite against this profile's private builder."""
import importlib.util
from pathlib import Path
import sys
from unittest.mock import patch

import recipe


ROOT = Path(__file__).resolve().parents[2]
path = ROOT / 'packaging/v100/test_nr_export_contract.py'
spec = importlib.util.spec_from_file_location('inherited_nr_export_fixtures', path)
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


class NrExportContractTests(fixtures.NrExportContractTests):
    def test_last_delivered_candidate_and_new_era_profiles_share_one_process(self):
        previous_path = ROOT / 'packaging/v100/recipe.py'
        with patch.dict(sys.modules), patch.object(sys, 'path', [str(previous_path.parent), *sys.path]):
            previous = fixtures.load('v100_export_profile_under_test', previous_path).component('build')
            current = recipe.component('build')
            self.assertEqual((previous.VERSION, current.VERSION), ('1.0', '1.02'))
            for exports, allowed in ((fixtures.NEW_EXPORTS, True), (fixtures.OLD_EXPORTS, False)):
                binary, report, identity = self.candidate(exports)
                for profile in (current, previous):
                    for validator in (profile.validate_binary, profile.legacy.validate_binary):
                        if allowed:
                            self.assertEqual(self.validate(validator, binary, report), identity)
                        else:
                            with self.assertRaisesRegex(RuntimeError, 'export'):
                                self.validate(validator, binary, report)
