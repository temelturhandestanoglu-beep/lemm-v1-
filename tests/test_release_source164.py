#!/usr/bin/env python3
"""Current 1.6.4 version contract plus the retained source identity rejection suite."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# These byte/commit/portable-archive rejection cases are version-independent.
Identity = load('release164_source_identity_cases', ROOT / 'tests/test_release_source163.py').Identity


class ReleaseVersion(unittest.TestCase):
    def test_current_source_and_full_builder_agree(self):
        builder = load('release164_version_test', ROOT / 'packaging/v164/build.py')
        self.assertEqual(builder.release_version(), '1.6.4')
        self.assertEqual(builder.VERSION, '1.6.4')
        self.assertEqual(builder.BASE_VERSION, '1.6.3')
        self.assertEqual(builder.RELEASE_BUILD, 'D1-preview')


if __name__ == '__main__':
    unittest.main()
