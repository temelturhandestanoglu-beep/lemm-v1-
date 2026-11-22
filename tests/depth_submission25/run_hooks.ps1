$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& cl /nologo /EHsc /std:c++20 /MD /IOptiScaler /IOptiScaler/include native_hooks.cpp d3d12.lib dxgi.lib d3dcompiler.lib advapi32.lib OptiScaler/library/detours/detours.lib /Fe:native_hooks.exe > hooks-build.log 2>&1
if ($LASTEXITCODE -ne 0) { Get-Content hooks-build.log; exit 1 }
$results = @()
foreach ($case in 'native-binding','native-unknown','native-predicate','native-pass','native-suspend','native-reset-failure') {
    $caseDir = Join-Path $PWD $case
    if (Test-Path $caseDir) { throw "Reused output directory $case" }
    New-Item -ItemType Directory -Path $caseDir | Out-Null
    $process = Start-Process -FilePath "$PWD/native_hooks.exe" -ArgumentList $case -WorkingDirectory $caseDir -PassThru -NoNewWindow -RedirectStandardOutput "$PWD/$case.out" -RedirectStandardError "$PWD/$case.err"
    if (!$process.WaitForExit(90000)) { $process.Kill(); throw "Timeout $case" }
    $process.WaitForExit()
    foreach ($file in Get-ChildItem -LiteralPath $caseDir -File -Filter '*.bin') {
        $target = Join-Path $PWD ($case + '--' + $file.Name)
        if (Test-Path $target) { throw "Duplicate readback $target" }
        Move-Item -LiteralPath $file.FullName -Destination $target
    }
    $out = Get-Content -Raw "$case.out"
    Get-Content "$case.out"
    Get-Content "$case.err"
    $passed = ($process.ExitCode -eq 0 -and $out -match "(?m)^PASS $case\r?$" -and $out -match "(?m)^debug-errors=0\r?$")
    $results += [pscustomobject]@{case=$case; exit=$process.ExitCode; passed=$passed; output=$out}
}
$results | ConvertTo-Json -Depth 4 | Out-File -Encoding utf8 hooks-results.json
if (($results | Where-Object {!$_.passed}).Count) { exit 1 }
& python verify_hooks.py --root "$PWD"
if ($LASTEXITCODE -ne 0) { exit 1 }
