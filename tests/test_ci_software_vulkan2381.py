"""Run the workflow's actual ICD selection against old/new installed Mesa layouts."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
STEPS = yaml.safe_load((ROOT / '.github/workflows/birim-testleri.yml').read_text())['jobs']['test']['steps']
GROUPS = ('2.3.6 F5 Trust shader', '2.3.8.1 canlı NR geçişi')


class SoftwareVulkanSelectionTests(unittest.TestCase):
    def select(self, group, layout, install=False, explicit=False):
        code = next(step['run'] for step in STEPS if step.get('name', '').startswith(group))
        start = code.find('select_software_icd()')
        if start < 0:
            start = code.index('icd=${')
        end = (code.index('sha256sum "$dxc" "$icd"') if group == GROUPS[0] else
               code.index('LEMMYLEVNI_TEST_VK_ICD="$icd" python3'))
        selection = code[start:end]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            mesa, chrome, binaries = root / 'mesa', root / 'chrome', root / 'bin'
            for directory in (mesa, chrome, binaries):
                directory.mkdir()
            driver = (chrome / 'vk_swiftshader_icd.json' if layout == 'swiftshader' else
                      mesa / ('lvp_icd.x86_64.json' if layout == 'legacy' else 'lvp_icd.json'))
            if layout != 'missing' and not install:
                driver.write_text(json.dumps({'ICD': {'library_path': 'libvulkan_lvp.so'}}))
            compiler = binaries / 'dxc'
            compiler.write_text('#!/bin/sh\nexit 0\n')
            compiler.chmod(0o755)
            sudo = binaries / 'sudo'
            sudo.write_text('#!/bin/sh\nset -eu\n[ "$1" = apt-get ]\n'
                            'if [ "$2" = install ]; then printf "%s\\n" "{}" > "$FAKE_INSTALL_ICD"; fi\n')
            sudo.chmod(0o755)
            env = {key: value for key, value in os.environ.items() if not key.startswith('LEMMYLEVNI_')}
            env.update(PATH=str(binaries) + ':' + env.get('PATH', ''), dxc=str(compiler),
                       GITHUB_ACTIONS='true' if install else 'false', FAKE_INSTALL_ICD=str(driver))
            if explicit:
                driver = root / 'explicit.json'
                driver.write_text('{}')
                env['LEMMYLEVNI_VULKAN_ICD'] = str(driver)
                env['LEMMYLEVNI_TEST_VK_ICD'] = str(driver)
            selection = selection.replace('/usr/share/vulkan/icd.d', str(mesa))
            selection = selection.replace('/usr/lib/chromium', str(chrome))
            result = subprocess.run(['bash', '-c', 'set -euo pipefail\n' + selection +
                '\ntest -f "$icd"\nprintf "SELECTED_ICD=%s\\n" "$icd"\n'], env=env, capture_output=True, text=True)
            selected = [line[len('SELECTED_ICD='):] for line in result.stdout.splitlines()
                        if line.startswith('SELECTED_ICD=')]
            return result.returncode, selected[0] if len(selected) == 1 else '', result.stderr, str(driver)

    def test_existing_legacy_mesa_is_selected(self):
        for group in GROUPS:
            with self.subTest(group=group):
                code, selected, error, expected = self.select(group, 'legacy')
                self.assertEqual(code, 0, error)
                self.assertEqual(selected, expected)

    def test_existing_current_mesa_is_selected(self):
        for group in GROUPS:
            with self.subTest(group=group):
                code, selected, error, expected = self.select(group, 'current')
                self.assertEqual(code, 0, error)
                self.assertEqual(selected, expected)

    def test_installation_is_followed_by_fresh_icd_discovery(self):
        for group in GROUPS:
            with self.subTest(group=group):
                code, selected, error, expected = self.select(group, 'current', install=True)
                self.assertEqual(code, 0, error)
                self.assertEqual(selected, expected)

    def test_existing_swiftshader_is_selected(self):
        for group in GROUPS:
            with self.subTest(group=group):
                code, selected, error, expected = self.select(group, 'swiftshader')
                self.assertEqual(code, 0, error)
                self.assertEqual(selected, expected)

    def test_explicit_driver_selection_is_preserved(self):
        for group in GROUPS:
            with self.subTest(group=group):
                code, selected, error, expected = self.select(group, 'current', explicit=True)
                self.assertEqual(code, 0, error)
                self.assertEqual(selected, expected)

    def test_missing_driver_cannot_pass_the_gate(self):
        for group in GROUPS:
            with self.subTest(group=group):
                code, _, _, _ = self.select(group, 'missing')
                self.assertNotEqual(code, 0)


if __name__ == '__main__':
    unittest.main()
