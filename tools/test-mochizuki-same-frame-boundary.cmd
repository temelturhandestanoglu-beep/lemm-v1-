@echo off
setlocal
cd /d "%~dp0.."
set "OUT=%~1"
if not defined OUT set "OUT=exports\mochizuki-same-frame"
if not exist "%OUT%" mkdir "%OUT%"
set "INC=OptiScaler\include"
set "DETOURS=OptiScaler\library\detours\detours.lib"
cl /nologo /std:c++20 /EHsc /W4 /utf-8 /I"%INC%" tests\mochizuki_same_frame_boundary.cpp /Fe"%OUT%\mochizuki_same_frame_boundary.exe" /Fo"%OUT%\mochizuki_same_frame_boundary.obj" /link d3d12.lib dxgi.lib dxguid.lib uuid.lib d3dcompiler.lib "%DETOURS%"
if errorlevel 1 exit /b 1
"%OUT%\mochizuki_same_frame_boundary.exe"
exit /b %errorlevel%
