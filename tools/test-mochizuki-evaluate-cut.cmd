@echo off
setlocal
cd /d "%~dp0.."
where cl >nul 2>&1 || call "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvarsall.bat" x64 -vcvars_ver=14.44
set "OUT=%~1"
if not defined OUT set "OUT=exports\mochizuki-runtime"
if not exist "%OUT%" mkdir "%OUT%"
set "INC=OptiScaler\include"
set "DETOURS=OptiScaler\library\detours\detours.lib"
cl /nologo /std:c++20 /EHsc /W4 /utf-8 /I"%INC%" tests\mochizuki_evaluate_cut.cpp /Fe"%OUT%\mochizuki_evaluate_cut.exe" /Fo"%OUT%\mochizuki_evaluate_cut.obj" /link d3d12.lib dxgi.lib dxguid.lib uuid.lib "%DETOURS%"
if not %errorlevel%==0 exit /b 1
"%OUT%\mochizuki_evaluate_cut.exe"
if not %errorlevel%==0 exit /b 1
echo mochizuki_evaluate_cut: PASS
exit /b 0