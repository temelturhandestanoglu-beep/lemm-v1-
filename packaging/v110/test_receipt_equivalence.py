"""Run the generated asset receipt and the actual stable-metadata preservation code."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location('receipt110_builder', HERE / 'build.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class ReceiptEquivalence(unittest.TestCase):
    def test_repeat_cleanup_preserves_rollback_but_real_asset_changes_do_not(self):
        transaction = ROOT / 'packaging/h024/overlay/installer/h024/transaction.ps1'
        lines = [line.strip() for line in transaction.read_text(encoding='utf-8-sig').splitlines()
                 if 'H024-WriteJson ' in line and 'model_files=@($assets.files)' in line]
        self.assertEqual(len(lines), 1)
        receipt = build.patch_asset_receipt(lines[0])
        pwsh = shutil.which('pwsh')
        self.assertIsNotNone(pwsh, 'PowerShell is required to execute the production receipt regression')
        with tempfile.TemporaryDirectory(prefix='mochi110-receipt-') as temporary:
            root = Path(temporary)
            (root / 'receipt.ps1').write_text(receipt, encoding='utf-8')
            script = root / 'test.ps1'
            script.write_text(r'''
param([string]$Transaction,[string]$Out)
$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($Transaction,[ref]$tokens,[ref]$errors)
if($errors.Count){throw 'Production transaction parse failed'}
$needed=@('H024-Json','H024-Hash','H024-WriteJson','H024-Read','H024-PreserveEquivalentAssets')
foreach($name in $needed){
 $fn=@($ast.EndBlock.Statements|Where-Object {$_ -is [Management.Automation.Language.FunctionDefinitionAst] -and $_.Name -eq $name})
 if($fn.Count -ne 1){throw ('Missing production function: '+$name)}
 . ([scriptblock]::Create($fn[0].Extent.Text))
}
$statement=[scriptblock]::Create([IO.File]::ReadAllText((Join-Path $Out 'receipt.ps1')))
$first=Join-Path $Out 'first';$repeat=Join-Path $Out 'repeat'
$packageHash='fixed-package-identity';$layout=@{bit=64};$runtimeRecords=@()
$assets=@{files=@(@{path='dlssnr-amd/model.bin';sha256=('a'*64);bytes=123});mochizuki=$true;model_source=$null;
 int4=@{reason='retired';files_ready=$false};mochi110=@{schema=110;selected=@(@{model='CC_SMALL_FP8';layers=0})}}
$runtime=$first
$retiredMochi=@{schema=1;removed=@('dlssnr-amd/experimental/known.spv');removed_bytes=123;absent=10;candidate_count=11}
. $statement
$runtime=$repeat
$retiredMochi=@{schema=1;removed=@();removed_bytes=0;absent=11;candidate_count=11}
. $statement
$old=Join-Path $first 'OptiScaler/h024-assets.json';$next=Join-Path $repeat 'OptiScaler/h024-assets.json'
H024-PreserveEquivalentAssets $first $repeat
if((H024-Hash $old) -cne (H024-Hash $next)){throw 'Repeated cleanup replaced the preceding real rollback target'}
# Genuine asset, selected-model and package changes must remain observable.
$assets.files[0].sha256='b'*64
. $statement
H024-PreserveEquivalentAssets $first $repeat
if((H024-Hash $old) -ceq (H024-Hash $next)){throw 'A genuine model-file change was hidden'}
$assets.files[0].sha256='a'*64;$assets.mochi110.selected[0].model='CC_SILVER_AARDWOLD'
. $statement
H024-PreserveEquivalentAssets $first $repeat
if((H024-Hash $old) -ceq (H024-Hash $next)){throw 'A genuine model selection change was hidden'}
$assets.mochi110.selected[0].model='CC_SMALL_FP8';$packageHash='new-package-identity'
. $statement
H024-PreserveEquivalentAssets $first $repeat
if((H024-Hash $old) -ceq (H024-Hash $next)){throw 'A genuine package change was hidden'}
Write-Output 'PASS repeat identity and three genuine-change boundaries'
''', encoding='utf-8')
            result = subprocess.run([pwsh, '-NoLogo', '-NoProfile', '-NonInteractive', '-File', str(script),
                                     '-Transaction', str(transaction), '-Out', str(root)],
                                    capture_output=True, text=True,
                                    env=dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off'))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('PASS repeat identity and three genuine-change boundaries', result.stdout)


if __name__ == '__main__':
    unittest.main()
