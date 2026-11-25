"""Run the unchanged integrated-installer checks against the current release profile."""
import importlib.util
from pathlib import Path
import unittest

import recipe


def load_tests(loader, tests, pattern):
    inherited = Path(__file__).resolve().parents[1] / 'v238'
    for name in ('test_integrated_fixtures', 'test_integrated_metadata', 'test_payload_cleanup'):
        spec = importlib.util.spec_from_file_location('v2382_inherited_' + name, inherited / (name + '.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        tests.addTests(loader.loadTestsFromModule(module))
    return tests
