@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Kur.ps1" -GeriAl %*
set "SONUC=%ERRORLEVEL%"
if not "%SONUC%"=="0" pause
exit /b %SONUC%
