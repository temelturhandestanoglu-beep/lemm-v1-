"""Keep the 1.04 regressions with historical fixture input and a live version check."""
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

from hf2_export_fixture import frozen_v104_fixture

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


class CurrentVersionContract(unittest.TestCase):
    def test_actual_resource_keeps_upstream_api_and_fork_pe_versions_separate(self):
        header = ROOT / 'OptiScaler/resource.h'
        text = header.read_text(encoding='utf-8-sig')
        for name, expected in [('VER_FORK_VERSION', '1.1.9.1'), ('VER_FORK_RELEASE_BUILD', 'release-1.1.9.1')]:
            self.assertEqual(re.findall(r'^\s*#\s*define\s+' + name + r'\s+"([^"\r\n]+)"\s*$', text, re.M), [expected])
        compiler = shutil.which('c++')
        self.assertIsNotNone(compiler)
        source = r'''#define OPTISCALER_BUILD_METADATA
#define _DEBUG
#include "resource.h"
#include <string_view>
constexpr unsigned file[] = {VER_FILE_VERSION};
constexpr unsigned product[] = {VER_PRODUCT_VERSION};
static_assert(file[0] == 1 && file[1] == 1 && file[2] == 9 && file[3] == 1);
static_assert(product[0] == 1 && product[1] == 1 && product[2] == 9 && product[3] == 1);
static_assert(std::string_view(OPTI_VERSION) == "10.0.0");
static_assert(std::string_view(VER_FORK_VERSION) == "1.1.9.1");
static_assert(std::string_view(VER_FORK_RELEASE_BUILD) == "release-1.1.9.1");
static_assert(std::string_view(VER_FILE_VERSION_STR) == "1.1.9.1");
static_assert(std::string_view(VER_PRODUCT_VERSION_STR) == "1.1.9.1");
static_assert(std::string_view(VER_FORK_LABEL) == "1.1.9.1");
static_assert(std::string_view(VER_DISPLAY_VERSION_STR) == "1.1.9.1-lemmylevni (Debug) (Debug Build)");
'''
        result = subprocess.run([compiler, '-std=c++17', '-fsyntax-only', '-x', 'c++',
                                 '-I', str(header.parent), '-'], input=source, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = (ROOT / 'OptiScaler/OptiScaler.rc').read_bytes()
        resource = data.decode('utf-16') if data.startswith((b'\xff\xfe', b'\xfe\xff')) else data.decode('utf-8')
        self.assertRegex(resource, r'\bFILEVERSION\s+VER_FILE_VERSION\b')
        self.assertRegex(resource, r'\bPRODUCTVERSION\s+VER_PRODUCT_VERSION\b')
        self.assertRegex(resource, r'"FileVersion",\s+VER_FILE_VERSION_STR\b')
        self.assertRegex(resource, r'"ProductVersion",\s+VER_PRODUCT_VERSION_STR\b')


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def load_tests(loader, tests, pattern):
    # Every historical test is retained verbatim except its assertion that the
    # *current* header still says 1.04 rc2. The replacement checks all the same
    # current fork PE/display identity while preserving the upstream API version.
    suite, replaced, adapted = unittest.TestSuite(), 0, 0
    sys.path.insert(0, str(HERE.parent / 'v104'))
    for path in sorted((HERE.parent / 'v104').glob('test_*.py')):
        spec = importlib.util.spec_from_file_location('v110_historical_' + path.stem, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        if path.name == 'test_nr_export_contract.py':
            # Only this historical test module receives frozen default input.
            # Its assertions, explicit mutation inputs and release gates stay
            # unchanged; test_hf2_export_contract checks the live added ABI.
            module.export_fixture = frozen_v104_fixture()
            adapted += 1
        for case in flatten(loader.loadTestsFromModule(module)):
            if case.id().endswith('ReleaseContractTests.test_actual_resource_keeps_upstream_file_and_new_product_versions_separate'):
                suite.addTests(loader.loadTestsFromTestCase(CurrentVersionContract))
                replaced += 1
            else:
                suite.addTest(case)
    if replaced != 1:
        raise RuntimeError('The exact historical live-header contract could not be replaced')
    if adapted != 1:
        raise RuntimeError('The exact historical export fixture could not be adapted')
    return suite
