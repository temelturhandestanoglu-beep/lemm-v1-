@echo off
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0installer\h024\diagnose.ps1" -WaitOnExit %*
exit /b %errorlevel%
