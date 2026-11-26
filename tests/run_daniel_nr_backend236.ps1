# Run from an x64 Visual Studio developer shell. The boundary simulates a host
# substitution and uses no vendor host/model. WARP exercises the real D3D12 commands.
param([Parameter(Mandatory=$true)][string]$OutDirectory)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path "$PSScriptRoot/..").Path
$core = "$root/OptiScaler"
$out = [IO.Path]::GetFullPath($OutDirectory)
New-Item -ItemType Directory -Path $out -Force | Out-Null
Push-Location $out
try {
    # Replace only the application's unrelated global precompiled header.
    Set-Content pch.h "#define WIN32_LEAN_AND_MEAN`n#define NOMINMAX`n#define LOG_DEBUG(...) ((void)0)`n#include <windows.h>" -Encoding ascii
    $flags = @('/nologo','/std:c++20','/EHsc','/utf-8','/O2','/MD','/DUNICODE','/D_UNICODE')
    & cl @flags /LD "$core/dlssnr/transport/DanielNrFfxIdentity.cpp" /Fe:carrier.dll /link d3d12.lib dxgi.lib
    if ($LASTEXITCODE) { throw "carrier build failed" }
    & cl @flags "/I$out" "/I$core" "$core/dlssnr/backend/DanielNrBackend.cpp" "$core/framegen/nvngx/DanielRuntimeGpu.cpp" "$PSScriptRoot/daniel_nr_backend_warp236.cpp" /Fe:test.exe /link d3d12.lib dxgi.lib dxguid.lib d3dcompiler.lib
    if ($LASTEXITCODE) { throw "backend test build failed" }
    & ./test.exe "$out/carrier.dll"
    if ($LASTEXITCODE) { throw "backend WARP test failed" }
} finally { Pop-Location }
