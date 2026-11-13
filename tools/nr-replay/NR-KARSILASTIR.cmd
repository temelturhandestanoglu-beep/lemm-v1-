@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0NR-KARSILASTIR.ps1" %*
set "REPLAY_RESULT=%ERRORLEVEL%"
echo.
set /p "REPLAY_PAUSE=Kapatmak için Enter tuşuna basın..."
exit /b %REPLAY_RESULT%
