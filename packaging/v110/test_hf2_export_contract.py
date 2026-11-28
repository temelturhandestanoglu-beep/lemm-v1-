"""Current ABI checks stay separate from the unchanged historical release gates."""

from pathlib import Path
import unittest
from unittest.mock import patch

from hf2_export_fixture import (HF1_EXPORTS_SHA256, HF2_ADDITION, ROOT,
                                frozen_v104_fixture, hf1_definition, load_v104_fixture)


class Hf2ExportContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.definition = (ROOT / 'OptiScaler/Source.def').read_text(encoding='utf-8-sig')
        cls.fixture = load_v104_fixture()

    def test_live_core_preserves_all_hf1_names_and_ordinals_and_adds_only_attach(self):
        previous_definition = hf1_definition(self.definition, self.fixture)
        previous = self.fixture.exports(definition=previous_definition)
        current = self.fixture.exports(definition=self.definition)
        self.assertEqual(self.fixture.NEW, HF1_EXPORTS_SHA256)
        self.assertEqual(self.fixture.digest(previous), HF1_EXPORTS_SHA256)
        self.assertEqual(len(current), len(previous) + 1)
        self.assertEqual(set(current) - set(previous), {HF2_ADDITION})
        self.assertEqual(set(previous) - set(current), set())

    def test_frozen_defaults_keep_historical_pins_and_explicit_inputs_parse_verbatim(self):
        frozen = frozen_v104_fixture(self.definition)
        with patch.object(Path, 'read_text', side_effect=AssertionError('Fixture reread live source')):
            self.assertEqual(frozen.digest(frozen.exports(False)), self.fixture.OLD)
            self.assertEqual(frozen.digest(frozen.exports(True)), self.fixture.NEW)
            self.assertEqual(frozen.exports(definition=self.definition),
                             self.fixture.exports(definition=self.definition))
        self.assertNotIn(HF2_ADDITION, frozen.exports())
        self.assertIn(HF2_ADDITION, self.fixture.exports(definition=self.definition))

    def test_adapter_does_not_hide_missing_moved_renamed_or_extra_hf1_exports(self):
        anchor = 'LemmylevniBeginFrame103 @1457'
        self.assertEqual(self.definition.count(anchor), 1)
        mutations = {
            'missing': self.definition.replace(anchor, ''),
            'moved': self.definition.replace(anchor, 'LemmylevniBeginFrame103 @1460'),
            'renamed': self.definition.replace(anchor, 'UnexpectedBeginFrame103 @1457'),
            'extra': self.definition + '\nUnexpectedExport @1460\n',
            'implicit-extra': self.definition + '\nUnexpectedImplicitExport\n',
        }
        for name, definition in mutations.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                frozen_v104_fixture(definition)

    def test_adapter_rejects_missing_moved_duplicate_or_aliased_attach(self):
        anchor = 'LemmylevniAttachHostProgress @1459'
        self.assertEqual(self.definition.count(anchor), 1)
        mutations = {
            'missing': self.definition.replace(anchor, ''),
            'moved': self.definition.replace(anchor, 'LemmylevniAttachHostProgress @1460'),
            'duplicate-name': self.definition + '\nLemmylevniAttachHostProgress @1460\n',
            'duplicate-ordinal': self.definition + '\nUnexpectedExport @1459\n',
            'aliased': self.definition.replace(anchor, 'LemmylevniAttachHostProgress = Other @1459'),
        }
        for name, definition in mutations.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                frozen_v104_fixture(definition)


if __name__ == '__main__':
    unittest.main()
