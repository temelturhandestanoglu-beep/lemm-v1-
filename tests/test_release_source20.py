#!/usr/bin/env python3
"""Current2.0 release identity plus retained byte/commit/archive rejection tests."""
import importlib.util
from pathlib import Path
import unittest
ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


Identity = load("release20_source_identity_cases", ROOT / "tests/test_release_source163.py").Identity


class ReleaseVersion(unittest.TestCase):
    def test_current_source_and_full_builder_agree(self):
        builder = load("release20_version", ROOT / "packaging/v20/build.py")
        self.assertEqual(builder.release_version(), "2.0.0")
        self.assertEqual(builder.VERSION, "2.0.0")
        self.assertEqual(builder.BASE_VERSION, "1.6.4")
        self.assertEqual(builder.RELEASE_BUILD, "candidate.1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
