@echo off
chcp 65001 >nul
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0Kane-Giris.ps1" -Islem GeriAl
set "LMV_KANE_EXIT=%ERRORLEVEL%"
echo.
pause
exit /b %LMV_KANE_EXIT%
