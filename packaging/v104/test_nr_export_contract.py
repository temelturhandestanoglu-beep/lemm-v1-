"""Run the full delivered NR parser/mutation suite against this profile's private builder."""
import importlib.util
from pathlib import Path
import sys
from unittest.mock import patch

import recipe
import export_fixture


ROOT = Path(__file__).resolve().parents[2]
path = ROOT / 'packaging/v100/test_nr_export_contract.py'
spec = importlib.util.spec_from_file_location('inherited_nr_export_fixtures', path)
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


class NrExportContractTests(fixtures.NrExportContractTests):
    def staging_fixture(self,exports=fixtures.NEW_EXPORTS):
        tree,catalog,info,replacements=super().staging_fixture(exports)
        relative=self.builder.ROUTES['core']
        base=tree/relative
        candidate,report,_=replacements['core']
        base.write_bytes(export_fixture.pe(fixtures.pe_bytes(()),export_fixture.exports(False)))
        candidate.write_bytes(export_fixture.pe(fixtures.pe_bytes(()),export_fixture.exports(True)))
        old=self.builder.common.file_identity(base);new=self.builder.common.file_identity(candidate)
        self.assertEqual(old['exports_sha256'],export_fixture.OLD)
        self.assertEqual(new['exports_sha256'],export_fixture.NEW)
        next(x for x in catalog['components'][0]['files'] if x['source']==relative).update(old)
        report.update(sha256=new['sha256'],bytes=new['bytes'])
        replacements['core']=(candidate,report,new)
        return tree,catalog,info,replacements

    def test_core_adds_only_named_scope_exports_without_ordinal_changes(self):
        old=export_fixture.exports(False);new=export_fixture.exports(True)
        self.assertEqual(export_fixture.digest(old),export_fixture.OLD)
        self.assertEqual(export_fixture.digest(new),export_fixture.NEW)
        self.assertEqual(len(new),len(old)+2)
        self.assertEqual(set(new)-set(old),{(1457,'LemmylevniBeginFrame103'),(1458,'LemmylevniEndFrame103')})

    def test_explicit_export_duplicates_are_rejected_before_link(self):
        definition=(ROOT/'OptiScaler/Source.def').read_text()
        for extra in ('DllCanUnloadNow = _DllCanUnloadNow PRIVATE @189',
                      'DuplicateOrdinal = _DllCanUnloadNow PRIVATE @189',
                      'DllCanUnloadNow = _DllCanUnloadNow PRIVATE @1459'):
            with self.assertRaisesRegex(ValueError,'Duplicate explicit export'):
                export_fixture.exports(definition=definition+'\n'+extra+'\n')

    def test_last_delivered_candidate_and_new_era_profiles_share_one_process(self):
        previous_path = ROOT / 'packaging/v100/recipe.py'
        with patch.dict(sys.modules), patch.object(sys, 'path', [str(previous_path.parent), *sys.path]):
            previous = fixtures.load('v100_export_profile_under_test', previous_path).component('build')
            current = recipe.component('build')
            self.assertEqual((previous.VERSION, current.VERSION), ('1.0', '1.04'))
            for exports, allowed in ((fixtures.NEW_EXPORTS, True), (fixtures.OLD_EXPORTS, False)):
                binary, report, identity = self.candidate(exports)
                for profile in (current, previous):
                    for validator in (profile.validate_binary, profile.legacy.validate_binary):
                        if allowed:
                            self.assertEqual(self.validate(validator, binary, report), identity)
                        else:
                            with self.assertRaisesRegex(RuntimeError, 'export'):
                                self.validate(validator, binary, report)
