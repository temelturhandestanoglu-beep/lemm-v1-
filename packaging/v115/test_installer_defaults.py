#!/usr/bin/env python3
"""Real PowerShell profile behavior: missing defaults, customized values, and XeMFG."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent

HARNESS = r'''param([string]$Package,[string]$Output,[string]$E5Included)
$includeFence=($E5Included -ceq 'true')
$ErrorActionPreference='Stop'
. (Join-Path $Package 'installer/modern.ps1')
. (Join-Path $Package 'installer/h024/transaction.ps1')
[IO.Directory]::CreateDirectory($Output)|Out-Null
$rows=New-Object System.Collections.Generic.List[object]
function Check($ok,$message){if(-not $ok){throw $message}}
foreach($bits in @(32,64)){foreach($profile in @('auto','legacy','modern')){foreach($kind in @('fresh','upgrade-missing','upgrade-custom','daniel-missing','daniel-custom')){
 $name="$bits-$profile-$kind";$case=Join-Path $Output $name;[IO.Directory]::CreateDirectory($case)|Out-Null
 $path=Join-Path $case 'OptiScaler.ini';$custom=$kind.EndsWith('custom');$existing=$kind -ne 'fresh'
 $backend=if($kind.StartsWith('daniel')){'daniel'}else{'mochizuki'}
 $text="; kullanıcı çığ ve yorum`r`n[DlssNr]`r`nNrBackend=$backend`r`nEnabled=true`r`nApplyAfterRR=false`r`nPresentWithoutUpscaler=true`r`nPasses=3`r`nFastStrength=2`r`nQuality=3`r`n"
 if($custom){$text+="f5confidenceenterpercent = 42 ; korunur`r`nF5ConfidenceExitPercent=7`r`nnRpReSeNtWaItCaPmS = 0 ; özgün bekleme`r`nnRcHrOmAfIdElItY = 0.375 ; özgün renk`r`nf5autoffxpercent = 45 ; özgün F5`r`nglfginputwaitms = 8 ; özgün GL`r`n"}
 $text+="[FrameGen]`r`nEnabled=true`r`nFGInput=Upscaler`r`nFGOutput=XeFG`r`n"
 if($custom){$text+="LemmylevniXeFgPacing=off ; kullanici`r`n"}
 $text+="[XeFG]`r`nXeFGFlipQueue=off`r`nNumFramesToGenerate=5`r`n[User]`r`nKeep=çığ`r`nUnknown115 = özel ; kullanıcı satırı`r`n"
 if($custom){$text+="[Menu]`r`nlEmMyLeVnIsTaTuSlInE = true ; kullanıcı ayarı`r`n"}
 if($custom -and $includeFence){$text+="[DxgiX86]`r`nsHaReDfEnCe = true ; özgün fence`r`n"}
 [IO.File]::WriteAllText($path,$text,(New-Object Text.UTF8Encoding($false)))
 $mfg=Join-Path $case 'RTXMFG-Universal.json'
 if($existing){[IO.File]::WriteAllText($mfg,'{"latencyPacing":1,"multiplier":5,"other":{"keep":true}}')}
 try{
  if($bits -eq 32){H024-X86Profile $path mochizuki tr $existing auto}else{H024-Profile $path mochizuki tr auto $existing}
  H024-MfgProfile $case $profile
  $enter=if($custom){'42'}else{'15'};$exit=if($custom){'7'}else{'10'};$cap=if($custom){'0'}else{'100'};$pace=if($custom){'off'}else{'auto'}
  Check ((H024-IniValue $path DlssNr F5ConfidenceEnterPercent '<missing>') -ceq $enter) 'F5ConfidenceEnterPercent default/preservation failed'
  Check ((H024-IniValue $path DlssNr F5ConfidenceExitPercent '<missing>') -ceq $exit) 'F5ConfidenceExitPercent default/preservation failed'
  Check ((H024-IniValue $path FrameGen LemmylevniXeFgPacing '<missing>') -ceq $pace) 'LemmylevniXeFgPacing default/preservation failed'
  $chroma=if($custom){'0.375'}else{'0'}
  $status=if($custom){'true'}else{'false'}
  $newErrors=@()
  if((H024-IniValue $path DlssNr NrPresentWaitCapMs '<missing>') -cne $cap){$newErrors+='NrPresentWaitCapMs default/preservation failed'}
  if((H024-IniValue $path DlssNr NrChromaFidelity '<missing>') -cne $chroma){$newErrors+='NrChromaFidelity default/preservation failed'}
  if((H024-IniValue $path Menu LemmylevniStatusLine '<missing>') -cne $status){$newErrors+='LemmylevniStatusLine default/preservation failed'}
  $autoFfx=if($custom){'45'}else{'0'};$glWait=if($custom){'8'}else{'0'}
  if((H024-IniValue $path DlssNr F5AutoFfxPercent '<missing>') -cne $autoFfx){$newErrors+='F5AutoFfxPercent default/preservation failed'}
  if((H024-IniValue $path DlssNr GlFgInputWaitMs '<missing>') -cne $glWait){$newErrors+='GlFgInputWaitMs default/preservation failed'}
  $fence=if(-not $includeFence){'<missing>'}elseif($custom){'true'}else{'false'}
  if((H024-IniValue $path DxgiX86 SharedFence '<missing>') -cne $fence){$newErrors+='SharedFence inclusion/default/preservation failed'}
  Check ($newErrors.Count -eq 0) ($newErrors -join '; ')
  $written=[IO.File]::ReadAllText($path)
  Check ($written.Contains('Unknown115 = özel ; kullanıcı satırı')) 'Unknown key/comment bytes changed'
  Check ($written.Contains('; kullanıcı çığ ve yorum')) 'User comment changed'
  if($custom){
   Check ($written.Contains('nRpReSeNtWaItCaPmS = 0 ; özgün bekleme')) 'Existing wait cap key case/spacing/value/comment changed'
   Check ($written.Contains('nRcHrOmAfIdElItY = 0.375 ; özgün renk')) 'Existing chroma key case/spacing/value/comment changed'
   Check ($written.Contains('f5autoffxpercent = 45 ; özgün F5')) 'Existing F5-auto bytes changed'
   Check ($written.Contains('glfginputwaitms = 8 ; özgün GL')) 'Existing GL wait bytes changed'
   if($includeFence){Check ($written.Contains('sHaReDfEnCe = true ; özgün fence')) 'Existing shared-fence bytes changed'}
   Check ($written.Contains('f5confidenceenterpercent = 42 ; korunur')) 'Existing F5 key case/comment changed'
   Check ($written.Contains('lEmMyLeVnIsTaTuSlInE = true ; kullanıcı ayarı')) 'Existing status key case/spacing/value/comment changed'
  }
  Check ((H024-IniValue $path DlssNr Passes '') -eq $(if(-not $existing -and $bits -eq 32){'1'}else{'3'})) 'Unrelated pass policy changed'
  Check ((H024-IniValue $path DlssNr FastStrength '') -eq '2') 'Unrelated quality changed'
  Check ((H024-IniValue $path XeFG NumFramesToGenerate '') -eq '5') 'Multiplier changed'
  Check ((H024-IniValue $path User Keep '') -eq 'çığ') 'User Unicode changed'
  $settings=Get-Content -Raw -LiteralPath $mfg|ConvertFrom-Json
  $want=if($profile -eq 'modern'){2}elseif($profile -eq 'legacy' -or -not $existing){0}else{1}
  Check ($settings.latencyPacing -eq $want) 'XeMFG profile choice changed'
  if($existing){Check ($settings.multiplier -eq 5 -and $settings.other.keep) 'MFG customization changed'}
  $before=Get-FileHash -LiteralPath $path -Algorithm SHA256
  if($bits -eq 32){H024-X86Profile $path mochizuki tr $true auto}else{H024-Profile $path mochizuki tr auto $true}
  Check ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ceq $before.Hash) 'Profile reinstall is not byte-idempotent'
  $rows.Add(@{name=$name;passed=$true})
 }catch{$rows.Add(@{name=$name;passed=$false;error=$_.Exception.Message})}
}}}
# A present empty value is a user-owned value, not an absent key.
$case=Join-Path $Output 'empty-value';[IO.Directory]::CreateDirectory($case)|Out-Null;$path=Join-Path $case 'OptiScaler.ini'
$emptyFence=if($includeFence){"[DxgiX86]`nSharedFence= ; user fence empty`n"}else{''}
[IO.File]::WriteAllText($path,"[DlssNr]`nNrBackend=daniel`nF5ConfidenceEnterPercent= ; user empty`nF5ConfidenceExitPercent=10`nnRpReSeNtWaItCaPmS = ; user cap empty`nnRcHrOmAfIdElItY = ; user chroma empty`nf5autoffxpercent = ; user F5 empty`nglfginputwaitms = ; user GL empty`n[FrameGen]`nLemmylevniXeFgPacing=auto`n[Menu]`nlEmMyLeVnIsTaTuSlInE = ; user status empty`n$emptyFence")
try{$before=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash;H024-Profile $path mochizuki tr auto $true;Check ((H024-IniValue $path DlssNr F5ConfidenceEnterPercent '<missing>') -ceq '') 'Present empty value overwritten';Check ((H024-IniValue $path DlssNr NrPresentWaitCapMs '<missing>') -ceq '') 'Present empty cap value overwritten';Check ((H024-IniValue $path DlssNr NrChromaFidelity '<missing>') -ceq '') 'Present empty chroma value overwritten';Check ((H024-IniValue $path Menu LemmylevniStatusLine '<missing>') -ceq '') 'Present empty status value overwritten';Check ((H024-IniValue $path DlssNr F5AutoFfxPercent '<missing>') -ceq '') 'Present empty F5-auto overwritten';Check ((H024-IniValue $path DlssNr GlFgInputWaitMs '<missing>') -ceq '') 'Present empty GL wait overwritten';if($includeFence){Check ((H024-IniValue $path DxgiX86 SharedFence '<missing>') -ceq '') 'Present empty fence overwritten'};Check ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ceq $before) 'Present empty key spelling/comment bytes changed';$rows.Add(@{name='empty-value';passed=$true})}catch{$rows.Add(@{name='empty-value';passed=$false;error=$_.Exception.Message})}
# Invalid legacy profile must fail before any byte is written.
$case=Join-Path $Output 'invalid-zero-writes';[IO.Directory]::CreateDirectory($case)|Out-Null;$path=Join-Path $case 'OptiScaler.ini'
[IO.File]::WriteAllText($path,"[DlssNr]`nNrBackend=mochizuki`nMochiEnabled=maybe`n")
$before=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash;$threw=$false
try{H024-Profile $path mochizuki tr auto $true}catch{$threw=$true}
try{Check $threw 'Invalid saved profile accepted';Check ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ceq $before) 'Invalid profile was partly written';$rows.Add(@{name='invalid-zero-writes';passed=$true})}catch{$rows.Add(@{name='invalid-zero-writes';passed=$false;error=$_.Exception.Message})}
ConvertTo-Json -Depth 8 -InputObject @($rows.ToArray()) | Set-Content -LiteralPath (Join-Path $Output 'cases.json') -Encoding utf8
$failed=@($rows|Where-Object {-not $_.passed});Write-Output ("cases="+$rows.Count+" failed="+$failed.Count)
if($failed.Count){$failed|ForEach-Object {Write-Output ($_.name+': '+$_.error)};exit 1}
'''


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--pwsh', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--apply-draft-adapter', action='store_true')
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('v115_defaults_evidence', HERE / 'evidence.py')
    evidence = importlib.util.module_from_spec(spec); spec.loader.exec_module(evidence)
    config = evidence.integration_config()
    if args.out.exists():
        raise RuntimeError('Evidence output already exists')
    args.out.mkdir(parents=True)
    package = args.package.resolve()
    baseline_hash = digest(package / 'installer/h024/transaction.ps1')
    with tempfile.TemporaryDirectory(prefix='profile-fixture-', dir=args.out) as tmp:
        if args.apply_draft_adapter:
            package = Path(tmp) / 'package'
            shutil.copytree(args.package / 'installer', package / 'installer')
            spec = importlib.util.spec_from_file_location('v115_installer_adapter', HERE / 'installer.py')
            adapter = importlib.util.module_from_spec(spec); spec.loader.exec_module(adapter)
            target = package / 'installer/h024/transaction.ps1'
            target.write_bytes(adapter.transaction(target.read_bytes(), e5_included=config['e5_included']))
        harness = args.out / 'profile-tests.ps1'
        harness.write_text(HARNESS, encoding='utf-8')
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', str(harness),
                   '-Package', str(package), '-Output', str(args.out / 'cases'),
                   '-E5Included', 'true' if config['e5_included'] else 'false']
        done = subprocess.run(command, capture_output=True, text=True, timeout=60)
        (args.out / 'powershell.log').write_text(done.stdout + done.stderr, encoding='utf-8')
        cases_path = args.out / 'cases/cases.json'
        cases = json.loads(cases_path.read_text(encoding='utf-8-sig')) if cases_path.exists() else []
        result = dict(schema=1, passed=done.returncode == 0 and len(cases) == 32
                      and all(row['passed'] for row in cases), cases=cases, command=command,
                      exit_code=done.returncode, powershell_sha256=digest(args.pwsh),
                      baseline_transaction_sha256=baseline_hash,
                      tested_transaction_sha256=digest(package / 'installer/h024/transaction.ps1'),
                      adapter_applied=args.apply_draft_adapter, e5_included=config['e5_included'], windows_executed=False,
                      physical_gpu_executed=False, log_sha256=digest(args.out / 'powershell.log'))
        (args.out / 'results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps({'passed': result['passed'], 'cases': len(cases),
                          'failures': [row for row in cases if not row['passed']]}, ensure_ascii=False))
        if baseline_hash != digest(args.package / 'installer/h024/transaction.ps1'):
            raise RuntimeError('Read-only baseline changed')
        raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
