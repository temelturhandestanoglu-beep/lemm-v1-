@echo off
rem Lemmylevni kare kaydı sürümü: tools\dx9-x86\proxy_kayit.cpp (proxy.cpp + depth_capture9.h) -> exports\dx9-x86-kayit\d3d9.dll.
rem Normal köprü (tools\build-dx9-x86.cmd) değişmez; bu dll yalnız KUR.bat'te kare kaydı seçilince kurulur.
setlocal
cd /d "%~dp0.."
if not defined VS_ROOT for /f "usebackq delims=" %%I in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath 2^>nul`) do set "VS_ROOT=%%I"
if not defined VS_ROOT (
  echo FAIL: no Visual Studio with the C++ tools found
  exit /b 1
)
set "OUT=%CD%\exports\dx9-x86-kayit"
if not exist "%OUT%\obj32" mkdir "%OUT%\obj32"
set "VSINSTALLDIR=%VS_ROOT%\"
set "FLAGS=/nologo /std:c++20 /EHsc /O2 /MT /W4 /utf-8 /DWIN32_LEAN_AND_MEAN /DNOMINMAX /DUNICODE /D_UNICODE"
call "%VS_ROOT%\VC\Auxiliary\Build\vcvarsall.bat" x86 -vcvars_ver=14.44 >nul
if errorlevel 1 exit /b 1
cl %FLAGS% /LD tools\dx9-x86\proxy_kayit.cpp /Fe"%OUT%\d3d9.dll" /Fo"%OUT%\obj32\\" /link /DEF:tools\dx9-x86\exports_kayit.def dxgi.lib user32.lib dxguid.lib ole32.lib windowscodecs.lib
if errorlevel 1 exit /b 1
dumpbin /exports "%OUT%\d3d9.dll" | findstr /c:"Direct3DCreate9" /c:"OptiScalerX86Status"
