#!/usr/bin/env python3
"""Exercise the emitted installer functions with PowerShell and disposable INIs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

CASES = r"""
$ErrorActionPreference='Stop'
. (Join-Path $env:PKG 'installer/modern.ps1')
. (Join-Path $env:PKG 'installer/common.ps1')
. (Join-Path $env:PKG 'installer/h024/transaction.ps1')
. (Join-Path $env:PKG 'installer/h024/assets.ps1')
function Check($ok,$message) { if(-not $ok){throw $message} }
function Ini($backend) {
 $p=Join-Path $env:WORK ([guid]::NewGuid().ToString()+'.ini')
 $text="[DlssNr]`r`nNrBackend=$backend`r`nEnabled=true`r`nDanielEnabled=true`r`nMochiEnabled=false`r`nPresentWithoutUpscaler=false`r`nDanielNrTone=1.75`r`nDanielFuture=keep`r`nNeuralHubFuture=keep`r`n[FrameGen]`r`nEnabled=true`r`nFGNvngxReplacement=Daniel`r`nExternal=auto`r`n"
 [IO.File]::WriteAllText($p,$text,([Text.UTF8Encoding]::new($true)));return $p
}
function RunProfile($p,$x86,$existing,$mode){
 if($x86){H024-X86Profile $p mochizuki tr $existing $mode}
 else{H024-Profile $p mochizuki tr $mode $existing}
}
$rows=@()
function Case($name,[scriptblock]$body){
 try { & $body; $script:rows+=@{name=$name;passed=$true} }
 catch { $script:rows+=@{name=$name;passed=$false;error=$_.Exception.Message} }
}
foreach($x86 in @($false,$true)){
 foreach($engine in @('daniel','NeUrAlHuB')){
  Case "auto-$engine-x86=$x86" {
   $p=Ini $engine;$before=H024-Hash $p
   RunProfile $p $x86 $true auto
   Check ((H024-Hash $p) -ceq $before) 'Existing Auto changed bytes'
  }
 }
 foreach($mode in @('nr','mfg','both')){
  Case "explicit-$mode-x86=$x86" {
   $p=Ini 'NeUrAlHuB';$expected=$p+'.expected';Copy-Item $p $expected
   $nr=if($mode -eq 'mfg'){'false'}else{'true'}
   $fg=if($mode -eq 'nr'){'false'}else{'true'}
   H024-IniSet $expected DlssNr Enabled $nr
   H024-IniSet $expected DlssNr DanielEnabled $nr
   H024-IniSet $expected FrameGen Enabled $fg
   RunProfile $p $x86 $true $mode
   Check ((H024-Hash $p) -ceq (H024-Hash $expected)) 'Explicit mode changed other settings'
  }
 }
 Case "fresh-x86=$x86" {
  $p=Ini 'mochizuki';RunProfile $p $x86 $false both
  Check ((H024-IniValue $p DlssNr NrBackend '') -ceq 'mochizuki') 'Fresh engine'
  Check ((H024-IniValue $p DlssNr PresentWithoutUpscaler '') -ceq $x86.ToString().ToLowerInvariant()) 'Fresh present route'
  Check ((H024-IniValue $p FrameGen Enabled '') -ceq 'true') 'Fresh both mode'
 }
 Case "future-schema-x86=$x86" {
  $p=Ini 'daniel';H024-IniSet $p DlssNr H024ProfileVersion 2;$before=H024-Hash $p
  $rejected=$false
  try{RunProfile $p $x86 $true auto}catch{$rejected=$_.Exception.Data['H024Code'] -ceq 'H024.ProfileSchema'}
  Check ($rejected -and (H024-Hash $p) -ceq $before) 'Future schema must reject before writing'
 }
}
Case 'inactive-modern-profile' {
 $p=Ini 'mochizuki';H024-IniSet $p DlssNr AmdToneCurve old;H024-IniSet $p AmdRtgi Old old
 RunProfile $p $true $true auto
 foreach($key in @('DanielFuture','NeuralHubFuture')){Check ((H024-IniValue $p DlssNr $key '') -ceq 'keep') $key}
 Check ((H024-IniValue $p DlssNr AmdToneCurve '-') -ceq '-') 'Exact retired key remained'
 Check ((H024-IniValue $p AmdRtgi Old '-') -ceq '-') 'Retired section remained'
}
Case 'retired-daniel09' {
 $p=Ini 'daniel09';RunProfile $p $true $true auto
 Check ((H024-IniValue $p DlssNr NrBackend '') -ceq 'mochizuki') 'Legacy engine remains'
 foreach($key in @('DanielEnabled','DanielFuture','NeuralHubFuture')){Check ((H024-IniValue $p DlssNr $key '-') -ceq '-') $key}
 Check ((H024-IniValue $p FrameGen FGNvngxReplacement '') -ceq 'None') 'Legacy FG remains'
}
foreach($engine in @('daniel','NeUrAlHuB','mochizuki','auto','')){
 Case "asset-admission-[$engine]" {
  $p=Ini $engine;$stage=Join-Path $env:WORK ([guid]::NewGuid().ToString())
  $null=[IO.Directory]::CreateDirectory($stage);Copy-Item $p (Join-Path $stage 'OptiScaler.ini')
  $code=''
  try{$ready=Prepare-H024Assets $env:PKG $stage $env:WORK mochizuki '' '' ''}catch{$code=$_.Exception.Data['H024Code'];if(-not $code){throw}}
  if($engine -in @('daniel','neuralhub')){
   Check (-not $code -and $ready.int4.reason -ceq 'mochi_not_requested' -and -not $ready.mochizuki) 'Daniel launch requires Mochi'
  }else{Check ($code -ceq 'H024.MochiUnavailable') "Expected missing Mochi model, got $code"}
 }
}
if($env:INPUT_INI){
 Case 'supplied-daniel-ini-bytes' {
  $p=Join-Path $env:WORK 'supplied.ini';Copy-Item -LiteralPath $env:INPUT_INI -Destination $p
  Check ((H024-IniValue $p DlssNr NrBackend '') -in @('daniel','neuralhub')) 'Expected a modern Daniel config'
  $before=H024-Hash $p;RunProfile $p $true $true auto
  Check ((H024-Hash $p) -ceq $before) 'Supplied INI bytes changed'
 }
}
$rows|ConvertTo-Json -Depth 4|Set-Content -LiteralPath $env:RESULT -Encoding utf8
if(@($rows|Where-Object {-not $_.passed}).Count){exit 1}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'pwsh', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--ini', type=Path)
    parser.add_argument('--unpatched', action='store_true', help='Run the expectations against the old installer')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        work = Path(temp)
        pkg = work / 'package'
        shutil.copytree(args.base / 'installer', pkg / 'installer')
        if not args.unpatched:
            from nr_profile_fix import patch_files
            for name, data in patch_files(args.base).items():
                (pkg / name).write_bytes(data)
        (work / 'test.ps1').write_text(CASES, encoding='utf-8-sig')
        env = dict(os.environ, PKG=str(pkg), WORK=str(work), RESULT=str(out / 'cases.json'),
                   INPUT_INI=str(args.ini.resolve()) if args.ini else '', LOCALAPPDATA=str(work / 'local'))
        proc = subprocess.run([str(args.pwsh.resolve()), '-NoProfile', '-NonInteractive', '-File', str(work / 'test.ps1')],
                              env=env, capture_output=True, timeout=180)
        (out / 'powershell.log').write_bytes(proc.stdout + proc.stderr)
    rows = json.loads((out / 'cases.json').read_text(encoding='utf-8-sig'))
    failures = [r for r in rows if not r['passed']]
    result = dict(passed=not proc.returncode and not failures, cases=rows, unpatched=args.unpatched,
                  powershell_executed=True, windows_executed=os.name == 'nt', game_executed=False,
                  input_ini_sha256=hashlib.sha256(args.ini.read_bytes()).hexdigest() if args.ini else None)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'{len(rows)-len(failures)}/{len(rows)} passed', failures)
    return int(not result['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
