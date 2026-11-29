"""Run real PowerShell XeMFG profiles and a tiny non-executable installer fixture.

No game, GPU, Windows PE, neural model or vendor setup is executed. The packaged
matrix uses a private copy of the delivered installer's scripts, never its DLLs.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(os.environ.get('LEMMYLEVNI_PACING_BASE',
    '/workspace/library-files/lemmylevni-daniel-installfix-20261129/package'))
PWSH = os.environ.get('H024_PWSH') or shutil.which('pwsh') or (
    '/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain/tools/pwsh-7.4.6/pwsh')
EVIDENCE = None
PWSH_PROBE = None
FILES = ('installer/h024/transaction.ps1', 'installer/h024/install.ps1', 'installer/tr-TR.json')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inventory(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


class PacingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pacing112-')
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.evidence = (Path(EVIDENCE) / self._testMethodName) if EVIDENCE else self.work / 'evidence'
        self.evidence.mkdir(parents=True, exist_ok=True)
        self.env = dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off')

    def run_ps(self, label, script, *arguments):
        command = [str(PWSH), '-NoLogo', '-NoProfile', '-NonInteractive', '-File', str(script), *map(str, arguments)]
        run = subprocess.run(command, capture_output=True, text=True, env=self.env, timeout=90)
        (self.evidence / (label + '.log')).write_text(run.stdout + run.stderr)
        (self.evidence / (label + '-command.json')).write_text(json.dumps(dict(
            argv=command, exit_code=run.returncode, powershell_executed=True,
            windows_executed=os.name == 'nt', game_executed=False, gpu_executed=False), indent=2) + '\n')
        return run

    def profile_matrix(self, installer, packaged=False):
        out = self.evidence / 'matrix'
        arguments = ['-Installer', installer, '-Output', out]
        if packaged:
            arguments.append('-Packaged')
        run = self.run_ps('matrix', ROOT / 'tests/installer_pacing112.ps1', *arguments)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        cases = json.loads((out / 'cases.json').read_text())
        self.assertEqual(len(cases), 70 if packaged else 68)
        self.assertTrue(all(row['passed'] for row in cases))

    def copied_package(self):
        package = self.work / 'package'
        shutil.copytree(BASE / 'installer', package / 'installer')
        return package

    def adapter(self):
        path = ROOT / 'packaging/v112/pacing.py'
        self.assertTrue(path.is_file(), 'XeMFG profile packaging adapter is missing')
        return load('pacing112_test_adapter', path)

    def test_source_profile_matrix(self):
        self.profile_matrix(ROOT / 'packaging/h024/overlay/installer')

    def test_packaged_profiles_and_surgical_idempotent_overlay(self):
        package = self.copied_package()
        before = inventory(package)
        originals = {name: (package / name).read_bytes() for name in FILES}
        adapter = self.adapter()
        report = adapter.apply(package)
        after = inventory(package)
        self.assertEqual({name for name in before if before[name] != after[name]}, set(FILES))
        self.assertEqual(before.keys(), after.keys())
        # The material outside the authorized replacements must retain every
        # byte, including all delivered Daniel/HF7 functions and their imports.
        transaction = (package / FILES[0]).read_bytes()
        function = rb'(?ms)^function H024-MfgProfile\(.*?^\}'
        old_profile = re.search(function, originals[FILES[0]]).group()
        restored = re.sub(function, lambda _: old_profile, transaction)
        restored = restored.replace(b",[ValidateSet('auto','legacy','modern')][string]$XeMfgProfile='auto'", b'')
        restored = restored.replace(b'H024-MfgProfile $runtime $XeMfgProfile', b'H024-MfgProfile $runtime')
        self.assertEqual(restored, originals[FILES[0]], 'Unrelated packaged transaction bytes changed')
        # This delivered import is absent from the generic source installer.
        # Dropping it would break the real package despite passing helper tests.
        imports = next(line for line in originals[FILES[1]].splitlines() if b"'mochi110-assets.ps1'" in line)
        self.assertIn(imports, (package / FILES[1]).read_bytes())
        old_catalog = json.loads(originals[FILES[2]])
        new_catalog = json.loads((package / FILES[2]).read_bytes())
        self.assertEqual({key: new_catalog[key] for key in old_catalog}, old_catalog)
        self.assertEqual(set(new_catalog) - set(old_catalog), set(adapter.TRANSLATIONS))
        again = adapter.apply(package)
        self.assertEqual(inventory(package), after, 'Second overlay changed package bytes')
        self.assertTrue(report['changed'])
        self.assertFalse(again['changed'])
        (self.evidence / 'overlay.json').write_text(json.dumps(report, indent=2) + '\n')
        self.profile_matrix(package / 'installer', packaged=True)

    def test_overlay_unknown_target_fails_before_any_write(self):
        package = self.copied_package()
        target = package / FILES[1]
        target.write_bytes(target.read_bytes().replace(b"$Entry='auto'", b"$Entry='changed'", 1))
        before = inventory(package)
        with self.assertRaises(ValueError):
            self.adapter().apply(package)
        self.assertEqual(inventory(package), before)

    def test_actual_cli_selects_preserves_and_recovers_profile(self):
        binding = self.work / 'parameter-positions.ps1'
        binding.write_text(r'''param([string]$OldInstaller,[string]$NewInstaller)
$ErrorActionPreference='Stop'
function Positions($Command){
 $result=[ordered]@{}
 foreach($parameter in $Command.ParameterSets[0].Parameters){
  if($parameter.Position -ge 0){$result[$parameter.Name]=$parameter.Position}
 }
 return $result
}
$oldEntry=Positions (Get-Command (Join-Path $OldInstaller 'h024/install.ps1'))
. (Join-Path $OldInstaller 'h024/transaction.ps1')
$oldTransaction=Positions (Get-Command Invoke-H024)
$newEntry=Positions (Get-Command (Join-Path $NewInstaller 'h024/install.ps1'))
. (Join-Path $NewInstaller 'h024/transaction.ps1')
$newTransaction=Positions (Get-Command Invoke-H024)
foreach($pair in @(@('entry',$oldEntry,$newEntry),@('transaction',$oldTransaction,$newTransaction))){
 foreach($name in $pair[1].Keys){
  if($pair[2][$name] -ne $pair[1][$name]){throw "Legacy $($pair[0]) parameter $name moved from $($pair[1][$name]) to $($pair[2][$name])"}
 }
 $last=($pair[1].Values|Measure-Object -Maximum).Maximum+1
 if($pair[2]['XeMfgProfile'] -ne $last){throw "XeMfgProfile must be the final optional $($pair[0]) parameter"}
}
ConvertTo-Json -InputObject @{oldEntry=$oldEntry;newEntry=$newEntry;oldTransaction=$oldTransaction;newTransaction=$newTransaction} -Depth 5
''', encoding='utf-8')
        run = self.run_ps('parameter-positions', binding, '-OldInstaller', BASE / 'installer',
                          '-NewInstaller', ROOT / 'packaging/h024/overlay/installer')
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        helpers = load('pacing112_transaction_fixture', ROOT / 'tests/test_installer_stability_157.py')
        package, game = helpers.transaction_package(self.work / 'transaction')
        target = game / 'Game.exe'
        script = package / 'installer/h024/install.ps1'
        config = game / 'RTXMFG-Universal.json'
        plugin_config = game / 'OptiScaler/plugins/RTXMFG-Universal.json'
        plugin_config.parent.mkdir(parents=True, exist_ok=True)
        plugin_config.write_bytes(b'{ "latencyPacing": 1, "user": "sidecar" }\r\n')
        private = plugin_config.read_bytes()
        for label, profile, expected in (
            ('fresh', 'auto', 0), ('select-modern', 'modern', 2),
            ('keep-modern', 'auto', 2), ('recover-legacy', 'legacy', 0),
        ):
            run = self.run_ps(label, script, '-Target', target, '-Mode', 'mfg', '-XeMfgProfile', profile)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            value = json.loads(config.read_text())
            self.assertEqual(value['latencyPacing'], expected)
            self.assertEqual(plugin_config.read_bytes(), private)
            if label == 'fresh':
                value.update(followGame=False, mode='manual', multiplier=6, custom={'keep': [3, 4]})
                config.write_text(json.dumps(value))
            else:
                self.assertEqual((value['followGame'], value['mode'], value['multiplier'], value['custom']),
                                 (False, 'manual', 6, {'keep': [3, 4]}))
        before = inventory(game)
        run = self.run_ps('invalid', script, '-Target', target, '-XeMfgProfile', 'wrong')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('XeMFG', run.stdout + run.stderr)
        self.assertEqual(inventory(game), before, 'Invalid CLI selection changed live files or history')


class EvidenceResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cases = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.cases.append(dict(name=test.id(), passed=True))

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.cases.append(dict(name=test.id(), passed=False, error=str(err[1])))

    def addError(self, test, err):
        super().addError(test, err)
        self.cases.append(dict(name=test.id(), passed=False, error=str(err[1])))


def save_report(out, result):
    out.mkdir(parents=True, exist_ok=True)
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    cases = list(result.cases)
    for path in sorted(out.glob('*/matrix/cases.json')):
        cases.extend(dict(case, name=path.parent.parent.name + '/' + case['name'])
                     for case in json.loads(path.read_text()))
    commands = []
    for path in sorted(out.glob('*/*-command.json')):
        command = json.loads(path.read_text())
        log = path.with_name(path.name.replace('-command.json', '.log'))
        commands.append(dict(command, log=log.relative_to(out).as_posix(), log_sha256=sha(log)))
    source = [ROOT / 'packaging/h024/overlay' / name for name in FILES]
    source += [ROOT / 'packaging/v112/pacing.py', Path(__file__), ROOT / 'tests/installer_pacing112.ps1']
    report = dict(schema=1, passed=result.wasSuccessful() and PWSH_PROBE['exit_code'] == 0
                  and PWSH_PROBE['version'] == '7.4.6', cases=cases, commands=commands,
                  source_revision=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                  source_sha256={path.relative_to(ROOT).as_posix(): sha(path) for path in source if path.is_file()},
                  base_transaction_sha256=sha(BASE / FILES[0]),
                  powershell_executed=bool(commands), powershell_version=PWSH_PROBE['version'],
                  powershell_sha256=PWSH_PROBE['sha256'], powershell_probe=PWSH_PROBE,
                  windows_game_executed=False, gpu_executed=False)
    (out / 'results.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')


def probe_powershell(out):
    binary = Path(shutil.which(str(PWSH)) or PWSH).resolve()
    command = [str(binary), '-NoLogo', '-NoProfile', '-NonInteractive', '-Command',
               '$PSVersionTable.PSVersion.ToString()']
    run = subprocess.run(command, capture_output=True, text=True, timeout=30,
                         env=dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off'))
    log = (run.stdout + run.stderr).encode()
    if out:
        out.mkdir(parents=True, exist_ok=True)
        (out / 'powershell-version.log').write_bytes(log)
    return dict(argv=command, exit_code=run.returncode, version=run.stdout.strip(),
                sha256=hashlib.sha256(binary.read_bytes()).hexdigest(), log='powershell-version.log',
                log_sha256=hashlib.sha256(log).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--pwsh', default=PWSH)
    args, remaining = parser.parse_known_args()
    EVIDENCE, BASE, PWSH = args.out, args.base, args.pwsh
    PWSH_PROBE = probe_powershell(EVIDENCE)
    program = unittest.main(argv=[sys.argv[0], *remaining], exit=False,
                            testRunner=unittest.TextTestRunner(verbosity=2, resultclass=EvidenceResult))
    if EVIDENCE:
        save_report(Path(EVIDENCE), program.result)
    raise SystemExit(0 if program.result.wasSuccessful() and PWSH_PROBE['exit_code'] == 0
                     and PWSH_PROBE['version'] == '7.4.6' else 1)
