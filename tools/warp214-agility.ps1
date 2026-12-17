# Lemmylevni 2.1.14 tests only: the D3D12 debug layer (d3d12SDKLayers.dll) for the WARP tests, from the DirectX Agility
# SDK package on NuGet. Windows has the layer only with the optional "Graphics Tools", which CI machines lack. Nothing
# from here enters a build or a package: the tests load it from a D3D12 folder beside their own executable
# (tests/warp214.h exports D3D12SDKVersion 615 and D3D12SDKPath ".\D3D12\").
# Checks: both DLLs carry a valid Microsoft Authenticode signature, and the package's D3D12Core.dll is the one in
# external/directx_agility_sdk (1.615.1). Sets WARP214_AGILITY_DIR and WARP214_REQUIRE_DEBUG=1 for the later steps.
param([string]$Version = '1.615.1')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$temp = $env:RUNNER_TEMP
if (-not $temp) { $temp = [IO.Path]::GetTempPath() }
$nupkg = Join-Path $temp "Microsoft.Direct3D.D3D12.$Version.zip"
$url = "https://www.nuget.org/api/v2/package/Microsoft.Direct3D.D3D12/$Version"
for ($attempt = 1; ; $attempt++) {
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $nupkg
        break
    } catch {
        if ($attempt -ge 4) { throw }
        Start-Sleep -Seconds (10 * $attempt)
    }
}
Write-Host "Microsoft.Direct3D.D3D12 $Version  SHA-256 $((Get-FileHash -Algorithm SHA256 -LiteralPath $nupkg).Hash)"
$unpacked = Join-Path $temp "agility-$Version"
if (Test-Path -LiteralPath $unpacked) { Remove-Item -LiteralPath $unpacked -Recurse -Force }
Expand-Archive -LiteralPath $nupkg -DestinationPath $unpacked
$pick = {
    param([string]$name)
    $found = @(Get-ChildItem -LiteralPath $unpacked -Recurse -File -Filter $name |
               Where-Object { $_.FullName -match '[\\/]x64[\\/]' })
    if ($found.Count -ne 1) { throw "Expected one x64 $name in the package, found $($found.Count)" }
    $found[0]
}
$core = & $pick 'D3D12Core.dll'
$layers = & $pick 'd3d12SDKLayers.dll'
foreach ($file in @($core, $layers)) {
    $signature = Get-AuthenticodeSignature -LiteralPath $file.FullName
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
        throw "$($file.Name): signature $($signature.Status) $($signature.SignerCertificate.Subject)"
    }
    Write-Host "$($file.Name)  SHA-256 $((Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash)  signed: $($signature.SignerCertificate.Subject)"
}
$vendored = Join-Path $PSScriptRoot '..\external\directx_agility_sdk\lib\D3D12Core.dll'
$same = (Get-FileHash -Algorithm SHA256 -LiteralPath $vendored).Hash -eq (Get-FileHash -Algorithm SHA256 -LiteralPath $core.FullName).Hash
if (-not $same) { throw 'The package D3D12Core.dll is not the one in external/directx_agility_sdk' }
Write-Host 'D3D12Core.dll is byte-identical to external/directx_agility_sdk/lib/D3D12Core.dll'
$out = Join-Path $temp 'warp214-d3d12'
New-Item -ItemType Directory -Force -Path $out | Out-Null
Copy-Item -LiteralPath $core.FullName, $layers.FullName -Destination $out -Force
Write-Host "System debug layer present: $(Test-Path -LiteralPath (Join-Path $env:WINDIR 'System32\d3d12SDKLayers.dll'))"
if ($env:GITHUB_ENV) {
    Add-Content -LiteralPath $env:GITHUB_ENV -Value "WARP214_AGILITY_DIR=$out"
    Add-Content -LiteralPath $env:GITHUB_ENV -Value 'WARP214_REQUIRE_DEBUG=1'
}
