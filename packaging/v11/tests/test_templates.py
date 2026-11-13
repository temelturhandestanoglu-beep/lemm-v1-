#!/usr/bin/env python3
"""Template editing must not create duplicate INI sections or language keys."""
import importlib.util
import configparser
import json
from pathlib import Path
import tempfile
import unittest

path = Path(__file__).resolve().parents[1] / 'finalize.py'
spec = importlib.util.spec_from_file_location('v11_finalizer', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Templates(unittest.TestCase):
    def check(self, original):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'OptiScaler.ini'
            path.write_bytes(original)
            module.clean_ini(path, host=True)
            text = path.read_text(encoding='utf-8-sig')
            self.assertEqual(text.count('[Menu]'), 1)
            self.assertEqual(text.count('Language=tr'), 1)
            self.assertNotIn('Language=en', text)
            self.assertIn('; Lemmylevni 1.1 — Türkçe kurulum şablonu.', text)
            self.assertNotIn('\ufeff', text)

    def test_existing_section_without_language(self):
        self.check('; çığ\r\n[Menu]\r\nScale=1\r\n[Other]\r\nKey=2\r\n'.encode())

    def test_existing_language(self):
        self.check('; çığ\n[Menu]\nLanguage=en\n'.encode())

    def test_new_menu_section(self):
        self.check('; çığ\n[DlssNr]\nNrBackend=mochizuki\n'.encode())

    def test_bom_not_relocated_into_ini_body(self):
        self.check(b'\xef\xbb\xbf[Menu]\r\nLanguage=en\r\n')

    def test_retired_policy_preserves_shared_values(self):
        policy=json.loads((Path(__file__).resolve().parents[2]/'h024/overlay/installer/retired-config.json').read_text())
        source='; English legacy help must not be shipped\n[DlssNr]\n'
        source+=''.join(key+'=7\n' for key in policy['sections']['DlssNr'])
        source+='DanielEnabled=true\nNeuralHub09Model=HT\nAmdModelScale=0.75\nAmdGraphicsWait=2\nAmdStallStandDownMs=2500\nMochizukiDynamicResolution=true\nRenoIntensity=1.5\nNrPersonStrength=0.8\n'
        source+='[Inputs]\nExternalNrInputs=true\n[User]\nAmdEveryFrame=99\n'
        for section in policy['removed_sections']:
            source+='['+section+']\nEnabled=true\n'
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'template.ini';file.write_text(source)
            module.clean_ini(file,host=True)
            text=file.read_text();ini=configparser.ConfigParser(interpolation=None);ini.read_string(text)
            for key in policy['sections']['DlssNr']:
                self.assertFalse(ini.has_option('DlssNr',key))
            for section in policy['removed_sections']:
                self.assertFalse(ini.has_section(section))
            self.assertFalse(ini.has_option('Inputs','ExternalNrInputs'))
            for key,value in {'AmdModelScale':'0.75','AmdGraphicsWait':'2','AmdStallStandDownMs':'2500','MochizukiDynamicResolution':'true','RenoIntensity':'1.5','NrPersonStrength':'0.8'}.items():
                self.assertEqual(ini.get('DlssNr',key),value)
            self.assertEqual(ini.get('User','AmdEveryFrame'),'99')
            self.assertNotIn('English legacy',text)


if __name__ == '__main__':
    unittest.main()
