#!/usr/bin/env python3
"""Historical 2.0 builder contract plus retained byte/commit/archive rejection tests."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


Identity = load("release20_source_identity_cases", ROOT / "tests/test_release_source163.py").Identity


class ReleaseVersion(unittest.TestCase):
    def test_historical_header_and_full_builder_agree(self):
        builder = load("release20_version", ROOT / "packaging/v20/build.py")
        # The active product now has its own 2.1 identity test. Keep the old
        # builder's exact version gate exercised against a historical header.
        with tempfile.TemporaryDirectory() as directory:
            header = Path(directory) / "resource.h"
            header.write_text('#define VER_FORK_VERSION "2.0.0"\n')
            self.assertEqual(builder.release_version(header), "2.0.0")
            header.write_text('#define VER_FORK_VERSION "2.1.0"\n')
            with self.assertRaises(RuntimeError):
                builder.release_version(header)
        self.assertEqual(builder.VERSION, "2.0.0")
        self.assertEqual(builder.BASE_VERSION, "1.6.4")
        self.assertEqual(builder.RELEASE_BUILD, "candidate.1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
