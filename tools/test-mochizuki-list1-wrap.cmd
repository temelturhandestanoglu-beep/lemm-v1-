@echo off
setlocal
cd /d "%~dp0.."
set "OUT=%~1"
if not defined OUT set "OUT=exports\mochizuki-runtime"
if not exist "%OUT%" mkdir "%OUT%"
set "INC=OptiScaler\include"
set "DETOURS=OptiScaler\library\detours\detours.lib"
cl /nologo /std:c++20 /EHsc /W4 /utf-8 /I"%INC%" tests\mochizuki_list1_wrap.cpp /Fe"%OUT%\mochizuki_list1_wrap.exe" /Fo"%OUT%\mochizuki_list1_wrap.obj" /link d3d12.lib dxgi.lib dxguid.lib uuid.lib "%DETOURS%"
if not %errorlevel%==0 exit /b 1
"%OUT%\mochizuki_list1_wrap.exe"
if not %errorlevel%==0 exit /b 1
echo mochizuki_list1_wrap: PASS
exit /b 0
