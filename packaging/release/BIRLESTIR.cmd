@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0BIRLESTIR.ps1"
set "JOIN_RESULT=%ERRORLEVEL%"
echo.
set /p "JOIN_PAUSE=Kapatmak için Enter tuşuna basın..."
exit /b %JOIN_RESULT%
