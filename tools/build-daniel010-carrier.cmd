@echo off
rem Lemmylevni 2.0: builds the Daniel 0.10 copy adapter, exports\daniel010\amd_fidelityfx_dx12.dll (x64), and its
rem .sha256 sidecar. It is not AMD's FSR: a public FFX API provider that only copies colour to output, which the
rem user's NeuralHub v0.10.0-pre.1 hooks to run its NR (OptiScaler\dlssnr\daniel010\Runtime.h). Run from an x64 MSVC
rem developer prompt.
setlocal
cd /d "%~dp0.."
set "OUT=exports\daniel010"
if not exist "%OUT%\obj" mkdir "%OUT%\obj"
where cl.exe >nul 2>&1
if errorlevel 1 (
  echo FAIL: cl.exe not found; run from an x64 MSVC developer prompt
  exit /b 1
)
cl /nologo /std:c++20 /O2 /EHsc /MT /W3 /utf-8 /LD "OptiScaler\dlssnr\daniel010\carrier\DanielNrFfxIdentity.cpp" /Fe"%OUT%\amd_fidelityfx_dx12.dll" /Fo"%OUT%\obj\\"
if errorlevel 1 exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -Command "$f='%OUT%\amd_fidelityfx_dx12.dll'; $s=[Security.Cryptography.SHA256]::Create(); $b=[IO.File]::ReadAllBytes($f); $h=([BitConverter]::ToString($s.ComputeHash($b))).Replace('-','').ToLowerInvariant(); [IO.File]::WriteAllText($f + '.sha256', $h + [char]10)"
if errorlevel 1 exit /b 1
echo BUILD_OK %OUT%
exit /b 0
