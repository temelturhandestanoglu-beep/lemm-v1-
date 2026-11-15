@echo off
setlocal DisableDelayedExpansion
set "DANIEL_PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if exist "%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe" set "DANIEL_PS=%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe"
"%DANIEL_PS%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Invoke-DanielDiagnostic.ps1"
set "DANIEL_EXIT=%ERRORLEVEL%"
echo.
pause
exit /b %DANIEL_EXIT%
