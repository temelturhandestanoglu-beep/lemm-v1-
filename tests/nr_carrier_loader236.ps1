# Run in an x64 MSVC developer shell on Windows.
param([Parameter(Mandatory=$true)][string]$OutDirectory)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/..").Path
$out = [IO.Path]::GetFullPath($OutDirectory)
$providerDir = Join-Path $out 'normal FFX'
$carrierDir = Join-Path $out 'DanielMFG/carrier'
$otherDir = Join-Path $out 'other FFX'
New-Item -ItemType Directory -Force -Path $providerDir,$carrierDir,$otherDir | Out-Null
$provider = Join-Path $providerDir 'amd_fidelityfx_loader_dx12.dll'
$carrier = Join-Path $carrierDir 'amd_fidelityfx_dx12.dll'
$other = Join-Path $otherDir 'amd_fidelityfx_dx12.dll'
Push-Location $out
try {
    & python "$PSScriptRoot/nr_carrier_loader236.py" --repo $repo --out $out
    if ($LASTEXITCODE) { throw 'Failed to extract production source' }
    $flags = @('/nologo','/utf-8','/std:c++20','/EHsc','/O2','/MD')
    foreach ($item in @(@{Id=1;Path=$provider},@{Id=2;Path=$carrier})) {
        & cl @flags "/DTEST_DLL_ID=$($item.Id)" /LD "$PSScriptRoot/nr_carrier_loader236_dll.cpp" "/Fe:$($item.Path)" /link /NOENTRY
        if ($LASTEXITCODE) { throw 'Failed to build local fixture DLL' }
    }
    # A real unrelated same-basename module would identify as private if aliased incorrectly.
    Copy-Item -LiteralPath $carrier -Destination $other -Force
    & cl @flags "/I$out" "/I$repo/OptiScaler/include/detours" "$PSScriptRoot/nr_carrier_loader236.cpp" "$out/product_scope.cpp" /Fe:loader-test.exe /link "/LIBPATH:$repo/OptiScaler/library/detours"
    if ($LASTEXITCODE) { throw 'Failed to build native loader regression' }
    & ./loader-test.exe $provider $carrier $other
    if ($LASTEXITCODE) { throw 'Native loader regression failed' }
} finally { Pop-Location }
