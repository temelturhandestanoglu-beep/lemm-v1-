param([Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$kit = if ($env:WindowsSdkDir) { $env:WindowsSdkDir } else { Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10' }
$dxc = Get-ChildItem -Path "$kit\bin\*\x64\dxc.exe" -File | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $dxc) { throw 'Windows SDK DXC missing' }
[void][IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($OutputDirectory))
foreach ($entry in 'Fit','Search','Refit','Vote','Select') {
    $out = Join-Path $OutputDirectory "Edge$entry.h"
    & $dxc.FullName -T cs_6_2 -O3 -Ges -E $entry -Fh $out -Vn "g_edge$entry" "$PSScriptRoot\..\OptiScaler\dlssnr\amd\EdgeGuide.hlsl"
    if ($LASTEXITCODE) { throw "DXC failed at $entry" }
}
