#!/usr/bin/env python3
"""Historical 1.6.4 contract; current-source version is checked by test_release_source20."""
import importlib.util
from pathlib import Path
import unittest
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# These byte/commit/portable-archive rejection cases are version-independent.
Identity = load('release164_source_identity_cases', ROOT / 'tests/test_release_source163.py').Identity


class ReleaseVersion(unittest.TestCase):
    def test_historical_builder_stays_pinned_to_164(self):
        builder = load('release164_version_test', ROOT / 'packaging/v164/build.py')
        with tempfile.TemporaryDirectory() as temporary:
            header = Path(temporary) / 'resource.h'
            header.write_text('#define VER_FORK_VERSION "1.6.4"\n')
            self.assertEqual(builder.release_version(header), '1.6.4')
        self.assertEqual(builder.VERSION, '1.6.4')
        self.assertEqual(builder.BASE_VERSION, '1.6.3')
        self.assertEqual(builder.RELEASE_BUILD, 'D1-preview')


if __name__ == '__main__':
    unittest.main()
