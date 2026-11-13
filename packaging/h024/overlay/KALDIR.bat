@echo off
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0installer\h024\install.ps1" -Action uninstall -WaitOnExit %*
exit /b %errorlevel%
