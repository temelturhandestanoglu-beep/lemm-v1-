@echo on
setlocal
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
for /f "delims=" %%i in ('"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath') do set "VS=%%i"
if not defined VS exit /b 1
call "%VS%\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64 -host_arch=x64
if errorlevel 1 exit /b 1
cd /d "%RUNNER_TEMP%\asd"
if "%~1"=="z-ref" goto build_z_ref
if "%~1"=="kit" goto build_kit
if "%~1"=="reader" goto build_reader
if "%~1"=="auto" goto build_auto
if "%~1"=="pair" goto build_pair
if "%~1"=="trio" goto build_trio
set "EXTRA="
if "%~1"=="p2" set "EXTRA=/DLAB_PHASE2 /I."
if "%~1"=="p3" set "EXTRA=/DLAB_PHASE3 /DLAB_PROBE"
if "%~1"=="p4" set "EXTRA=/DLAB_PHASE3 /DLAB_PHASE4"
if "%~1"=="p5" set "EXTRA=/DLAB_PHASE3 /DLAB_PHASE4 /DLAB_PHASE5"
if "%~1"=="p10" set "EXTRA=/DLAB_PHASE3 /DLAB_PROBE /DLAB_PHASE10"
cl %EXTRA% /EHsc /W4 /std:c++20 /utf-8 /O2 /DLAB_SDK=621 /I"1.621.0\build\native\include" "%~dp0lab.cpp" /Fe:lab.exe
exit /b %errorlevel%
:build_kit
cl /EHsc /W4 /std:c++20 /MT /utf-8 /O2 /I"1.621.0\build\native\include" "%~dp0kit_probe.cpp" /Fe:kit-native.exe
exit /b %errorlevel%
:build_reader
cl /EHsc /W4 /std:c++20 /MT /utf-8 /O2 /I"1.621.0\build\native\include" "%~dp0implicit_reader.cpp" /Fe:m-reader.exe
if errorlevel 1 exit /b 1
dumpbin /imports m-reader.exe > m-imports.txt
if errorlevel 1 exit /b 1
dumpbin /symbols implicit_reader.obj > m-object.txt
exit /b %errorlevel%
:build_auto
cl /EHsc /W4 /std:c++20 /MT /utf-8 /O2 /I"1.621.0\build\native\include" "%~dp0auto_reader.cpp" /Fe:auto-reader.exe
if errorlevel 1 exit /b 1
dumpbin /symbols auto_reader.obj > auto-object.txt
if errorlevel 1 exit /b 1
cl /EHsc /W4 /std:c++20 /MT /utf-8 /O2 /I"1.621.0\build\native\include" "%~dp0auto_manager.cpp" /Fe:auto-manager.exe
exit /b %errorlevel%
:build_pair
cl /DLAB_PAIR /EHsc /W4 /std:c++20 /MT /utf-8 /O2 /I"1.621.0\build\native\include" "%~dp0auto_reader.cpp" /Fopair-reader.obj /Fe:pair-reader.exe
if errorlevel 1 exit /b 1
dumpbin /symbols pair-reader.obj > pair-object.txt
exit /b %errorlevel%
:build_trio
cl /DLAB_TRIO /EHsc /W4 /std:c++20 /MT /utf-8 /O2 /I"1.621.0\build\native\include" "%~dp0auto_reader.cpp" /Fotrio-reader.obj /Fe:trio-reader.exe
if errorlevel 1 exit /b 1
dumpbin /symbols trio-reader.obj > trio-object.txt
exit /b %errorlevel%

:build_z_ref
mkdir z-tools
if errorlevel 1 exit /b 1
cl /EHsc /W4 /std:c++20 /utf-8 /O2 /DLAB_SDK=621 /I"1.621.0\build\native\include" "%~dp0z_ref.cpp" /Fe:z-tools\lab.exe
exit /b %errorlevel%
