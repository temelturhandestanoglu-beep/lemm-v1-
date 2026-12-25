@echo off
rem The fixes taken from OpenNR 0.8.2 that need Windows but no GPU and no game, by upstream's own tests:
rem   dxgi_enum_smoke           the adapter list a game reads through OptiScaler (as dxgi.dll) ends with null
rem   sl_interposer_swap_smoke  a second sl.interposer.dll beside the first: every export still reaches its own body
rem   ffx_antilag2_data_race    AMD's presenter thread against the Anti-Lag 2 data of its swapchain (WARP). Written on every
rem                             present, as before, it has to crash; written once, as now, it must not.
rem It needs an x64 MSVC developer environment and the built OptiScaler.dll.   tools\test-onr082.cmd [OptiScaler.dll]
setlocal enabledelayedexpansion
cd /d "%~dp0.."
set "DLL=%~1"
if not defined DLL set "DLL=x64\Release\a\OptiScaler.dll"
set "OUT=exports\onr082"
set "FFX=external\FidelityFX-SDK-v2.4\Kits\FidelityFX"
set "CC=cl /nologo /std:c++20 /EHsc /O2 /MT /W3 /utf-8"
set "FAILED=0"
for %%D in (enum sl sl\first sl\second sl\v1 sldlssg) do if not exist "%OUT%\%%D" mkdir "%OUT%\%%D"

%CC% tests\dxgi_enum_smoke.cpp /Fe"%OUT%\enum\dxgi_enum_smoke.exe" /Fo"%OUT%\\" || exit /b 2
copy /y "%DLL%" "%OUT%\enum\dxgi.dll" >nul || exit /b 2
copy /y OptiScaler.ini "%OUT%\enum\" >nul
echo == the adapter list
"%OUT%\enum\dxgi_enum_smoke.exe" || set "FAILED=1"

%CC% /Iexternal\streamline tests\sl_interposer_swap_smoke.cpp /Fe"%OUT%\sl\sl_interposer_swap_smoke.exe" /Fo"%OUT%\\" || exit /b 2
for %%V in ("first 2,7,30,0" "second 2,7,30,0" "v1 1,5,6,0") do for /f "tokens=1,2" %%A in (%%V) do (
  >"%OUT%\%%A.rc" (
    echo 1 VERSIONINFO
    echo FILEVERSION %%B
    echo PRODUCTVERSION %%B
    echo BEGIN
    echo BLOCK "StringFileInfo"
    echo BEGIN
    echo BLOCK "040904b0"
    echo BEGIN
    echo VALUE "ProductName", "Streamline"
    echo END
    echo END
    echo BLOCK "VarFileInfo"
    echo BEGIN
    echo VALUE "Translation", 0x409, 1200
    echo END
    echo END
  )
  rc /nologo /fo"%OUT%\%%A.res" "%OUT%\%%A.rc" || exit /b 2
  %CC% /LD /DFIXTURE tests\sl_interposer_swap_smoke.cpp "%OUT%\%%A.res" /Fe"%OUT%\sl\%%A\sl.interposer.dll" /Fo"%OUT%\\" || exit /b 2
)
for %%D in (sl sldlssg) do (
  copy /y "%DLL%" "%OUT%\%%D\dxgi.dll" >nul || exit /b 2
  if not "%%D"=="sl" copy /y "%OUT%\sl\sl_interposer_swap_smoke.exe" "%OUT%\%%D\" >nul
)
>"%OUT%\sl\OptiScaler.ini" (echo [Log]& echo LogToFile=true& echo LogLevel=1)
>"%OUT%\sldlssg\OptiScaler.ini" (echo [FrameGen]& echo FGInput=dlssg& echo [Log]& echo LogToFile=true& echo LogLevel=1)
for %%P in ("first second" "first v1" "v1 first") do for /f "tokens=1,2" %%A in (%%P) do (
  echo == Streamline: %%A, then %%B
  "%OUT%\sl\sl_interposer_swap_smoke.exe" "%CD%\%OUT%\sl\%%A\sl.interposer.dll" "%CD%\%OUT%\sl\%%B\sl.interposer.dll" || set "FAILED=1"
)
echo == Streamline: first, then second, with its frame generation as the input
"%OUT%\sldlssg\sl_interposer_swap_smoke.exe" "%CD%\%OUT%\sl\first\sl.interposer.dll" "%CD%\%OUT%\sl\second\sl.interposer.dll" dlssg || set "FAILED=1"

%CC% /I"%FFX%\api\include" /I"%FFX%\framegeneration\include" tests\ffx_antilag2_data_race.cpp /Fe"%OUT%\ffx_antilag2_data_race.exe" /Fo"%OUT%\\" /link user32.lib d3d12.lib dxgi.lib || exit /b 2
set "AMD=%FFX%\signedbin\amd_fidelityfx_framegeneration_dx12.dll"
for %%M in ("" "toggle" "pacer" "pacer toggle" "game" "pacer game") do (
  echo == Anti-Lag 2 data written once %%~M
  "%OUT%\ffx_antilag2_data_race.exe" "%AMD%" once 8 %%~M || set "FAILED=1"
)
echo == Anti-Lag 2 data written on every present under a pacer: has to crash
"%OUT%\ffx_antilag2_data_race.exe" "%AMD%" rewrite 30 pacer
if not "!errorlevel!"=="3" (echo the old way did not crash: this test shows nothing here& set "RED=0") else set "RED=1"
echo.
if "%FAILED%"=="0" (echo ALL PASSED, the old way crashed: %RED%) else (echo SOME FAILED)
exit /b %FAILED%
