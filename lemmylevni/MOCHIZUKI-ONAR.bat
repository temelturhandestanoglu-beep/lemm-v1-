@echo off
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0ONAR.ps1"
set "repair_status=%ERRORLEVEL%"
if not "%repair_status%"=="0" echo Model onarimi tamamlanamadi.
pause
exit /b %repair_status%
