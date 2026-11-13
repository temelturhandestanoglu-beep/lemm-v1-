@echo off
setlocal EnableExtensions DisableDelayedExpansion
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0int4-ekle.ps1" -Target "%~1" -Action install
set "INT4_EXIT=%errorlevel%"
echo.
pause
exit /b %INT4_EXIT%
